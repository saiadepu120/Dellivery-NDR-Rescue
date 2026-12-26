import argparse
import asyncio
import json
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.agent import Agent  
from app.clock import Clock  
from app.config import Settings  
from app.db import DB  
from app.llm import LLM 
from app.tms import TMSClient  
from app.writeback import Outbox 


def redact(value):
    """Keep sandbox customer details and shipment identifiers out of terminal logs."""
    sensitive = {"name", "phone", "pincode", "line1", "landmark", "awb", "ndr_id"}
    if isinstance(value, dict):
        return {k: "[REDACTED]" if k.lower() in sensitive else redact(v) for k, v in value.items()}
    if isinstance(value, list):
        return [redact(item) for item in value]
    return value


def show(title: str, value) -> None:
    safe = redact(value)
    print(f"\n--- {title} ---\n{json.dumps(safe, indent=1, ensure_ascii=False)[:900]}")


async def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--key", default="")
    args = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")
    settings, clock = Settings(), Clock()
    tms = TMSClient(settings.tms_base_url)
    key = args.key or settings.tms_api_key or await tms.create_tenant("smoke-test")
    if not key:
        sys.exit("Could not read the key from POST /v1/sandbox/tenants. Check the response field name in app/tms.py.")
    print("TMS API key is loaded (value redacted).")

    page = await tms.request("GET", "/v1/ndr", key, params={"status": "open", "page": 1, "per_page": 2})
    show("NDR list", page)
    if not tms._items(page):
        sys.exit("No NDRs parsed. Add the list field name to TMSClient._items in app/tms.py.")
    show("pincode check", await tms.request("GET", "/v1/pincodes/400021", key))
    created = await tms.request("POST", "/v1/sandbox/ndr", key, json={
        "reason_code": "CUSTOMER_NOT_REACHABLE", "language": "en", "customer_name": "Smoke Test"})
    show("new sandbox NDR", created)
    awb = created.get("awb") or created.get("ndr", {}).get("awb")

    with tempfile.TemporaryDirectory() as folder:
        db = DB(str(Path(folder) / "s.db"))
        agent = Agent(db, tms, Outbox(db, tms, clock), LLM("", ""), clock)
        ndr = await tms.ndr_by_awb(key, awb)
        if not ndr:
            sys.exit("Could not find the new NDR by awb.")
        conv, sent = await agent.start(ndr, key)
        print("\nAgent:", [text.replace(awb, "[AWB]") for text in sent])
        offset, day = agent.open_dates()[-1]
        for text in (f"{day.day}th {day:%B} evening", "yes"):
            print("Customer:", text)
            replies = await agent.handle(conv["id"], text)
            print("Agent:", [reply.replace(awb, "[AWB]") for reply in replies])
        show("shipment after write-back", await tms.shipment(key, awb))
        show("writes", db.all("SELECT action,status,attempts,error FROM writes"))
        db.conn.close()
    await tms.close()


if __name__ == "__main__":
    asyncio.run(main())
