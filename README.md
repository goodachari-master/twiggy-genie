# Twiggy + Genie — TiDB, Groq and Workers AI

React + FastAPI + authenticated Streamable HTTP MCP. Database: **TiDB Cloud Starter** through the MySQL/PyMySQL driver with verified TLS. AI: **Groq first, Cloudflare Workers AI fallback**. No Ollama, local Llama model, Cloudflare Tunnel or GPU is required for chat. The app server itself still needs to run on your Mac or a host. Connecting external database/AI services does not deploy the website automatically.

The project remains 29 maintained source files. Runtime backups, virtual environments, dependencies and compiled assets are excluded. Start with `python3 setup.py`; no `runc.py`.

## Apply the focused update

Stop the app with Ctrl+C. From the existing project folder run the downloaded `Twiggy_Cloud_Fixes.py`. It backs up changed source and private `.env` under `runtime/twiggy-updates/`. It does not connect to or modify any database. Your old MySQL configuration remains in `.env`/backup, but TiDB mode uses **only `TIDB_*`**; an old `TWIGGY_DATABASE_URL` is ignored in TiDB mode.

The updater prints its backup path. To undo source/config changes, run the same updater with `--restore BACKUP_FOLDER` before restarting. Do not run the older Local Fixes updater afterwards: that would restore the previous local-AI architecture.

## 1. TiDB connection

In the TiDB Cloud console, open your Starter instance → Connect → select Python/PyMySQL, and copy its host, port, full username and password into private `.env`. Do not put credentials in frontend code or send them in chat.

Create your app database once in TiDB SQL Editor (or use an existing dedicated database):

```sql
CREATE DATABASE IF NOT EXISTS twiggy_genie;
```

Fill in `.env`:

```dotenv
DATABASE_PROVIDER=tidb
TIDB_HOST=your-host-from-tidb-connect
TIDB_PORT=4000
TIDB_USER=your-full-tidb-username
TIDB_PASSWORD="your-private-password"
TIDB_DATABASE=twiggy_genie
```

Use the exact port from your connection dialog. The driver verifies both the certificate chain and hostname, using certifi's CA bundle. `TIDB_CA_CERT` can specify a custom CA file if needed; disabling verification is not offered. Connections initialize pessimistic transaction mode for cart/order row locks. Setup checks `SELECT 1`; application startup creates the schema and seeds the supplied 120 restaurants and 3,000 dishes when empty.

**Existing local accounts/orders are not automatically migrated.** The local MySQL database is left intact. An empty TiDB database starts fresh; register again there. Do not assume changing the connection setting transfers data. TiDB mode never tries to install/start local MySQL or create a database on the wrong server.

## 2. Cloud AI credentials

Get a Groq API key from Groq Console. In Cloudflare Dashboard → Workers AI → Use REST API, create the Workers AI API token and copy the Account ID. Use the Workers AI token template (Read/Edit permissions); a Tunnel token is not an AI token.

```dotenv
AGENT_MODE=cloud
GROQ_API_KEY=your-private-groq-key
GROQ_MODEL=openai/gpt-oss-20b
CLOUDFLARE_ACCOUNT_ID=your-32-character-account-id
CLOUDFLARE_API_TOKEN=your-private-workers-ai-token
CLOUDFLARE_MODEL=@cf/google/gemma-4-26b-a4b-it
AI_MAX_OUTPUT_TOKENS=512
AI_REQUESTS_PER_MINUTE=12
```

Models are configurable because catalogs/access can change. Defaults were checked against official documentation for this update. Cloudflare's older `llama-3.1-8b-instruct` page now redirects to an unavailable-model page; it is not the default. Available models, free allocations and billing depend on your account. **Fallback does not create unlimited free tokens.** Check both dashboards before enabling paid usage.

## 3. Start

```sh
python3 setup.py
```

Setup creates/reuses a Python 3.11–3.13 venv, installs dependencies, checks TiDB, builds the frontend with Node.js 22+, and starts the app. Open **http://127.0.0.1:8000**. Sign in/register on the selected database, set your address/diet/allergens/budget, and ask Genie for food. Startup reports credentials as configured, not as live-verified; the first actual model request verifies provider access without spending tokens on repeated health probes.

`python3 setup.py --check` checks DB/build without serving. Optional speech recognition still uses server-side Whisper, separate from chat AI. Existing cached Whisper/system voices continue to work. `python3 setup.py --voice` prepares the small speech model if voice is wanted; ordinary startup does **not** download any model. macOS `say`/Linux `espeak` provides speech output. Recording works on localhost/HTTPS; physical device voice support must be tested locally. No local language model is called as an AI fallback.

## Failover and token reduction

