"""Ops metrics and cost per rescued shipment."""
from datetime import datetime
from statistics import median

from .llm import PROVIDERS

RESCUE = ("reattempt", "address_update", "prepaid")


def _minutes(start: str, end: str) -> float:
    parse = lambda s: datetime.fromisoformat(s.replace("Z", "+00:00"))
    return (parse(end) - parse(start)).total_seconds() / 60


def compute(db, settings) -> dict:
    convs = db.all("SELECT * FROM conversations")
    contacted = {r["conv_id"] for r in db.all("SELECT DISTINCT conv_id FROM messages WHERE sender IN ('agent','human')")}
    replied = {r["conv_id"] for r in db.all("SELECT DISTINCT conv_id FROM messages WHERE sender='customer'")}
    resolved = [c for c in convs if c["status"] == "resolved"]
    rescued = [c for c in resolved if c["outcome"] in RESCUE]
    times = [_minutes(c["created_at"], c["resolved_at"]) for c in resolved if c["resolved_at"]]
    first = [_minutes(c["attempted_at"], c["created_at"]) for c in convs if c["attempted_at"] and c["id"] in contacted]

    sent = db.one("SELECT COUNT(*) n FROM messages WHERE sender IN ('agent','human')")["n"]
    usage = db.one("SELECT COALESCE(SUM(input_tokens),0) i, COALESCE(SUM(output_tokens),0) o, COUNT(*) n FROM llm_usage")
    _, _, price_in, price_out = PROVIDERS.get(settings.llm_provider, PROVIDERS["gemini"])
    llm_inr = (usage["i"] * price_in + usage["o"] * price_out) / 1_000_000 * settings.usd_inr
    wa_inr = sent * settings.wa_message_inr * (1 + settings.gst)
    total = llm_inr + wa_inr

    def pct(part: int, whole: int) -> float:
        return round(100 * part / whole, 1) if whole else 0.0

    return {
        "conversations": len(convs), "contacted": len(contacted), "replied": len(replied),
        "resolved": len(resolved), "rescued": len(rescued), "rescued_pct": pct(len(rescued), len(contacted)),
        "needs_human": sum(c["status"] == "needs_human" for c in convs),
        "opted_out": sum(c["status"] == "opted_out" for c in convs),
        "pending_writes": db.one("SELECT COUNT(*) n FROM writes WHERE status='pending'")["n"],
        "median_minutes_to_resolve": round(median(times), 1) if times else None,
        "median_minutes_to_first_contact": round(median(first), 1) if first else None,
        "messages_sent": sent, "llm_calls": usage["n"], "llm_cost_inr": round(llm_inr, 4),
        "messaging_cost_inr": round(wa_inr, 2), "total_cost_inr": round(total, 2),
        "cost_per_rescued_inr": round(total / len(rescued), 2) if rescued else None,
    }
