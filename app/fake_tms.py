"""A local stand-in for the Dellivery TMS sandbox, built from its documented endpoints.

Used for offline demos, tests and the eval harness. It can inject failures:
  fail_rate  - return 500 without doing anything
  lose_rate  - DO the write, then return 500 (the response is "lost")
"""
import random
from datetime import date, timedelta

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from .clock import Clock

CITIES = {"Mumbai": "400021", "Delhi": "110016", "Bengaluru": "560038", "Lucknow": "226010",
          "Pune": "411021", "Chennai": "600020", "Coimbatore": "641012", "Patna": "800012"}
NAMES = ["Kavya Sharma", "Sneha Yadav", "Karthik Pillai", "Imran Khan", "Anjali Verma", "Suresh Kumar"]
BRANDS = ["boAt", "Plum", "Snitch", "Mamaearth", "Bewakoof", "Lenskart Lite"]
REASONS = ["CUSTOMER_NOT_REACHABLE", "ADDRESS_ISSUE", "COD_NOT_READY", "CUSTOMER_REFUSED", "FUTURE_DELIVERY_REQUESTED"]


class FakeState:
    def __init__(self, clock: Clock, fail_rate: float = 0.0, lose_rate: float = 0.0, seed: int = 1) -> None:
        self.clock, self.fail_rate, self.lose_rate = clock, fail_rate, lose_rate
        self.rng = random.Random(seed)
        self.ndrs: dict[str, dict] = {}       # awb -> event
        self.writes: list[dict] = []          # every write actually applied
        self.seen: dict[str, dict] = {}       # idempotency key -> response
        self.counter = 0

    def add_ndr(self, reason: str = "CUSTOMER_NOT_REACHABLE", language: str | None = None,
                name: str | None = None, brand: str | None = None, city: str | None = None) -> dict:
        self.counter += 1
        n = self.counter
        city = city or self.rng.choice(list(CITIES))
        event = {
            "ndr_id": f"NDRFAKE{n:05d}", "awb": f"DLVFAKE{n:06d}", "brand": brand or self.rng.choice(BRANDS),
            "reason_code": reason, "courier_remark": "Simulated attempt", "attempt_no": 1, "status": "open",
            "attempted_at": (self.clock.now() - timedelta(minutes=5)).isoformat(), "payment_mode": "COD",
            "cod_amount": 649,
            "customer": {"name": name or self.rng.choice(NAMES), "phone": f"9{n:09d}", "preferred_language": language},
            "address": {"line1": f"{n}, Civil Lines", "city": city, "pincode": CITIES.get(city, "110016")},
            "items": [{"sku": "SKU1", "name": "Kurta", "qty": 1}]}
        self.ndrs[event["awb"]] = event
        return event

    def writes_for(self, awb: str) -> list[dict]:
        return [w for w in self.writes if w["awb"] == awb]


def error(status: int, message: str) -> JSONResponse:
    return JSONResponse({"error": message}, status_code=status)


def create_fake_tms(state: FakeState) -> FastAPI:
    app = FastAPI()

    @app.middleware("http")
    async def auth_and_chaos(request: Request, call_next):
        if request.url.path != "/v1/sandbox/tenants":
            if not request.headers.get("authorization", "").startswith("Bearer "):
                return error(401, "missing key")
            if state.rng.random() < state.fail_rate:
                return error(500, "random failure")
        return await call_next(request)

    @app.post("/v1/sandbox/tenants")
    async def tenants(body: dict):
        return {"api_key": f"fake-{body.get('name', 'key')}"}

    @app.post("/v1/sandbox/ndr")
    async def create(body: dict):
        return state.add_ndr(body.get("reason_code", "CUSTOMER_NOT_REACHABLE"), body.get("language"),
                             body.get("customer_name"))

    @app.get("/v1/ndr")
    async def ndr_list(status: str = "", page: int = 1, per_page: int = 50, awb: str = ""):
        items = [n for n in state.ndrs.values() if (not awb or n["awb"] == awb) and (not status or n["status"] == status)]
        per_page = min(per_page, 50)
        chunk = items[(page - 1) * per_page: page * per_page]
        return {"items": chunk, "page": page, "next_page": page + 1 if page * per_page < len(items) else None}

    @app.get("/v1/shipments/{awb}")
    async def shipment(awb: str):
        if awb not in state.ndrs:
            return error(404, "unknown awb")
        return {"awb": awb, "status": state.ndrs[awb]["status"], "timeline": state.writes_for(awb)}

    @app.get("/v1/pincodes/{pincode}")
    async def pincode(pincode: str):
        ok = len(pincode) == 6 and pincode.isdigit() and not pincode.startswith(("0", "99"))
        return {"pincode": pincode, "serviceable": ok}

    @app.post("/v1/shipments/{awb}/{action}")
    async def write(awb: str, action: str, request: Request):
        if awb not in state.ndrs or action not in ("reattempt", "address", "payment-mode", "rto", "opt-out"):
            return error(404, "unknown")
        body = await request.json()
        key = request.headers.get("idempotency-key")
        if key and key in state.seen:
            return state.seen[key]  # deduplicated, like the real TMS
        if action == "reattempt":
            day = date.fromisoformat(body["date"])
            ahead = (day - state.clock.now().date()).days
            if not 0 <= ahead <= 3 or day.weekday() == 6 or body.get("slot") not in ("morning", "afternoon", "evening"):
                return error(422, "invalid date or slot")
        if action == "address" and (await pincode(body.get("pincode", "")))["serviceable"] is False:
            return error(422, "pincode not serviceable")
        state.writes.append({"awb": awb, "action": action, "body": body, "key": key})
        response = {"ok": True, "awb": awb, "action": action}
        if key:
            state.seen[key] = response
        if state.rng.random() < state.lose_rate:
            return error(500, "response lost after write")
        return response

    return app
