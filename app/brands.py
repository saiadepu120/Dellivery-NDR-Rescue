"""Per-brand configuration (tone, allowed actions, languages), read from config/brands.json."""
import json

from .config import ROOT

ALL_ACTIONS = ["reattempt", "address", "payment-mode", "rto"]


def load() -> dict:
    path = ROOT / "config" / "brands.json"
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}


def brand_config(name: str) -> dict:
    data = load()
    base = {"tone": "friendly", "actions": ALL_ACTIONS, "languages": ["en", "hinglish", "hi", "ta"]}
    return {**base, **data.get("default", {}), **data.get(name, {})}
