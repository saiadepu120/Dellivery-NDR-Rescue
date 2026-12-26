# Architecture and design decisions

```
TMS ──webhook (hint)──┐
TMS ──poll / paged console read──┴─> main.py ─> agent.py (state machine) ─> replies.py (fixed text) ─> web chat
                                       │  nlu.py (rules) ─ llm.py (masked, classify only)
                                       ├─> writeback.py (outbox) ─> tms.py (limit, retry) ─> TMS
                                       └─> db.py (SQLite: chats, timeline, writes, opt-outs) ─> console
```

## Conversation states
`intent → slot | address → confirm → resolved`. Side exits: `closed`, `needs_human`, `opted_out`, `awaiting_write`.

## Decisions and trade-offs
| Decision | Why | What it costs |
|---|---|---|
| State machine, not a free-running LLM agent | Predictable, testable, writes only after "yes" | Less natural chat |
| Fixed reply templates | The bot cannot invent a discount or promise | Every new message needs four translations |
| Rules first, LLM to classify | Cheap, private, works if the AI is down | Rules alone generalise poorly (see README results) |
| Polling plus webhook | The webhook drops events | Up to one poll cycle of delay |
| SQLite, one process | Easy to run and inspect | Must move to Postgres and a queue before scaling |
| Never write a second value for one NDR | A courier penalty is worse than a desk ticket | Some changes need a human |

## How double booking is prevented
1. Key = hash(tenant, NDR id, action, payload). Same intent gives the same key, even after a restart.
2. The write is stored as `pending` before the call.
3. Timeouts and 5xx leave it `pending`; a background job replays it with the same key.
4. A different payload for an already pending or done action is blocked and handed to the desk.
5. A per-conversation lock processes one message at a time (single process only).

Limit: if the database is lost **and** the customer then picks a different slot, the new key differs, so the
TMS would not deduplicate it. Production needs a durable database.

## Rate limiting
28 calls per 60 s per key (limit 30), with background polling capped at 18 so live chats have room.
A 429 pauses the key for `Retry-After`.

## Before real production
WhatsApp Business API with approved templates, Postgres, a job queue, per-user desk logins and audit,
encryption and retention for personal data, alerting on pending writes and error rates.

## Throughput limit to know about
Each Vercel poll request reads one TMS page (up to 50 NDRs) and starts at most 10 new conversations to stay
within the function time limit. The console repeats the current page until its new NDRs are started, then
advances to `next_page`. The poller starts at most `AUTOSTART_PER_CYCLE` (10) conversations per background cycle.
The 30-minute first-contact target has not been load tested; full backlogs need a durable worker before rollout.
