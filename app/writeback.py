"""Outbox for TMS writes. Rules that prevent double booking:
1. One write per (shipment NDR, action). A different payload is refused and goes to a human.
2. The idempotency key is derived from the content, stored BEFORE the call, and reused on retry.
3. An unknown outcome (timeout / 500) stays 'pending' and is replayed with the same key.
"""
import hashlib
import json

from .tms import TMSClient, TMSRejected, TMSUnavailable


def idem_key(tenant: str, ndr_id: str, action: str, payload: dict) -> str:
    raw = json.dumps([tenant, ndr_id, action, payload], sort_keys=True, ensure_ascii=False)
    return "ndr-" + hashlib.sha256(raw.encode()).hexdigest()[:32]


class Outbox:
    def __init__(self, db, tms: TMSClient, clock) -> None:
        self.db, self.tms, self.clock = db, tms, clock

    async def submit(self, conv: dict, action: str, payload: dict) -> str:
        """Returns done | pending | rejected | conflict."""
        key = idem_key(conv["tenant"], conv["ndr_id"], action, payload)
        other = self.db.one(
            "SELECT * FROM writes WHERE tenant=? AND ndr_id=? AND action=? AND status IN ('pending','done')",
            conv["tenant"], conv["ndr_id"], action)
        if other and other["idem_key"] != key:
            self._log(conv["id"], "write_blocked", f"{action}: a different value was already sent")
            return "conflict"
        if other and other["status"] == "done":
            return "done"
        if not other and not self.db.one("SELECT 1 FROM writes WHERE idem_key=?", key):
            self.db.insert("writes", conv_id=conv["id"], tenant=conv["tenant"], ndr_id=conv["ndr_id"],
                           awb=conv["awb"], action=action, payload=json.dumps(payload, ensure_ascii=False),
                           idem_key=key, status="pending", created_at=self.clock.now().isoformat())
        return await self.send(key, conv["tms_key"])

    async def send(self, key: str, tms_key: str) -> str:
        row = self.db.one("SELECT * FROM writes WHERE idem_key=?", key)
        self.db.run("UPDATE writes SET attempts=attempts+1, status='pending' WHERE idem_key=?", key)
        self._log(row["conv_id"], "write_attempt", row["action"])
        try:
            await self.tms.write(tms_key, row["awb"], row["action"], json.loads(row["payload"]), key)
        except TMSRejected as exc:
            self.db.run("UPDATE writes SET status='failed', error=? WHERE idem_key=?", exc.body, key)
            self._log(row["conv_id"], "write_rejected", f"{row['action']}: HTTP {exc.status}")
            return "rejected"
        except TMSUnavailable as exc:
            self.db.run("UPDATE writes SET error=? WHERE idem_key=?", str(exc), key)
            self._log(row["conv_id"], "write_pending", f"{row['action']}: TMS unavailable, will retry")
            return "pending"
        self.db.run("UPDATE writes SET status='done', error=NULL WHERE idem_key=?", key)
        self._log(row["conv_id"], "write_done", row["action"])
        return "done"

    def _log(self, conv_id: str, kind: str, detail: str) -> None:
        self.db.insert("timeline", conv_id=conv_id, ts=self.clock.now().isoformat(), type=kind, detail=detail)
