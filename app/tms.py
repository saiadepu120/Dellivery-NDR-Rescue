"""TMS API client: rate limiting, retries with backoff, pagination, idempotent writes."""
import asyncio
import hashlib
import logging
import random
import time
from collections import deque

import httpx

log = logging.getLogger("tms")


class TMSUnavailable(Exception):
    """Retries exhausted. For a write, the outcome is UNKNOWN: replay with the same key."""


class TMSRejected(Exception):
    """A 4xx: the TMS understood the request and said no. Do not retry."""

    def __init__(self, status: int, body: str) -> None:
        super().__init__(f"TMS rejected ({status})")
        self.status, self.body = status, body


class TMSRateLimited(Exception):
    """The caller must retry after the upstream key's rate-limit window."""

    def __init__(self, retry_after: float) -> None:
        super().__init__("TMS rate limit reached")
        self.retry_after = retry_after


class RateLimiter:
    """Sliding 60s window. Background work gets a smaller share so live chats never starve."""

    def __init__(self, limit: int = 28, background_limit: int = 18, window: float = 60.0) -> None:
        self.limit, self.background_limit, self.window = limit, background_limit, window
        self.calls: deque[float] = deque()
        self.blocked_until = 0.0

    async def acquire(self, background: bool = False, max_wait: float | None = None) -> None:
        limit = self.background_limit if background else self.limit
        while True:
            now = time.monotonic()
            while self.calls and now - self.calls[0] >= self.window:
                self.calls.popleft()
            if now >= self.blocked_until and len(self.calls) < limit:
                self.calls.append(now)
                return
            if now < self.blocked_until:
                wait = self.blocked_until - now
            else:
                wait = self.window - (now - self.calls[len(self.calls) - limit])
            if max_wait is not None and wait > max_wait:
                raise TMSRateLimited(wait)
            await asyncio.sleep(max(wait, 0.05))


def tenant_of(api_key: str) -> str:
    return hashlib.sha256(api_key.encode()).hexdigest()[:12]