1. Exact greetings, cart views, selections, quantity commands, confirmations and supported preview questions run in code with **zero LLM tokens**. Extra wording such as “make it two and no peanuts” goes through the model, so new constraints are not silently dropped.
2. Other messages make one compact intent-parsing call: concise stable system prompt, current diet/allergens/budget, active filters, at most six small dish references, and at most four recent messages of 384 characters each. Full menus/descriptions and saved address/password/email fields are excluded. Current user text and stored restrictions are not silently truncated.
3. The response budget defaults to 512 tokens. Groq GPT-OSS uses low reasoning effort. Only final answer content is read; reasoning fields are neither surfaced nor stored. Ordinary commerce responses are constructed from tool results without a second model call.
4. Groq 429 errors use `Retry-After` and relevant exhausted-resource reset headers. During cooldown, requests go directly to Workers AI. After the cooldown, the next AI-requiring user request tries Groq again. One shared provider lock prevents simultaneous users from triggering a retry storm.
5. Timeouts/server failures use bounded backoff. Invalid credentials/model access use a longer cooldown; correcting configuration and restarting clears it. If both providers are unavailable, the app explains the problem and keeps the cart. Manual ordering and exact workflow commands remain usable. It does not guess a successful order.
6. At most one request per provider per user turn; no infinite retries or background inference pings. A successful response that reports zero remaining quota also starts cooldown. Provider status is cached local state and does not consume model tokens. Cooldowns reset on process restart; a restart can cause one new probe.
7. Usage includes provider attempts and reported token counts. Missing usage is marked unknown. Cloud cost is `null`, not falsely `$0`; actual billing is in provider dashboards. Workflow-only turns report zero model cost. No arbitrary user-response cache is used, avoiding stale cart/allergy answers and cross-user cache leakage.

## Preserved safeguards and UI

Diet/allergen validation, explicit extra constraints, one restaurant per cart, fee-inclusive budgets, closed-restaurant rules and per-user/group ownership remain in backend code. Profile edits retain cart lines and invalidate affected previews. Unclear selections ask a question. Checkout requires a five-minute confirmation bound to the user and current quote/version; orders above ₹2,000 need separate acknowledgement. Placement and high-value acknowledgement are safely retried with the same confirmation ID.

Guest restaurant/menu browsing, back navigation, clear chat, English/Hindi interface, live cart/order SSE, group subtotals, mobile layout, Twiggy favicon, explicit restaurant-switch confirmation and exclusive voice playback remain. Some technical errors are English. Optional microphone/system audio cannot be validated through provider API mocks; a browser cannot mute unrelated apps.

Dataset IDs and supplied intents are unchanged. Vegan is not offered because the supplied fields do not reliably identify it. Delivery fee is a disclosed ₹20 app fee per restaurant order; amounts use integer paise. ETA = dish prep + distance travel estimate; absent coordinates use a labelled city-centre estimate. Source `is_open` controls demo restaurant availability. Unknown allergen data is not considered safe; kitchen cross-contact is not independently verified. Orders/delivery are simulations, with no real payments.

## MCP and evaluation

MCP endpoint: `http://127.0.0.1:8000/mcp`, Streamable HTTP, per-user bearer authentication. Enable `ENABLE_EVAL_TOKEN=1` only for trusted evaluation, restart and obtain a fresh user token:

```sh
curl -X POST http://127.0.0.1:8000/api/eval/token \
  -H 'Content-Type: application/json' \
  -d '{"diet":"veg","allergens":["peanuts"],"city":"Bengaluru","budget":500}'
```

Use the returned token as `Authorization: Bearer TOKEN` in MCP Inspector. Set an address with `set_delivery_address` before checkout. Required tools are search_restaurants, get_menu, add_to_cart, view_cart, preview_order, place_order, track_order, cancel_order; extra tools support address, constraints, acknowledgements and atomic cart changes. Both Genie and browser commerce invoke the same official MCP client.

Use a **disposable database** for tests. With the app running and eval token enabled:

```sh
.venv/bin/python -m pytest tests -q
.venv/bin/python evals/run.py
```

`AGENT_MODE=rules` is the deterministic test mode; it is not the cloud model. For real model evaluation use `AGENT_MODE=cloud`, configure both keys, and allow quota pacing with `evals/run.py --delay 10`. To measure reasoning quality rather than failover, inspect provider attempts and engine fields in the output. Cloud errors count as failures; unknown cost is not converted to zero. `RUN_BROWSER_TESTS=1` opts into Playwright tests; `RUN_VOICE_TESTS=1` opts into real speech round trips.

Validation: **65 tests passed, 2 optional live speech tests skipped**. Chromium desktop/mobile checkout and navigation passed against real MySQL and official HTTP MCP. The unchanged supplied intents passed **40/40 in rules mode**, with **0 constraint violations**, **4.025 average tool calls**, **324.75 ms average latency**, **642 ms p95** and **0 provider calls**. Rules-mode numbers do not measure live model accuracy or real cloud cost. Failover tests simulate quota exhaustion, concurrent requests, cooldown, recovery, timeout, malformed output and credential errors. No live TiDB instance or provider account was available, so TLS/adapter/failover checks use mocks and commerce/browser tests use real disposable MySQL. This distinction must remain in submissions and demonstrations.

## Optional container and deployment

`docker compose up --build -d` runs only the app, using the same private `.env` for TiDB and cloud AI. There is no Ollama or MySQL container. Requires Compose 2.23.1+ for the inline Dockerfile. Optional compose mode is not live-tested here. The default published port is localhost; public HTTPS hosting is a separate task. A remote evaluator cannot reach your localhost MCP endpoint. Keep one API worker: provider cooldowns and chat locks are process-local. Multiple users have isolated accounts/carts within that worker.

Official references: [TiDB PyMySQL](https://docs.pingcap.com/tidbcloud/dev-guide-sample-application-python-pymysql/), [Groq rate limits](https://console.groq.com/docs/rate-limits), [Groq models](https://console.groq.com/docs/models), [Workers AI REST setup](https://developers.cloudflare.com/workers-ai/get-started/rest-api/), [Workers AI model](https://developers.cloudflare.com/workers-ai/models/gemma-4-26b-a4b-it/), [Workers AI errors](https://developers.cloudflare.com/workers-ai/platform/errors/).
