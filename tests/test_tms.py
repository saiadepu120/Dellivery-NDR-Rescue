import httpx
import pytest

from app.tms import RateLimiter, TMSClient, TMSRejected, TMSUnavailable
from tests.helpers import World, run


def client(handler, **kw):
    return TMSClient("http://t", transport=httpx.MockTransport(handler), backoff=0.001, **kw)


def test_retries_5xx_then_succeeds_with_same_idempotency_key():
    keys = []

    def handler(req):
        keys.append(req.headers["idempotency-key"])
        return httpx.Response(500 if len(keys) < 3 else 200, json={"ok": True})

    assert run(client(handler).write("k", "A1", "rto", {}, "idem-1")) == {"ok": True}
    assert keys == ["idem-1"] * 3


def test_4xx_is_not_retried():
    calls = []

    def handler(req):
        calls.append(1)
        return httpx.Response(422, json={"error": "bad"})

    with pytest.raises(TMSRejected):
        run(client(handler).write("k", "A1", "rto", {}, "x"))
    assert len(calls) == 1


def test_gives_up_after_max_attempts():
    with pytest.raises(TMSUnavailable):
        run(client(lambda r: httpx.Response(503), max_attempts=3).shipment("k", "A1"))


def test_429_honours_retry_after():
    calls = []

    def handler(req):
        calls.append(1)
        return httpx.Response(429, headers={"Retry-After": "0.05"}) if len(calls) == 1 else httpx.Response(200, json={})

    run(client(handler).shipment("k", "A1"))
    assert len(calls) == 2


def test_rate_limiter_blocks_after_limit():
    async def go():
        import time
        limiter = RateLimiter(limit=3, background_limit=2, window=0.3)
        start = time.monotonic()
        for _ in range(4):
            await limiter.acquire()
        return time.monotonic() - start

    assert run(go()) >= 0.28


def test_pagination_reads_every_page(tmp_path):
    w = World(tmp_path)
    for _ in range(120):
        w.fake.add_ndr()

    async def go():
        return [n async for n in w.tms.iter_open_ndrs("k")]

    assert len(run(go())) == 120