class TMSClient:
    def __init__(self, base_url: str, transport: httpx.AsyncBaseTransport | None = None,
                 max_attempts: int = 6, backoff: float = 0.5,
                 limit: int = 28, background_limit: int = 18) -> None:
        self.http = httpx.AsyncClient(base_url=base_url, transport=transport, timeout=15.0)
        self.max_attempts, self.backoff = max_attempts, backoff
        self._limits = (limit, background_limit)
        self._limiters: dict[str, RateLimiter] = {}
        self._ndr_page_cache: dict[tuple[str, int, int], tuple[float, list[dict], int | None, int | None]] = {}

    async def close(self) -> None:
        await self.http.aclose()

    def limiter(self, key: str) -> RateLimiter:
        return self._limiters.setdefault(key, RateLimiter(*self._limits))

    async def request(self, method: str, path: str, key: str, *, json=None, params=None,
                      idem_key: str | None = None, background: bool = False,
                      max_attempts: int | None = None, timeout: float | None = None,
                      retry_backoff: float | None = None, max_rate_wait: float | None = None) -> dict:
        headers = {"Authorization": f"Bearer {key}"}
        if idem_key:
            headers["Idempotency-Key"] = idem_key  # same key on every retry of this write
        attempt, throttled, last = 0, 0, ""
        attempts = self.max_attempts if max_attempts is None else max_attempts
        backoff = self.backoff if retry_backoff is None else retry_backoff
        while attempt < attempts:
            await self.limiter(key).acquire(background, max_rate_wait)
            try:
                res = await self.http.request(method, path, headers=headers, json=json, params=params,
                                              timeout=timeout)
            except httpx.HTTPError as exc:
                last = type(exc).__name__
            else:
                if res.status_code == 429 and throttled < 5:
                    throttled += 1
                    try:
                        delay = float(res.headers.get("Retry-After", "5"))
                    except ValueError:
                        delay = 5.0
                    delay = min(delay, 65)
                    self.limiter(key).blocked_until = time.monotonic() + delay
                    if max_rate_wait is not None:
                        raise TMSRateLimited(delay)
                    continue
                if res.status_code < 300:
                    try:
                        return res.json() if res.content else {}
                    except ValueError:
                        return {}
                if res.status_code < 500 and res.status_code not in (408, 429):
                    raise TMSRejected(res.status_code, res.text[:300])
                last = f"HTTP {res.status_code}"
            attempt += 1
            log.warning("TMS %s failed (%s), attempt %d/%d", method, last, attempt, attempts)
            if attempt < attempts:
                await asyncio.sleep(min(backoff * 2 ** (attempt - 1), 8) * (1 + random.random() / 4))
        raise TMSUnavailable(last)

    # ---- reads ----
    @staticmethod
    def _items(body) -> list[dict]:
        if isinstance(body, list):
            return body
        for name in ("items", "data", "ndr", "ndrs", "events", "results"):
            if isinstance(body.get(name), list):
                return body[name]
        return []

    async def iter_open_ndrs(self, key: str, max_pages: int = 100):
        page = 1
        for _ in range(max_pages):
            items, next_page, _ = await self.ndr_page(key, page, background=True)
            for item in items:
                yield item
            page = next_page
            if not page:
                return

    async def ndr_page(self, key: str, page: int = 1, *, per_page: int = 50,
                       background: bool = False, force_refresh: bool = False
                       ) -> tuple[list[dict], int | None, int | None]:
        cache_key = (tenant_of(key), page, per_page)
        cached = self._ndr_page_cache.get(cache_key)
        now = time.monotonic()
        if not force_refresh and cached and cached[0] > now:
            return cached[1], cached[2], cached[3]
        body = await self.request("GET", "/v1/ndr", key, background=background,
                                  params={"status": "open", "page": page, "per_page": per_page},
                                  max_attempts=2, timeout=4.0, retry_backoff=0.2, max_rate_wait=0.1)
        result = (self._items(body), body.get("next_page") if isinstance(body, dict) else None,
                  body.get("total") if isinstance(body, dict) else None)
        self._ndr_page_cache[cache_key] = (time.monotonic() + 5.0, *result)
        return result

    async def ndr_by_awb(self, key: str, awb: str) -> dict | None:
        body = await self.request("GET", "/v1/ndr", key, params={"awb": awb})
        if isinstance(body, dict) and body.get("awb") == awb:
            return body
        return next((n for n in self._items(body) if n.get("awb") == awb), None)

    async def shipment(self, key: str, awb: str) -> dict:
        return await self.request("GET", f"/v1/shipments/{awb}", key)

    async def pincode_ok(self, key: str, pincode: str) -> bool | None:
        """True/False, or None when the TMS cannot answer right now."""
        try:
            body = await self.request("GET", f"/v1/pincodes/{pincode}", key)
        except TMSRejected as exc:
            return False if exc.status in (400, 404, 422) else None
        except TMSUnavailable:
            return None
        return bool(body.get("serviceable", True))

    # ---- writes (always with an idempotency key) ----
    async def write(self, key: str, awb: str, action: str, payload: dict, idem_key: str) -> dict:
        return await self.request("POST", f"/v1/shipments/{awb}/{action}", key,
                                  json=payload, idem_key=idem_key)

    async def create_tenant(self, name: str) -> str:
        last = ""
        for attempt in range(1, self.max_attempts + 1):
            try:
                res = await self.http.post("/v1/sandbox/tenants", json={"name": name})
            except httpx.HTTPError as exc:
                last = f"{type(exc).__name__}: {exc}"
            else:
                if res.status_code < 300:
                    try:
                        body = res.json()
                    except ValueError as exc:
                        raise RuntimeError("TMS tenant creation returned invalid JSON") from exc
                    key = body.get("api_key") or body.get("key") or body.get("token")
                    if not key:
                        raise RuntimeError("TMS tenant creation succeeded but returned no API key")
                    return key
                detail = res.text.strip().replace("\n", " ")[:1000]
                last = f"HTTP {res.status_code}: {detail or '<empty response body>'}"
                # The sandbox docs explicitly instruct clients to retry 5xx.
                # A 4xx is a request/configuration error and should be surfaced.
                if res.status_code < 500:
                    raise RuntimeError(f"TMS tenant creation failed ({last})")

            log.warning("TMS tenant creation failed (%s), attempt %d/%d",
                        last, attempt, self.max_attempts)
            if attempt < self.max_attempts:
                await asyncio.sleep(min(self.backoff * 2 ** (attempt - 1), 8)
                                    * (1 + random.random() / 4))
        raise RuntimeError(f"TMS tenant creation failed after {self.max_attempts} attempts ({last})")
