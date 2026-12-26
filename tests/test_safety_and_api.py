import logging

from fastapi.testclient import TestClient

from app.clock import Clock
from app.config import Settings
from app.main import create_app
from app.pii import PIIFilter, mask
from tests.helpers import MONDAY


def test_masking():
    masked = mask("Imran here, call +91 98765 43210, pin 400021, upi imran@okbank", ("Imran",))
    for secret in ("98765", "43210", "400021", "imran@okbank", "Imran"):
        assert secret not in masked


def test_log_filter_masks_phone_numbers():
    record = logging.LogRecord("x", logging.INFO, "f", 1, "customer %s", ("9876543210",), None)
    PIIFilter().filter(record)
    assert "9876543210" not in record.getMessage()


def test_log_filter_preserves_http_status_but_masks_pii():
    record = logging.LogRecord("x", logging.WARNING, "f", 1,
                              "TMS GET failed (HTTP 500), phone 9876543210", (), None)
    PIIFilter().filter(record)
    assert "HTTP 500" in record.getMessage()
    assert "9876543210" not in record.getMessage()


def make_client(tmp_path, monkeypatch):
    monkeypatch.setenv("TMS_MODE", "fake")
    monkeypatch.setenv("EVAL_HOOKS", "1")
    monkeypatch.setenv("POLLER_ENABLED", "0")
    monkeypatch.setenv("DB_PATH", str(tmp_path / "api.db"))
    monkeypatch.setenv("CONSOLE_TOKEN", "secret")
    monkeypatch.setenv("LLM_API_KEY", "")
    return create_app(Settings(), Clock(MONDAY))


def test_eval_hooks_console_and_chat(tmp_path, monkeypatch):
    app = make_client(tmp_path, monkeypatch)
    with TestClient(app) as c:
        ndr = app.state.fake.add_ndr("CUSTOMER_NOT_REACHABLE")
        start = c.post("/api/eval/conversations", json={"awb": ndr["awb"], "tms_api_key": "k1"}).json()
        cid = start["conversation_id"]
        assert start["messages"][0]["text"]
        c.post(f"/api/eval/conversations/{cid}/messages", json={"text": "tomorrow evening"})
        done = c.post(f"/api/eval/conversations/{cid}/messages", json={"text": "yes"}).json()
        assert "booked" in done["messages"][0]["text"]
        assert len(app.state.fake.writes_for(ndr["awb"])) == 1

        assert c.get("/api/console/metrics").status_code == 401
        h = {"X-Console-Token": "secret"}
        assert c.get("/api/console/metrics", headers=h).json()["rescued"] == 1
        detail = c.get(f"/api/console/conversations/{cid}", headers=h).json()
        assert "tms_key" not in detail and detail["timeline"]
        assert c.get(f"/api/chat/{cid}", headers={"X-Chat-Token": "nope"}).status_code == 404
        assert c.get(f"/api/chat/{cid}", headers={"X-Chat-Token": detail["token"]}).json()["messages"]

        c.post(f"/api/console/conversations/{cid}/takeover", headers=h)
        assert c.post(f"/api/console/conversations/{cid}/send", headers=h, json={"text": "Hi"}).status_code == 200
        assert c.post("/api/console/demo", headers=h, json={"reason_code": "COD_NOT_READY"}).status_code == 200
        assert c.get("/console").status_code == 200 and c.get("/chat").status_code == 200
        preview = c.get("/review")
        assert preview.status_code == 200 and "fictional sample data" in preview.text
        root = c.get("/", follow_redirects=False)
        assert root.status_code == 307 and root.headers["location"] == "/review"


def test_eval_hooks_are_off_by_default(tmp_path, monkeypatch):
    app = make_client(tmp_path, monkeypatch)
    monkeypatch.setenv("EVAL_HOOKS", "0")
    with TestClient(create_app(Settings(), Clock(MONDAY))) as c:
        assert c.post("/api/eval/conversations", json={"awb": "x", "tms_api_key": "k"}).status_code == 404
    del app


def test_fake_local_console_does_not_need_a_token(tmp_path, monkeypatch):
    monkeypatch.setenv("TMS_MODE", "fake")
    monkeypatch.setenv("POLLER_ENABLED", "0")
    monkeypatch.setenv("DB_PATH", str(tmp_path / "public-fake.db"))
    monkeypatch.setenv("CONSOLE_TOKEN", "")
    with TestClient(create_app(Settings(), Clock(MONDAY))) as c:
        assert c.get("/api/console/metrics").status_code == 200
