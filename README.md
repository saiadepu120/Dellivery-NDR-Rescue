# Dellivery NDR Rescue

A chat agent that contacts customers after a failed delivery, fixes the problem (new slot, corrected
address, prepaid, or return), writes the result back to the TMS, and gives the NDR desk a live console.

## Quick start (offline demo, no keys)
```bash
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python run.py                      # open http://localhost:8000  (console token: dev-token)
```

## Check it
```bash
python -m pytest -q                        # 21 tests
python -m eval.run_eval                    # 300 sample conversations
python -m eval.run_eval --chaos            # same, with TMS failures and lost responses
python -m eval.run_eval eval/holdout2.jsonl          # unseen phrasings, rules only
python -m eval.run_eval eval/holdout2.jsonl --llm    # same, with your AI key
```

## Measured results (rules only, against the built-in fake TMS)
| Set | Score | How to read it |
|---|---|---|
| 300 samples | 300/300 | Rules were written with these in view. Not a measure of new phrasing. |
| 300 samples with failure injection | 300/300 | Retries and idempotency hold up. |
| holdout (37) | 37/37 | First run was 20/37 (54%); rules were then improved on it. |
| holdout2 (20) | 9/20 | First run was 6/20 (30%); only two address bugs and two yes-words fixed since. |

**Turn the AI fallback on before being tested on unseen messages.** Its effect has not been measured yet.

## Requirements map
| Req | Where |
|---|---|
| M1 discovery | `docs/discovery.md` |
| M2 TMS client: retries, backoff, rate limit, pagination, idempotency | `app/tms.py`, `app/writeback.py`, `tests/test_tms.py` |
| M3 conversation agent | `app/agent.py`, `app/nlu.py`, `app/llm.py`, `app/replies.py` |
| M4 write-back and timeline | `app/writeback.py`, `timeline` table, console |
| M5 ops console | `web/console.html`, `app/main.py`, `app/metrics.py` |
| M6 safety | `app/pii.py`, fixed templates, `Agent.send` opt-out gate |
| G1 eval harness and cost | `eval/`, `app/metrics.py` |
| G2 per-brand config | `config/brands.json` |
| Bonus | pincode serviceability check; replies in Hindi and Tamil script. No voice call. |
| Test hooks | `POST /api/eval/conversations[...]`, set `EVAL_HOOKS=1` |

## Status
Tested only against `app/fake_tms.py`, built from the sandbox's documented endpoints. The docs do not give
response formats, so run `python scripts/smoke_test.py` against the real sandbox before deploying.

More: [learning guide](docs/LEARNING_GUIDE.md), [architecture](docs/architecture.md),
[deploy](docs/DEPLOY.md), [walkthrough prep](docs/walkthrough.md).
