# Learn it by doing: 9 steps

Do them in order. Each has **Do**, **Look at**, **Try** and a question to answer in your own words.
You need Python 3.11 or newer, a code editor and Git.

## Step 1. Understand the problem (30 min)
**Do:** Read the brief and the kick-off call. List every rule in them on paper.
**Look at:** `docs/discovery.md`.
**Try:** Mark which speaker each rule came from (Ritu, Karan, Fatima).
**Answer:** Why is "rescued" in the console not the same as an RTO avoided?

## Step 2. Run it (15 min)
**Do:** Follow Quick start in the README. In the console, open a chat, choose "Open customer chat",
and reply "Monday evening", then "yes".
**Look at:** the KPI cards, TMS writes and timeline.
**Try:** Send "kal shaam" on a Saturday. Why is it refused?

## Step 3. The TMS client (1 h)
**Look at:** `app/tms.py`, `tests/test_tms.py`.
**Concepts:** retry, exponential backoff with jitter, rate limit, pagination, 4xx against 5xx.
**Try:** Make 4xx errors retry, run `python -m pytest -q`, watch the test fail, undo.
**Answer:** Why must a 422 never be retried?

## Step 4. Idempotency, the most important part (1 h)
**Look at:** `app/writeback.py`, `test_lost_response_never_double_books`.
**Try:** In `send`, temporarily pass a random key (`key + str(random.random())`) to `self.tms.write`.
Run the tests and see which break. Undo.
**Answer:** The TMS saved your write but you got a 500. What happens next, step by step?

## Step 5. Understanding messages (1.5 h)
**Look at:** `app/nlu.py`.
**Try:**
```bash
python -c "from datetime import date; from app.nlu import parse; print(parse('parso shaam ko', date(2026,12,28)))"
```
Then try five sentences of your own. Note the ones it gets wrong.
**Answer:** Why is "You people are useless, stop wasting my time" not an opt-out?

## Step 6. Add the AI fallback (45 min)
**Do:** Get a free API key from Google AI Studio (Gemini) or the Groq console. Copy `.env.example`
to `.env`; set `LLM_PROVIDER=gemini` and `LLM_API_KEY=...`.
```bash
python -m eval.run_eval eval/holdout2.jsonl          # before
python -m eval.run_eval eval/holdout2.jsonl --llm    # after
```
**Look at:** `app/llm.py`, `app/pii.py`, and `_understand` in `app/agent.py`.
Write the two scores down. Check that "LLM calls" is above 0. If it is 0 or the score is unchanged, look for
"LLM fallback failed" (run the app and send an unclear message), then check the key and model name.
**Answer:** Why does the model only label messages and never write replies?

## Step 7. The conversation flow (1.5 h)
**Look at:** `app/agent.py`: `_respond`, `_schedule`, `_address`, `_commit`, `tick`.
**Try:** Add a brand to `config/brands.json` that allows only `["reattempt"]`. Ask that brand to cancel.
What does the desk see?
**Exercise:** Add the missing reply for "what is your name". Write the test first.

## Step 8. Connect the real sandbox (45 min)
```bash
python scripts/smoke_test.py
```
It prints a key and the real response formats. **This is the first time the code meets the real TMS**, so
expect to adjust something. Likely places: `create_tenant`, `_items`, `pincode_ok` in `app/tms.py`, and
the `demo` route in `app/main.py`. Then set `TMS_MODE=real`, `TMS_API_KEY`, `CONSOLE_TOKEN` in `.env`.

## Step 9. Publish and deploy
Follow `docs/DEPLOY.md`, then rehearse `docs/walkthrough.md` aloud.

## If something breaks
| Symptom | Check |
|---|---|
| `ModuleNotFoundError` | Is the virtual environment active? Run from the project folder |
| Console asks for a token | `CONSOLE_TOKEN` in `.env` (default `dev-token` in fake mode only) |
| 401 from TMS | Wrong or missing `TMS_API_KEY` |
| Polling is slow in real mode | Expected: 2,000 events are 40 pages at under 30 calls a minute |
| Port in use | Set the `PORT` environment variable |
