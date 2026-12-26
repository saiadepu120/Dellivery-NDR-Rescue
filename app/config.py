"""All settings come from environment variables (see .env.example)."""
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def _load_dotenv() -> None:
    env = ROOT / ".env"
    if not env.exists():
        return
    for line in env.read_text(encoding="utf-8-sig").splitlines():
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            key, value = line.split("=", 1)
            os.environ.setdefault(key.strip(), value.strip())


class Settings:
    def __init__(self) -> None:
        _load_dotenv()
        env = os.environ.get
        self.tms_mode = env("TMS_MODE", "fake")  # fake | real
        self.tms_base_url = env("TMS_BASE_URL", "https://em6eedf3kv.ap-south-1.awsapprunner.com/")
        self.tms_api_key = env("TMS_API_KEY", "")
        self.db_path = env("DB_PATH", str(ROOT / "ndr.db"))
        self.console_token = env("CONSOLE_TOKEN", "dev-token" if self.tms_mode == "fake" else "")
        self.eval_hooks = env("EVAL_HOOKS", "0") == "1"
        self.poller_enabled = env("POLLER_ENABLED", "1") == "1"
        self.poll_seconds = int(env("POLL_SECONDS", "120"))
        self.autostart_per_cycle = int(env("AUTOSTART_PER_CYCLE", "10"))
        self.reminder_minutes = float(env("REMINDER_MINUTES", "30"))
        self.webhook_secret = env("WEBHOOK_SECRET", "")
        self.llm_provider = env("LLM_PROVIDER", "")  # gemini | groq | "" (rules only)
        self.llm_api_key = env("LLM_API_KEY", "")
        self.llm_model = env("LLM_MODEL", "")
        self.usd_inr = float(env("USD_INR", "90"))
        self.wa_message_inr = float(env("WA_MESSAGE_INR", "0.115"))
        self.gst = float(env("GST_RATE", "0.18"))
