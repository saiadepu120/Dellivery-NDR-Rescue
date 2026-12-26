# Dellivery NDR Rescue

**Project submission** · Forward Deployed Engineer pilot

| | |
|---|---|
| Public repository | [saiadepu120/Dellivery-NDR-Rescue](https://github.com/saiadepu120/Dellivery-NDR-Rescue) |
| Live application | https://dellivery-ndr-rescue-rouge.vercel.app/ |
| Customer channel | WhatsApp-style web chat prototype |
| TMS | Dellivery sandbox API |

## What it does

The service reads failed-delivery (NDR) events from the TMS, starts a customer conversation, and gathers a confirmed action: a re-attempt slot, corrected address, prepaid switch, or RTO confirmation. It writes the outcome to the TMS and records a per-shipment timeline. The ops console provides a live work list, filters, conversation details, human takeover, and rescue metrics.

The conversation flow supports English, Hinglish, Hindi, and Tamil. It validates serviceable pincodes, sends one reminder, closes politely on refusal or abuse, and honors `STOP`. Replies use fixed templates; an optional LLM classifies masked text. The agent does not promise refunds or discounts.

## Requirements coverage

| Requirement | Implementation |
|---|---|
| M1 Discovery | [docs/discovery.md](docs/discovery.md): users, current process, targets, scope, assumptions, and risks |
| M2 TMS integration | Retries/backoff, 28-per-minute client limit, pagination, and idempotent writes in `app/tms.py` and `app/writeback.py` |
| M3 Conversation agent | Reason-based state machine, multilingual replies, structured outcomes, confirmation, reminder, and refusal/abuse handling |
| M4 Write-back and timeline | TMS actions plus per-shipment event history |
| M5 Ops console | `/console`: loads TMS NDRs by API page (20 per page), filters, conversation view, takeover, and contacted/resolved/rescued/time metrics; optional current-page sync |
| M6 Safety | PII masking, fixed safe replies, and opt-out handling |
| G1 Evaluation | 300-conversation evaluator and cost-per-rescue metric |
| G2 Brand configuration | Tone, allowed actions, and languages in `config/brands.json` |
| Bonus | Pincode serviceability and Hindi/Tamil scripts; voice calling is not implemented |

Automated evaluation hooks are available at the exact `/api/eval/conversations` and `/api/eval/conversations/{id}/messages` routes when `EVAL_HOOKS=1` is enabled on the deployment. They use the `tms_api_key` supplied in the start request; no console credential is needed by the evaluator.

## Verification

- `python -m pytest -q` — 23 passed.
- `python -m eval.run_eval` — 300/300 sample cases.
- `python -m eval.run_eval --chaos` — 300/300 with injected TMS failures and lost write responses.

These conversation results are against the supplied 300-case set, and the rules were developed with that set available. They demonstrate the implemented test behavior, not accuracy on unseen customer messages. The TMS integration was smoke-checked against the sandbox.

## Run locally

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python run.py
```

Open `http://localhost:8000/console`. For Vercel setup and test-hook commands, see [docs/DEPLOY.md](docs/DEPLOY.md). Design choices and pilot walkthrough notes are in [docs/architecture.md](docs/architecture.md) and [docs/walkthrough.md](docs/walkthrough.md).

## Deployment

Deploy on Vercel using [docs/DEPLOY.md](docs/DEPLOY.md), then replace the Live application row above with the Production URL before submitting. The evaluation deployment uses ephemeral SQLite storage; durable production operations need persistent shared storage and a durable worker. The customer channel is a WhatsApp-style web chat prototype; real WhatsApp delivery requires a messaging provider and onboarding.
