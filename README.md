# Dellivery NDR Rescue

A chat agent that contacts customers after a failed delivery, fixes the problem (new slot, corrected
address, prepaid, or return), writes the result back to the TMS, and gives the NDR desk a live console.

## Quick start (offline demo, no keys)
```bash
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python run.py                      # public preview: http://localhost:8000/review
                                   # staff console: http://localhost:8000/console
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

## Public review and console access

Open `/review` on the deployed URL for a public, read-only preview with fictional sample shipments. It uses no
customer data and needs no console token. The operational `/console` remains protected by `CONSOLE_TOKEN`; keep
that value in the host's environment settings, never in GitHub. The evaluation hooks are separate and are
enabled with `EVAL_HOOKS=1` on the deployment.

## Status
The local test suite passes 21 tests; the 300-case eval and chaos eval each score 300/300. The real TMS smoke
test also passed end to end, including a re-attempt write and shipment read-back. Running that smoke test
creates one sandbox NDR and schedules one sandbox re-attempt. It redacts the API key and customer details in
terminal output.

More: [learning guide](docs/LEARNING_GUIDE.md), [architecture](docs/architecture.md),
[deploy](docs/DEPLOY.md), [walkthrough prep](docs/walkthrough.md).
