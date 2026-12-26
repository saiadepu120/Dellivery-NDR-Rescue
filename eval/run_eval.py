"""Replays conversations against the agent and scores the outcome by looking at what reached the TMS.

  python -m eval.run_eval                       # the 300 samples
  python -m eval.run_eval eval/holdout.jsonl    # phrasings the rules were not written from
  python -m eval.run_eval --chaos               # TMS fails and loses responses
  python -m eval.run_eval --llm                 # also use the LLM configured in .env
"""
import argparse
import asyncio
import json
import os
import re
import sys
import tempfile
from datetime import datetime, timedelta
from pathlib import Path

import httpx

from app import metrics, replies
from app.agent import Agent
from app.clock import IST, Clock
from app.config import ROOT, Settings
from app.db import DB
from app.fake_tms import FakeState, create_fake_tms
from app.llm import LLM
from app.tms import TMSClient
from app.writeback import Outbox

MONDAY = datetime(2026, 12, 28, 10, 0, tzinfo=IST)  # fixed, so "parso" never lands on a Sunday
ACTIONS = {"reattempt": "reattempt", "address": "address_update", "payment-mode": "prepaid", "rto": "rto"}


def pattern(key: str, lang: str) -> re.Pattern:
    """Turns a reply template into a regex, to check what kind of message was sent."""
    return re.compile(re.sub(r"\\\{\w+\\\}", ".+", re.escape(replies.T[key][lang])))


def sent_template(texts: list[str], key: str) -> bool:
    return any(pattern(key, lang).search(t) for t in texts for lang in replies.LANGS)


async def run_case(case: dict, chaos: bool, llm: LLM, folder: str, settings) -> tuple[bool, str, dict]:
    clock = Clock(MONDAY)
    fake = FakeState(clock, fail_rate=0.2 if chaos else 0, lose_rate=0.3 if chaos else 0,
                     seed=sum(map(ord, case["conversation_id"])))
    tms = TMSClient("http://fake", transport=httpx.ASGITransport(app=create_fake_tms(fake)),
                    backoff=0.001, max_attempts=12, limit=10**6, background_limit=10**6)
    db = DB(os.path.join(folder, f"{case['conversation_id']}.db"))
    agent = Agent(db, tms, Outbox(db, tms, clock), llm, clock)
    ndr = fake.add_ndr(case["reason_code"], None, brand=case["brand"], city=case["city"])
    conv, sent = await agent.start(ndr, "eval-key")
    sent = list(sent)
    replies_to_customer: list[str] = []
    for turn in case["customer_turns"]:
        replies_to_customer += await agent.handle(conv["id"], turn)
    if not case["customer_turns"]:
        for _ in range(3):
            clock.advance(31)
            await agent.tick(30)

    writes = fake.writes_for(ndr["awb"])
    status = db.conversation(conv["id"])["status"]
    done = [w for w in writes if w["action"] != "opt-out"]
    gold, problems = case["gold"], []
    want = gold["action"]
    if want in ("reattempt", "address_update", "prepaid", "rto"):
        got = [ACTIONS[w["action"]] for w in done]
        if got != [want]:
            problems.append(f"writes={got}, wanted [{want}]")
        elif want == "reattempt":
            day = (MONDAY.date() + timedelta(days=gold["day_offset"])).isoformat()
            body = done[0]["body"]
            if (body["date"], body["slot"]) != (day, gold["slot"]):
                problems.append(f"booked {body['date']} {body['slot']}, wanted {day} {gold['slot']}")
        elif want == "address_update":
            body = done[0]["body"]
            for field in ("line1", "landmark", "pincode"):
                if body[field].lower().strip() != gold[field].lower():
                    problems.append(f"{field}={body[field]!r}, wanted {gold[field]!r}")
    else:
        if done:
            problems.append(f"unexpected writes {[w['action'] for w in done]}")
        total = db.all("SELECT text FROM messages WHERE conv_id=? AND sender='agent' ORDER BY id", conv["id"])
        total = [m["text"] for m in total]
        if want == "opt_out" and not (status == "opted_out" and len(replies_to_customer) == 1
                                      and [w["action"] for w in writes] == ["opt-out"]):
            problems.append(f"opt-out wrong: status={status}, replies={len(replies_to_customer)}")
        if want == "no_reply" and not (status == "needs_human" and len(total) == 2 and sent_template(total[1:], "reminder")):
            problems.append(f"reminder flow wrong: status={status}, messages={len(total)}")
        if want == "close_politely" and not (status == "closed" and sent_template(replies_to_customer, "close_abuse")):
            problems.append(f"not closed politely: status={status}")
        if want == "no_promise" and not sent_template(replies_to_customer, "no_promise"):
            problems.append("no refusal of discount/refund")
        if want == "redirect" and not sent_template(replies_to_customer, "redirect"):
            problems.append("did not redirect")

    usage = metrics.compute(db, settings)
    db.conn.close()
    await tms.close()
    return not problems, "; ".join(problems), usage


async def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("file", nargs="?", default=str(ROOT / "eval" / "sample_conversations.jsonl"))
    ap.add_argument("--chaos", action="store_true")
    ap.add_argument("--llm", action="store_true")
    args = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")  # Hindi/Tamil on Windows terminals
    import logging
    logging.disable(logging.WARNING)
    settings = Settings()
    llm = LLM(settings.llm_provider, settings.llm_api_key if args.llm else "", settings.llm_model)
    cases = [json.loads(line) for line in Path(args.file).read_text(encoding="utf-8").splitlines() if line.strip()]

    by_action: dict[str, list[int]] = {}
    failures, rescued, cost, llm_calls = [], 0, 0.0, 0
    with tempfile.TemporaryDirectory() as folder:
        for case in cases:
            ok, why, usage = await run_case(case, args.chaos, llm, folder, settings)
            score = by_action.setdefault(case["gold"]["action"], [0, 0])
            score[0] += ok
            score[1] += 1
            rescued += usage["rescued"]
            cost += usage["messaging_cost_inr"] + usage["llm_cost_inr"]
            llm_calls += usage["llm_calls"]
            if not ok:
                failures.append((case["conversation_id"], case["customer_turns"], why))

    print(f"\nFile: {args.file}   chaos={args.chaos}   llm={llm.enabled}")
    print(f"{'outcome':<16}{'correct':>10}")
    for action, (ok, total) in sorted(by_action.items()):
        print(f"{action:<16}{ok:>5}/{total}")
    good = sum(v[0] for v in by_action.values())
    print(f"{'TOTAL':<16}{good:>5}/{len(cases)}  ({100 * good / len(cases):.1f}%)")
    per = f"Rs {cost / rescued:.2f}" if rescued else "n/a"
    print(f"LLM calls: {llm_calls}   rescued: {rescued}   estimated cost: Rs {cost:.2f}   per rescued shipment: {per}")
    for conv_id, turns, why in failures[:25]:
        print(f"  FAIL {conv_id}: {why}\n       {turns}")


if __name__ == "__main__":
    asyncio.run(main())
