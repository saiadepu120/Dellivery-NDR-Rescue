# Deploy to Vercel

## 1. Import the GitHub repository

1. Sign in at [vercel.com](https://vercel.com) with the GitHub account that can access `saiadepu120/Dellivery-NDR-Rescue`.
2. Select **Add New → Project**, import `Dellivery-NDR-Rescue`, and keep the project root set to the repository root.
3. Vercel detects the FastAPI app from `requirements.txt` and `index.py`. No custom build command or `vercel.json` is needed.

## 2. Add production environment variables

In **Project → Settings → Environment Variables**, add these for **Production**:

| Name | Value |
|---|---|
| `TMS_MODE` | `real` |
| `TMS_BASE_URL` | `https://d2fx6o52qv8n2b.cloudfront.net` |
| `TMS_API_KEY` | Your private Dellivery sandbox key |
| `CONSOLE_TOKEN` | A long random secret you generate and keep private |
| `EVAL_HOOKS` | `1` |
| `POLLER_ENABLED` | `0` |
| `DB_PATH` | `/tmp/ndr.db` |

Do not put secret values in GitHub, the README, or a public submission. The evaluator uses the `tms_api_key` in its start request and does not need your console token. The `/console` page prompts for the private console token when it loads its data.

`POLLER_ENABLED=0` avoids background TMS polling during evaluation. Evaluation requests still read the requested NDR from the TMS. `LLM_PROVIDER` and `LLM_API_KEY` are optional; the rules-based flow works without them.

## 3. Deploy

Select **Deploy** in Vercel. For later commits, Vercel deploys the connected production branch automatically. If you add or change environment variables after deployment, redeploy the project for them to take effect.

Copy the Production URL from the Vercel project overview. Open `<production-url>/health`; it should return JSON with `"ok":true` and `"tms_mode":"real"`. Open `<production-url>/console` to confirm the console page loads; enter the private console token when prompted.

## 4. Check the evaluator hooks

Choose an open AWB from the Dellivery sandbox and use that same sandbox key in the request body:

```powershell
$base = "https://YOUR-PROJECT.vercel.app"
$body = @{ awb = "YOUR_OPEN_AWB"; tms_api_key = "YOUR_TMS_KEY" } | ConvertTo-Json -Compress
$start = Invoke-RestMethod -Method Post -Uri "$base/api/eval/conversations" -ContentType "application/json" -Body $body
$start
```

Send a customer reply using the returned conversation ID:

```powershell
$reply = @{ text = "Tomorrow evening works" } | ConvertTo-Json -Compress
Invoke-RestMethod -Method Post -Uri "$base/api/eval/conversations/$($start.conversation_id)/messages" -ContentType "application/json" -Body $reply
```

The first response should include `conversation_id` and `messages`; the second should include the agent's reply messages after it has acted. Use a reply that matches the shipment's proposed action when checking a write-back.

## Deployment limits

`/tmp/ndr.db` is ephemeral on Vercel and instances do not share SQLite state. This is suitable for an evaluation deployment, not durable live operations: restarts can lose conversations, opt-outs, timelines, and pending writes. Real customer operations need persistent shared storage and a durable background worker. The web chat is a prototype channel; real WhatsApp delivery requires a messaging provider and its onboarding.
