import asyncio
import json
from datetime import datetime

import httpx

from app.agent import Agent
from app.clock import IST, Clock
from app.db import DB
from app.fake_tms import FakeState, create_fake_tms
from app.llm import LLM
from app.tms import TMSClient
from app.writeback import Outbox

MONDAY = datetime(2026, 12, 28, 10, 0, tzinfo=IST)
FRIDAY = datetime(2026, 12, 25, 10, 0, tzinfo=IST)


def run(coro):
    return asyncio.run(coro)


class World:
    def __init__(self, tmp_path, now=MONDAY, llm=None, **chaos):
        self.clock = Clock(now)
        self.fake = FakeState(self.clock, **chaos)
        self.tms = TMSClient("http://fake", transport=httpx.ASGITransport(app=create_fake_tms(self.fake)),
                             backoff=0.001, limit=10**6, background_limit=10**6)
        self.db = DB(str(tmp_path / "t.db"))
        self.agent = Agent(self.db, self.tms, Outbox(self.db, self.tms, self.clock), llm or LLM("", ""), self.clock)

    async def start(self, reason="CUSTOMER_NOT_REACHABLE", **kw):
        ndr = self.fake.add_ndr(reason, **kw)
        conv, _ = await self.agent.start(ndr, "test-key")
        return ndr, conv["id"]

    async def chat(self, conv_id, *texts):
        out = []
        for text in texts:
            out = await self.agent.handle(conv_id, text)
        return out

    def status(self, conv_id):
        return self.db.conversation(conv_id)["status"]

    def messages(self, conv_id, sender="agent"):
        return [r["text"] for r in self.db.all("SELECT text FROM messages WHERE conv_id=? AND sender=? ORDER BY id", conv_id, sender)]
