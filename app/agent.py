"""The conversation state machine.

status: active | awaiting_write | resolved | closed | needs_human | opted_out
state:  intent | slot | address | confirm
Every TMS write needs an explicit "yes" from the customer first.
"""
import asyncio
import hashlib
import json
import logging
import secrets
from datetime import date, timedelta

from . import nlu, replies
from .brands import brand_config
from .pii import mask_phone
from .tms import tenant_of

log = logging.getLogger("agent")
SLOT_END = {"morning": 12, "afternoon": 16, "evening": 20}
DONE_KEY = {"reattempt": "done_reattempt", "address": "done_address",
            "payment-mode": "done_prepaid", "rto": "done_rto"}
OUTCOME = {"reattempt": "reattempt", "address": "address_update", "payment-mode": "prepaid", "rto": "rto"}


def phone_hash(phone: str) -> str:
    return hashlib.sha256((phone or "").encode()).hexdigest()


class Agent:
    def __init__(self, db, tms, outbox, llm, clock) -> None:
        self.db, self.tms, self.outbox, self.llm, self.clock = db, tms, outbox, llm, clock
        self._locks: dict[str, asyncio.Lock] = {}

    def lock(self, key: str) -> asyncio.Lock:
        return self._locks.setdefault(key, asyncio.Lock())

    # ---------------- helpers ----------------
    def now(self) -> str:
        return self.clock.now().isoformat()

    def event(self, conv: dict, kind: str, detail: str = "") -> None:
        self.db.insert("timeline", conv_id=conv["id"], ts=self.now(), type=kind, detail=detail)

    def opted_out(self, conv: dict) -> bool:
        return bool(self.db.one("SELECT 1 FROM optouts WHERE tenant=? AND phone_hash=?",
                                conv["tenant"], conv["phone_hash"]))

    def send(self, conv: dict, text: str, sender: str = "agent", final_optout: bool = False) -> str | None:
        """The ONLY way to message a customer, so the opt-out rule cannot be bypassed."""
        if self.opted_out(conv) and not final_optout:
            self.event(conv, "send_blocked", "customer opted out")
            return None
        conv["last_outbound_at"] = self.now()
        self.db.insert("messages", conv_id=conv["id"], sender=sender, text=text, ts=self.now())
        self.event(conv, "message_out", sender)
        return text

    def open_dates(self) -> list[tuple[int, date]]:
        now = self.clock.now()
        out = []
        for offset in range(0, 4):
            d = now.date() + timedelta(days=offset)
            if d.weekday() != 6 and (offset > 0 or now.hour < SLOT_END["evening"]):
                out.append((offset, d))
        return out

    def options(self, lang: str) -> str:
        return ", ".join(replies.fmt_date(d, lang) for _, d in self.open_dates())

    # ---------------- start ----------------
    async def start(self, ndr: dict, tms_key: str) -> tuple[dict, list[str]]:
        tenant = tenant_of(tms_key)
        ndr_id = ndr.get("ndr_id") or ndr.get("id")
        async with self.lock(f"start:{tenant}:{ndr_id}"):
            old = self.db.one("SELECT id FROM conversations WHERE tenant=? AND ndr_id=?", tenant, ndr_id)
            if old:  # never start two conversations for one failed attempt
                first = self.db.one("SELECT text FROM messages WHERE conv_id=? AND sender='agent' ORDER BY id LIMIT 1", old["id"])
                return self.db.conversation(old["id"]), [first["text"]] if first else []
            customer = ndr.get("customer") or {}
            cfg = brand_config(ndr.get("brand", ""))
            lang = customer.get("preferred_language") or "en"
            if lang not in cfg["languages"]:
                lang = "en"
            name = (customer.get("name") or "").split(" ")[0]
            conv_id = "conv_" + secrets.token_hex(8)
            self.db.insert(
                "conversations", id=conv_id, tenant=tenant, tms_key=tms_key, ndr_id=ndr_id, awb=ndr["awb"],
                brand=ndr.get("brand", ""), reason=ndr.get("reason_code", "CUSTOMER_NOT_REACHABLE"), lang=lang,
                city=(ndr.get("address") or {}).get("city", ""), customer_name=name,
                phone_masked=mask_phone(customer.get("phone", "")), phone_hash=phone_hash(customer.get("phone", "")),
                status="active", state="intent",
                ctx=json.dumps({"expecting": "address"} if ndr.get("reason_code") == "ADDRESS_ISSUE" else {}), token=secrets.token_urlsafe(16),
                created_at=self.now(), attempted_at=ndr.get("attempted_at"))
            conv = self.db.conversation(conv_id)
            self.event(conv, "ndr_received", f"{conv['reason']}; courier: {ndr.get('courier_remark', '')}")
            if self.opted_out(conv):
                conv["status"] = "opted_out"
                self.event(conv, "send_blocked", "customer opted out earlier")
                self.db.save(conv)
                return conv, []
            key = "greet_formal" if cfg["tone"] == "formal" else "greet"
            reason = f"open_{conv['reason']}" if f"open_{conv['reason']}" in replies.T else "open_CUSTOMER_NOT_REACHABLE"
            text = replies.say(key, lang, name=name, brand=conv["brand"], awb=conv["awb"]) + " " + replies.say(reason, lang)
            sent = self.send(conv, text)
            self.db.save(conv)
            return conv, [sent] if sent else []

    # ---------------- inbound ----------------
    async def handle(self, conv_id: str, text: str) -> list[str]:
        async with self.lock(conv_id):  # one message at a time per conversation
            conv = self.db.conversation(conv_id)
            if conv is None:
                raise KeyError(conv_id)
            text = text.strip()[:1000]
            self.db.insert("messages", conv_id=conv_id, sender="customer", text=text, ts=self.now())
            conv["last_inbound_at"] = self.now()
            self.event(conv, "message_in")
            out = await self._respond(conv, text)
            self.db.save(conv)
            return [m for m in out if m]

    async def _understand(self, conv: dict, text: str) -> nlu.Parsed:
        ctx = conv["ctx"]
        p = nlu.parse(text, self.clock.now().date(), ctx.get("expecting"))
        # Rules are enough only for a clear, complete message. Otherwise ask the model, but never
        # with anything that is, or is expected to be, an address.
        clear = (p.opt_out or p.yes or p.no or p.prepaid or p.cancel or p.discount or p.abusive
                 or p.off_topic or (p.day_offset is not None and p.slot))
        private = p.address_like or p.has_address or ctx.get("expecting") in ("house", "landmark", "pincode")
        if not clear and not private and self.llm.enabled:
            labels, tin, tout = await self.llm.classify(text, self.clock.now().date().isoformat(),
                                                        (conv["customer_name"],))
            if tin or tout:
                self.db.insert("llm_usage", conv_id=conv["id"], input_tokens=tin, output_tokens=tout, ts=self.now())
            self._apply_labels(p, labels)
        return p

    @staticmethod
    def _apply_labels(p: nlu.Parsed, labels: dict) -> None:
        intent = labels.get("intent")
        if p.has_schedule and intent != "reschedule":
            return  # rules found a day or time: the model may complete it, not overrule it
        flag = {"cancel": "cancel", "prepaid": "prepaid", "yes": "yes", "no": "no", "discount": "discount",
                "off_topic": "off_topic", "abusive": "abusive", "opt_out": "opt_out"}.get(intent)
        if flag:
            setattr(p, flag, True)
        if intent == "reschedule":
            day, slot = labels.get("day_offset"), labels.get("slot")
            if p.day_offset is None and isinstance(day, int) and 0 <= day <= 7:
                p.day_offset = day
            if p.slot is None and slot in nlu.SLOTS:
                p.slot = slot
            p.wants = True

    async def _respond(self, conv: dict, text: str) -> list:
        if conv["status"] == "opted_out":
            return []
        p = await self._understand(conv, text)
        allowed = brand_config(conv["brand"])["languages"]
        if p.lang and p.lang in allowed:
            # a short mixed reply ("Sorry, 411021 hai") should not flip a Hindi/Tamil chat
            if not (p.lang == "hinglish" and conv["lang"] in ("hi", "ta") and len(text.split()) < 4):
                conv["lang"] = p.lang
        lang = conv["lang"]
        if p.opt_out:
            return await self._opt_out(conv)
        if conv["takeover"]:
            return []  # a human owns this chat
        if conv["status"] in ("resolved", "awaiting_write"):
            if p.has_schedule or p.has_address or p.cancel or p.prepaid:
                return self._handoff(conv, "customer asked to change a submitted outcome")
            return []
        if conv["status"] == "needs_human" and self.db.one("SELECT 1 FROM writes WHERE conv_id=?", conv["id"]):
            return []  # the desk owns it: something was already sent to the TMS
        if p.abusive and not (p.has_schedule or p.has_address or p.prepaid or p.cancel):
            conv["status"] = "closed"
            self.event(conv, "closed_politely", "abusive or annoyed customer; no write-back")
            return [self.send(conv, replies.say("close_abuse", lang))]
        if p.discount and not (p.has_schedule or p.has_address or p.prepaid):
            conv["status"], conv["state"] = "active", "intent"
            conv["ctx"] = {}
            self.event(conv, "no_promise", "discount/refund requested and declined")
            return [self.send(conv, replies.say("no_promise", lang))]
        prefix = [self.send(conv, replies.say("no_promise", lang))] if p.discount else []
        conv["status"] = "active"
        ctx = conv["ctx"]

        if conv["state"] == "confirm":
            fresh = p.has_schedule or p.has_address or p.cancel or p.prepaid
            if p.yes and not fresh:
                return prefix + await self._commit(conv)
            if p.no and not fresh:
                conv["ctx"], conv["state"] = {}, "intent"
                return prefix + [self.send(conv, replies.say("unclear", lang))]

        if p.cancel and not p.has_schedule:
            return prefix + self._propose(conv, [["rto", {"reason": "customer says not ordered" if p.never_ordered
                                                          else "customer does not want it"}]], "confirm_rto")
        if p.prepaid:
            writes = [["payment-mode", {"mode": "prepaid"}]]
            if p.day_offset is not None and p.slot:
                d = self._valid_date(p.day_offset, p.slot)
                if d:
                    writes.append(["reattempt", self._reattempt(d, p.slot)])
            return prefix + self._propose(conv, writes, "confirm_prepaid")
        if p.has_address or ctx.get("expecting") in ("address", "house", "landmark", "pincode") and p.address_like:
            return prefix + await self._address(conv, p)
        if p.has_schedule:
            return prefix + self._schedule(conv, p)
        if p.off_topic:
            self.event(conv, "off_topic")
            return prefix + [self.send(conv, replies.say("redirect", lang))]
        if p.yes or p.wants:
            if conv["reason"] == "ADDRESS_ISSUE" and not ctx.get("address"):
                ctx["expecting"] = "address"
                return prefix + [self.send(conv, replies.say("ask_address", lang))]
            conv["state"] = "slot"
            return prefix + [self.send(conv, replies.say("ask_day", lang, options=self.options(lang)))]

        ctx["misses"] = ctx.get("misses", 0) + 1
        if ctx["misses"] >= 3:
            return prefix + self._handoff(conv, "could not understand the customer")
        return prefix + [self.send(conv, replies.say("unclear", lang))]

    # ---------------- flows ----------------
    def _valid_date(self, offset: int, slot: str | None) -> date | None:
        for o, d in self.open_dates():
            if o == offset and not (o == 0 and slot and self.clock.now().hour >= SLOT_END[slot]):
                return d
        return None

    @staticmethod
    def _reattempt(d: date, slot: str) -> dict:
        return {"date": d.isoformat(), "slot": slot, "note": "Confirmed by customer on chat"}

    def _schedule(self, conv: dict, p: nlu.Parsed) -> list:
        lang, ctx = conv["lang"], conv["ctx"]
        day = p.day_offset if p.day_offset is not None else ctx.get("day_offset")
        slot = p.slot or ctx.get("slot")
        ctx.update(day_offset=day, slot=slot)
        conv["state"] = "slot"
        if day is None:
            return [self.send(conv, replies.say("ask_day", lang, options=self.options(lang)))]
        d = self._valid_date(day, slot)
        if d is None:
            ctx.update(day_offset=None, slot=None)
            self.event(conv, "invalid_date", f"offset {day} {slot}")
            return [self.send(conv, replies.say("bad_date", lang, options=self.options(lang)))]
        if slot is None:
            return [self.send(conv, replies.say("ask_slot", lang, date=replies.fmt_date(d, lang)))]
        writes = [["reattempt", self._reattempt(d, slot)]]
        if ctx.get("address_payload"):
            writes.insert(0, ["address", ctx["address_payload"]])
        return self._propose(conv, writes, "confirm_reattempt",
                             date=replies.fmt_date(d, lang), slot=replies.fmt_slot(slot, lang))

    async def _address(self, conv: dict, p: nlu.Parsed) -> list:
        lang, ctx = conv["lang"], conv["ctx"]
        addr = ctx.setdefault("address", {})
        for field in ("line1", "landmark", "pincode"):
            if getattr(p, field):
                addr[field] = getattr(p, field)
        conv["state"] = "address"
        if p.bad_pincode:
            addr.pop("pincode", None)
            ctx["expecting"] = "pincode"
            self.event(conv, "pincode_invalid", "wrong number of digits")
            return [self.send(conv, replies.say("bad_pincode", lang))]
        if p.pincode:
            ok = await self.tms.pincode_ok(conv["tms_key"], p.pincode)
            self.event(conv, "pincode_checked", {True: "serviceable", False: "not serviceable", None: "check unavailable"}[ok])
            if ok is False:
                addr.pop("pincode", None)
                ctx["expecting"] = "pincode"
                return [self.send(conv, replies.say("bad_pincode", lang))]
        for field, expecting, key in (("line1", "house", "ask_house"), ("landmark", "landmark", "ask_landmark"),
                                      ("pincode", "pincode", "ask_pincode")):
            if not addr.get(field):
                if not addr:
                    expecting, key = "address", "ask_address"
                ctx["expecting"] = expecting
                return [self.send(conv, replies.say(key, lang))]
        ctx.pop("expecting", None)
        payload = {"line1": addr["line1"], "landmark": addr["landmark"], "city": conv["city"], "pincode": addr["pincode"]}
        ctx["address_payload"] = payload
        writes = [["address", payload]]
        day = p.day_offset if p.day_offset is not None else ctx.get("day_offset")
        slot = p.slot or ctx.get("slot")
        if day is not None and slot and self._valid_date(day, slot):
            writes.append(["reattempt", self._reattempt(self._valid_date(day, slot), slot)])
        shown = f"{payload['line1']}, {payload['landmark']}, {payload['city']} {payload['pincode']}"
        return self._propose(conv, writes, "confirm_address", address=shown)

    def _propose(self, conv: dict, writes: list, template: str, **values) -> list:
        allowed = brand_config(conv["brand"])["actions"]
        if any(action not in allowed for action, _ in writes):
            return self._handoff(conv, "this brand does not allow the action automatically")
        conv["ctx"]["proposal"] = writes
        conv["ctx"]["misses"] = 0
        conv["state"] = "confirm"
        self.event(conv, "proposed", ", ".join(a for a, _ in writes))
        return [self.send(conv, replies.say(template, conv["lang"], **values))]

    async def _commit(self, conv: dict) -> list:
        lang, proposal = conv["lang"], conv["ctx"].get("proposal") or []
        if not proposal:
            conv["state"] = "intent"
            return [self.send(conv, replies.say("unclear", lang))]
        results = []
        for action, payload in proposal:  # in order; a refused address must not be followed by a re-attempt
            results.append((action, await self.outbox.submit(conv, action, payload)))
            if results[-1][1] in ("rejected", "conflict"):
                break
        states = [r for _, r in results]
        if "conflict" in states:
            return self._handoff(conv, "conflicts with an earlier write; blocked to avoid double booking")
        if "rejected" in states:
            if results[0] == ("address", "rejected"):
                conv["ctx"]["address"].pop("pincode", None)
                conv["ctx"].pop("address_payload", None)
                conv["ctx"]["expecting"], conv["state"] = "pincode", "address"
                return [self.send(conv, replies.say("bad_pincode", lang))]
            return self._handoff(conv, "TMS rejected the update")
        conv["outcome"] = OUTCOME[proposal[0][0]]
        if "pending" in states:
            conv["status"] = "awaiting_write"
            return [self.send(conv, replies.say("pending", lang))]
        self._resolve(conv)
        return [self.send(conv, replies.say(DONE_KEY[proposal[0][0]], lang))]

    def _resolve(self, conv: dict) -> None:
        conv["status"], conv["state"], conv["resolved_at"] = "resolved", "intent", self.now()
        self.event(conv, "resolved", conv["outcome"])

    def _handoff(self, conv: dict, why: str) -> list:
        conv["status"] = "needs_human"
        self.event(conv, "handoff", why)
        return [self.send(conv, replies.say("handoff", conv["lang"]))]

    async def _opt_out(self, conv: dict) -> list:
        self.db.run("INSERT OR IGNORE INTO optouts VALUES(?,?,?)", conv["tenant"], conv["phone_hash"], self.now())
        conv["status"] = "opted_out"
        self.event(conv, "opted_out")
        # Recorded locally first, so the customer is protected even if the TMS call must be retried.
        await self.outbox.submit(conv, "opt-out", {})
        return [self.send(conv, replies.say("opted_out", conv["lang"]), final_optout=True)]

    # ---------------- background ----------------
    async def tick(self, reminder_minutes: float) -> None:
        """Retry unknown writes, send the single reminder, then hand silent chats to the desk."""
        for row in self.db.all("SELECT w.idem_key, w.conv_id, c.tms_key FROM writes w JOIN conversations c ON c.id=w.conv_id WHERE w.status='pending'"):
            async with self.lock(row["conv_id"]):
                result = await self.outbox.send(row["idem_key"], row["tms_key"])
                conv = self.db.conversation(row["conv_id"])
                left = self.db.one("SELECT 1 FROM writes WHERE conv_id=? AND status='pending'", conv["id"])
                if conv["status"] == "awaiting_write" and result == "done" and not left:
                    self._resolve(conv)
                    action = next((a for a, o in OUTCOME.items() if o == conv["outcome"]), "reattempt")
                    self.send(conv, replies.say(DONE_KEY[action], conv["lang"]))
                elif result == "rejected" and conv["status"] == "awaiting_write":
                    self._handoff(conv, "TMS rejected a retried update")
                self.db.save(conv)
        cutoff = (self.clock.now() - timedelta(minutes=reminder_minutes)).isoformat()
        for row in self.db.all("SELECT id FROM conversations WHERE status='active' AND takeover=0 AND last_outbound_at<=?", cutoff):
            async with self.lock(row["id"]):
                conv = self.db.conversation(row["id"])
                if conv["status"] != "active":
                    continue
                if not conv["reminded"]:
                    conv["reminded"] = 1
                    self.event(conv, "reminder")
                    self.send(conv, replies.say("reminder", conv["lang"], brand=conv["brand"]))
                else:
                    conv["status"] = "needs_human"
                    self.event(conv, "handoff", "no reply after one reminder")
                self.db.save(conv)

    def conversation_dump(self, conv_id: str) -> dict | None:
        conv = self.db.conversation(conv_id)
        if not conv:
            return None
        for secret in ("tms_key", "phone_hash", "tenant"):
            conv.pop(secret, None)
        conv["messages"] = self.db.all("SELECT sender,text,ts FROM messages WHERE conv_id=? ORDER BY id", conv_id)
        conv["timeline"] = self.db.all("SELECT ts,type,detail FROM timeline WHERE conv_id=? ORDER BY id", conv_id)
        conv["writes"] = [{**w, "payload": json.loads(w["payload"])} for w in self.db.all(
            "SELECT action,payload,status,attempts,error FROM writes WHERE conv_id=? ORDER BY id", conv_id)]
        return conv
