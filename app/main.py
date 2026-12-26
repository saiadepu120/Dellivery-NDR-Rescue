"""FastAPI app: eval test hooks, customer chat API, ops console API, webhook and poller."""
import asyncio
import hmac
import logging
from contextlib import asynccontextmanager

import httpx
from fastapi import Depends, FastAPI, Header, HTTPException, Query
from fastapi.responses import FileResponse, RedirectResponse
from pydantic import BaseModel, Field

from . import metrics
from .agent import Agent
from .brands import load as load_brand_configs
from .clock import Clock
from .config import ROOT, Settings
from .db import DB
from .fake_tms import REASONS, FakeState, create_fake_tms
from .llm import LLM
from .pii import setup_logging
from .tms import TMSClient, TMSRateLimited, TMSRejected, TMSUnavailable, tenant_of
from .writeback import Outbox

log = logging.getLogger("app")


class StartBody(BaseModel):
    awb: str = Field(max_length=64)
    tms_api_key: str = Field(max_length=256)


class TextBody(BaseModel):
    text: str = Field(min_length=1, max_length=1000)


def as_messages(texts: list[str]) -> dict:
    return {"messages": [{"text": t} for t in texts]}


def create_app(settings: Settings | None = None, clock: Clock | None = None,
               fake: FakeState | None = None, llm: LLM | None = None) -> FastAPI:
    settings = settings or Settings()
    clock = clock or Clock()
    setup_logging()
    if settings.tms_mode == "fake":
        fake = fake or FakeState(clock)
        tms = TMSClient("http://fake-tms", transport=httpx.ASGITransport(app=create_fake_tms(fake)),
                        backoff=0.05, limit=100_000, background_limit=100_000)
        default_key = settings.tms_api_key or "fake-demo"
    else:
        tms = TMSClient(settings.tms_base_url)
        default_key = settings.tms_api_key
    db = DB(settings.db_path)
    llm = llm or LLM(settings.llm_provider, settings.llm_api_key, settings.llm_model)
    agent = Agent(db, tms, Outbox(db, tms, clock), llm, clock)

    async def start_by_awb(awb: str, key: str):
        ndr = await tms.ndr_by_awb(key, awb)
        if not ndr:
            raise HTTPException(404, "no NDR for that awb")
        return await agent.start(ndr, key)

    async def poll_page(page: int, limit: int) -> tuple[int, int | None, int]:
        if not default_key:
            return 0, None, 0
        tenant = tenant_of(default_key)
        rows, next_page, _ = await tms.ndr_page(default_key, page)
        ndr_ids = [n.get("ndr_id") or n.get("id") for n in rows]
        ndr_ids = [ndr_id for ndr_id in ndr_ids if ndr_id]
        if ndr_ids:
            marks = ",".join("?" for _ in ndr_ids)
            known = {r["ndr_id"] for r in db.all(
                f"SELECT ndr_id FROM conversations WHERE tenant=? AND ndr_id IN ({marks})",
                tenant, *ndr_ids)}
        else:
            known = set()
        fresh = [n for n in rows if (n.get("ndr_id") or n.get("id")) not in known]
        fresh.sort(key=lambda n: n.get("attempted_at") or "", reverse=True)  # newest first: 30-minute target
        for ndr in fresh[:limit]:
            await agent.start(ndr, default_key)
        started = min(len(fresh), limit)
        remaining = max(0, len(fresh) - started)
        return started, (page if remaining else next_page), remaining

    async def poll_once() -> int:
        started, _, _ = await poll_page(1, settings.autostart_per_cycle)
        return started

    async def loop(interval: float, job, name: str):
        while True:
            try:
                await job()
            except Exception as exc:  # a background job must never die
                log.error("%s failed: %s %s", name, type(exc).__name__, exc)
            await asyncio.sleep(interval)

    @asynccontextmanager
    async def lifespan(_: FastAPI):
        # Reminder and outbox retry work is independent of NDR polling. This
        # lets deployments disable the poller while still honoring M3 reminders.
        jobs = [asyncio.create_task(loop(15, lambda: agent.tick(settings.reminder_minutes), "tick"))]
        if settings.poller_enabled:
            if settings.tms_mode == "fake" and not fake.ndrs:
                for reason in REASONS:
                    fake.add_ndr(reason)
            jobs.append(asyncio.create_task(loop(settings.poll_seconds, poll_once, "poller")))
        yield
        for job in jobs:
            job.cancel()
        await tms.close()
        await llm.http.aclose()

    app = FastAPI(title="Dellivery NDR Rescue", lifespan=lifespan)
    app.state.agent, app.state.db, app.state.fake, app.state.settings = agent, db, fake, settings
    app.state.poll_once = poll_once

    @app.exception_handler(TMSUnavailable)
    async def tms_down(_, __):
        from fastapi.responses import JSONResponse
        return JSONResponse({"detail": "TMS unavailable, please retry"}, status_code=503)

    @app.exception_handler(TMSRejected)
    async def tms_no(_, exc: TMSRejected):
        from fastapi.responses import JSONResponse
        return JSONResponse({"detail": f"TMS rejected the request ({exc.status})"}, status_code=502)

    @app.exception_handler(TMSRateLimited)
    async def tms_limited(_, exc: TMSRateLimited):
        from fastapi.responses import JSONResponse
        delay = max(1, int(exc.retry_after) + 1)
        return JSONResponse({"detail": f"TMS rate limit reached; retry in {delay} seconds"},
                            status_code=429, headers={"Retry-After": str(delay)})

    # ---------- pages ----------
    @app.get("/")
    async def home():
        return RedirectResponse("/console")

    @app.get("/console")
    async def console_page():
        return FileResponse(ROOT / "web" / "console.html")

    @app.get("/chat")
    async def chat_page():
        return FileResponse(ROOT / "web" / "chat.html")

    @app.get("/health")
    async def health():
        return {"ok": True, "tms_mode": settings.tms_mode, "llm": llm.enabled}

    # ---------- automated test hooks ----------
    if settings.eval_hooks:
        @app.post("/api/eval/conversations")
        async def eval_start(body: StartBody):
            conv, texts = await start_by_awb(body.awb, body.tms_api_key)
            return {"conversation_id": conv["id"], **as_messages(texts)}

        @app.post("/api/eval/conversations/{conv_id}/messages")
        async def eval_message(conv_id: str, body: TextBody):
            if not db.conversation(conv_id):
                raise HTTPException(404, "unknown conversation")
            return as_messages(await agent.handle(conv_id, body.text))

    # ---------- customer chat (the WhatsApp-style channel) ----------
    def chat_conv(conv_id: str, x_chat_token: str = Header("")) -> dict:
        conv = db.conversation(conv_id)
        if not conv or not hmac.compare_digest(conv["token"].encode(), x_chat_token.encode()):
            raise HTTPException(404, "conversation not found")
        return conv

    @app.get("/api/chat/{conv_id}")
    async def chat_get(conv: dict = Depends(chat_conv)):
        return {"brand": conv["brand"], "awb": conv["awb"], "messages": db.all(
            "SELECT sender,text,ts FROM messages WHERE conv_id=? ORDER BY id", conv["id"])}

    @app.post("/api/chat/{conv_id}/messages")
    async def chat_post(body: TextBody, conv: dict = Depends(chat_conv)):
        return as_messages(await agent.handle(conv["id"], body.text))

    # ---------- ops console ----------
    def ops() -> None:
        # Public pilot console: the brief does not require console authentication.
        return

    def must(conv_id: str) -> dict:
        conv = db.conversation(conv_id)
        if not conv:
            raise HTTPException(404, "unknown conversation")
        return conv

    @app.get("/api/console/conversations", dependencies=[Depends(ops)])
    async def console_list(status: str = "", reason: str = "", brand: str = "", lang: str = "", q: str = "",
                           page: int = Query(1, ge=1), per_page: int = Query(20, ge=1, le=100),
                           sync: bool = False):
        if not default_key:
            raise HTTPException(503, "TMS_API_KEY is not configured for this deployment")
        ndrs, next_page, total = await tms.ndr_page(
            default_key, page, per_page=per_page, force_refresh=sync)
        tenant = tenant_of(default_key)
        ndr_ids = [str(n.get("ndr_id") or n.get("id")) for n in ndrs if n.get("ndr_id") or n.get("id")]
        existing = {}
        if ndr_ids:
            marks = ",".join("?" for _ in ndr_ids)
            existing = {r["ndr_id"]: r for r in db.all(
                "SELECT id,ndr_id,brand,reason,lang,city,customer_name,status,outcome,takeover,created_at "
                f"FROM conversations WHERE tenant=? AND ndr_id IN ({marks})", tenant, *ndr_ids)}

        rows = []
        page_brands = set()
        for ndr in ndrs:
            ndr_id = str(ndr.get("ndr_id") or ndr.get("id") or "")
            customer = ndr.get("customer") if isinstance(ndr.get("customer"), dict) else {}
            address = ndr.get("address") if isinstance(ndr.get("address"), dict) else {}
            conv = existing.get(ndr_id)
            item = {
                "id": conv["id"] if conv else f"ndr:{ndr_id}",
                "conversation_id": conv["id"] if conv else None,
                "ndr_id": ndr_id,
                "awb": ndr.get("awb", ""),
                "brand": (conv["brand"] if conv else ndr.get("brand", "")),
                "reason": (conv["reason"] if conv else ndr.get("reason_code", "")),
                "lang": (conv["lang"] if conv else (customer.get("preferred_language") or ndr.get("language") or "en")),
                "city": (conv["city"] if conv else address.get("city", "")),
                "customer_name": (conv["customer_name"] if conv else (customer.get("name") or ndr.get("customer_name", ""))),
                "status": conv["status"] if conv else "not_contacted",
                "outcome": conv["outcome"] if conv else "",
                "takeover": conv["takeover"] if conv else 0,
                "created_at": conv["created_at"] if conv else ndr.get("attempted_at", ""),
            }
            if item["brand"]:
                page_brands.add(item["brand"])
            if status and item["status"] != status:
                continue
            if reason and item["reason"] != reason:
                continue
            if brand and item["brand"] != brand:
                continue
            if lang and item["lang"] != lang:
                continue
            if q and q.casefold() not in (item["awb"] + " " + item["customer_name"]).casefold():
                continue
            rows.append(item)

        brands = sorted((set(load_brand_configs()) - {"default"}) | page_brands)
        pages = max(1, (total + per_page - 1) // per_page) if total is not None else max(page, page + (1 if next_page else 0))
        return {"conversations": rows, "brands": brands, "total": total or 0, "page": page,
                "per_page": per_page, "pages": pages, "next_page": next_page}

    @app.get("/api/console/metrics", dependencies=[Depends(ops)])
    async def console_metrics():
        return metrics.compute(db, settings)

    @app.get("/api/console/conversations/{conv_id}", dependencies=[Depends(ops)])
    async def console_one(conv_id: str):
        must(conv_id)
        return agent.conversation_dump(conv_id)

    @app.post("/api/console/ndr/{awb}/start", dependencies=[Depends(ops)])
    async def console_start(awb: str):
        if not default_key:
            raise HTTPException(503, "TMS_API_KEY is not configured for this deployment")
        conv, messages = await start_by_awb(awb, default_key)
        return {"conversation_id": conv["id"], "messages": as_messages(messages)["messages"]}

    async def set_takeover(conv_id: str, on: bool) -> dict:
        async with agent.lock(conv_id):
            conv = must(conv_id)
            conv["takeover"] = int(on)
            if not on and conv["status"] == "needs_human":
                conv["status"], conv["state"], conv["ctx"] = "active", "intent", {}
            agent.event(conv, "takeover" if on else "released_to_bot", "ops desk")
            db.save(conv)
        return {"ok": True}

    @app.post("/api/console/conversations/{conv_id}/takeover", dependencies=[Depends(ops)])
    async def takeover(conv_id: str):
        return await set_takeover(conv_id, True)

    @app.post("/api/console/conversations/{conv_id}/release", dependencies=[Depends(ops)])
    async def release(conv_id: str):
        return await set_takeover(conv_id, False)

    @app.post("/api/console/conversations/{conv_id}/send", dependencies=[Depends(ops)])
    async def human_send(conv_id: str, body: TextBody):
        async with agent.lock(conv_id):
            conv = must(conv_id)
            if not conv["takeover"]:
                raise HTTPException(409, "take over the chat first")
            sent = agent.send(conv, body.text, sender="human")
            db.save(conv)
        if sent is None:
            raise HTTPException(409, "customer has opted out; message not sent")
        return {"ok": True}

    @app.post("/api/console/poll", dependencies=[Depends(ops)])
    async def poll_now(page: int = Query(1, ge=1)):
        if not default_key:
            raise HTTPException(503, "TMS_API_KEY is not configured for this deployment")
        started, next_page, remaining = await poll_page(page, min(10, settings.autostart_per_cycle))
        return {"started": started, "page": page, "next_page": next_page, "remaining": remaining}

    # ---------- TMS webhook (a hint only: we re-read the NDR from the TMS) ----------
    @app.post("/api/tms/webhook")
    async def webhook(body: dict, secret: str = ""):
        if not settings.webhook_secret or not hmac.compare_digest(secret.encode(), settings.webhook_secret.encode()):
            raise HTTPException(401, "bad secret")
        awb = body.get("awb") or (body.get("data") or {}).get("awb")
        if not awb or not default_key:
            raise HTTPException(422, "no awb")
        await start_by_awb(str(awb), default_key)
        return {"ok": True}

    return app
