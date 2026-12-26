# Publish and deploy

## 1. GitHub (the repo must be public and created after the brief unlocked)
Create an empty public repository on github.com, then from the project folder:
```bash
git init
git add .
git status          # confirm .env*, ndr.db and .vercel/ are not listed
git commit -m "Dellivery NDR rescue pilot"
git branch -M main
git remote add origin https://github.com/<you>/dellivery-ndr-rescue.git
git push -u origin main
```

## 2. Render (one option; any Docker host works)
1. Sign in at render.com with GitHub.
2. New → Blueprint → pick the repository (it reads `render.yaml`).
3. Enter `TMS_API_KEY`, `CONSOLE_TOKEN` (long and random) and `LLM_API_KEY`.
4. Deploy, then open `https://<your-app>/health`. Expect `"tms_mode": "real"` and `"llm": true`.

## 3. Vercel (evaluation deployment)

The FastAPI entrypoint is `index.py`. After logging in with `vercel login`, import the public GitHub repo in
Vercel or run `vercel link` from this folder. Set these in **Project → Settings → Environment Variables**;
never add their values to Git:

```text
TMS_MODE=real
TMS_BASE_URL=https://d2fx6o52qv8n2b.cloudfront.net
TMS_API_KEY=<sandbox key>
CONSOLE_TOKEN=<long random secret>
EVAL_HOOKS=1
POLLER_ENABLED=0
DB_PATH=/tmp/ndr.db
```

`LLM_PROVIDER` and `LLM_API_KEY` are optional. Deploy with `vercel --prod`, then check `/health` and `/review`.
`/review` is a public read-only preview using fictional data. `/console` remains token protected.

This is suitable for an evaluation URL, not durable live operations: `/tmp/ndr.db` is ephemeral and Vercel
instances do not share SQLite state. Use a persistent shared database and a durable worker before handling real
customer conversations or relying on reminders and pending-write retries.

## 4. Check the test hooks on the live URL
Take an AWB from the console, then:
```bash
curl -X POST https://<your-app>/api/eval/conversations -H "Content-Type: application/json" \
  -d '{"awb":"<AWB>","tms_api_key":"<KEY>"}'
curl -X POST https://<your-app>/api/eval/conversations/<id>/messages -H "Content-Type: application/json" \
  -d '{"text":"monday evening"}'
```

## Things to know
- Free instances may sleep when idle and lose local files. Open `/health` shortly before testing, and check
  the host's current terms.
- A restart clears chats and opt-outs stored in SQLite. Fine for a demo, not for real customers.
- Run one instance only: locks and rate limiting live in memory.
- The poller messages (simulated) up to `AUTOSTART_PER_CYCLE` new NDRs each cycle. Set `POLLER_ENABLED=0`
  if you want the sandbox rate limit free during testing with the same key.

## 5. Register the webhook (optional; polling already works)
Set `WEBHOOK_SECRET` on the host, then:
```bash
curl -X POST https://d2fx6o52qv8n2b.cloudfront.net/v1/webhooks -H "Authorization: Bearer <KEY>" \
  -H "Content-Type: application/json" -d '{"url":"https://<your-app>/api/tms/webhook?secret=<WEBHOOK_SECRET>"}'
```
