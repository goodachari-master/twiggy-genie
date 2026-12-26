# Twiggy + Genie — local edition

React + FastAPI + authenticated Streamable HTTP MCP + MySQL + Ollama. Native startup uses the MySQL and Ollama installed on your machine. The project has 29 maintained files; dependencies, builds, runtime backups and local secrets are not source files. No `runc.py` or required cloud API.

## Start on your Mac

Stop the old server with Ctrl+C. Keep your existing private `.env` and MySQL credentials. Set these AI entries in `.env` (the focused updater does this automatically, preserving an existing Ollama URL/model):

```dotenv
AGENT_MODE=ollama
OLLAMA_URL=http://127.0.0.1:11434
OLLAMA_MODEL=qwen3.5:4b
WHISPER_MODEL=small
```

Database settings are `MYSQL_HOST=127.0.0.1`, `MYSQL_PORT=3306`, `MYSQL_USER`, `MYSQL_PASSWORD`, and `MYSQL_DATABASE`. The host is not the username. Keep your actual database name; changing it creates a separate empty database. A pre-existing `TWIGGY_DATABASE_URL` takes precedence. Never commit `.env` or put passwords in chat.

From the project folder:

```sh
python3 setup.py
```

Setup creates/reuses a Python 3.11–3.13 virtual environment, installs dependencies when requirements change, checks the existing MySQL account, creates a missing database if that account has permission, builds the frontend, starts installed Ollama, downloads the selected model if missing, and prepares local Whisper speech recognition. It does not reset MySQL passwords or delete data. First-time dependency/model downloads need internet; inference and transcription run locally afterwards. Node.js 22+ is needed to build the UI.

Open **http://127.0.0.1:8000**. Sign up or log in; set your address, diet, allergies and budget. The app is a delivery simulation; no money is collected. `python3 setup.py --check --no-models` checks database/build without downloading models or starting the server. Do not launch multiple app workers: chat locks and the simulator use one process.

MySQL error 1045 means wrong account/password or permissions. Error 1049 means the configured database does not exist; setup can create it only if your account has permission. No automatic reinstall is attempted. On macOS setup can start an already-installed Homebrew/native MySQL service. Ollama errors distinguish unreachable service, missing model, request failure, timeout and unreadable output. The model request deliberately omits `format`/`response_format`, because some installed models reject structured output.

## What changed in the focused update

- One speech controller for all chat messages: same-message click stops, another message replaces playback, late responses cannot restart old speech, and recording takes priority. Microphone streams, timers and object URLs are released on navigation/unmount. Permission, recording and transcription states are visible. Transcript stays editable before sending.
- Browsers can stop Twiggy's audio but cannot mute unrelated applications or take system-wide audio control. Microphone/location permission remains a browser choice. Mobile recording needs HTTPS or a locally trusted secure context; a plain HTTP LAN IP generally cannot record.
- Diet/allergen restrictions persist across conversation turns. Budget/ETA caps cannot silently increase. Reset order preferences requires an explicit UI confirmation and never changes profile restrictions. Unclear selections ask a question rather than choosing the first item; selected names/option numbers are checked in code.
- Read-only chat questions keep an existing preview. Cart mutations invalidate it. `place_order` revalidates version, expiry, address, fees and constraints. Above ₹2,000 requires a separate acknowledgement. Both placement and acknowledgement retries use the same confirmation safely.
- Profile changes retain cart items. Material changes invalidate checkout and show any validation problem. Unsafe items remain removable; checkout refuses them. Name-only edits do not change the cart version. Full historical orders remain unchanged.
- Guest restaurant/menu browsing, restaurant-first discovery, explicit keep-cart/start-new-cart choice, atomic milder replacement, back navigation, persistent diet/allergy/budget badges, fee breakdown and remaining budget, group member subtotals and ownership, visible local service status, optional location button, larger touch targets and reduced-motion support. Checkout also offers Edit cart, Change address and a refresh action when its preview expires.
- English/Hindi interface and common workflow replies; local TTS uses installed system voices. Technical/validation errors can still be English. Long free-form model answers depend on the installed model. No guarantee of perfect translation or intent recognition is claimed.

## Dataset

Uses the supplied 120 restaurants / 3,000 dishes in Bengaluru, Chennai, Delhi, Hyderabad, Mumbai and Pune, preserving original Rxxx/Dxxxx IDs. JSON/CSV inputs were checked field-for-field in the prior integration. Source dishes provide veg, egg, nonveg and Jain-friendly flags, not a reliable vegan label; vegan is not offered. Unknown allergen information is not treated as safe. Kitchen cross-contact is not independently verified.

Source prices are rupees; API output amounts are integer paise. A separately disclosed demo delivery fee of ₹20 is added per restaurant order; there are no invented taxes. ETA is prep time plus three minutes per distance kilometre, rounded up. Without coordinates, the city centre is used and labelled. All ETAs are estimates. Supplied `is_open` controls availability; `open_hours` is displayed metadata, not a live clock-based service.

Descriptions are untrusted display data and are excluded from model suggestions/context. Server-side commerce checks are authoritative. Existing original IDs are required for this update: the updater checks the catalogue before changing files and does not overwrite it. Do not replace the supplied dataset with generated fixtures. Database seeding never silently replaces a different catalogue.

## MCP and test token

Endpoint: `http://127.0.0.1:8000/mcp`, Streamable HTTP, bearer token per user. Enable local automated evaluation with `ENABLE_EVAL_TOKEN=1` in private `.env`, restart, then:

```sh
curl -X POST http://127.0.0.1:8000/api/eval/token \
  -H 'Content-Type: application/json' \
  -d '{"diet":"veg","allergens":["peanuts"],"city":"Bengaluru","budget":500}'
```

Returns `{"token":"..."}` for a fresh account. Use it as `Authorization: Bearer TOKEN` in MCP Inspector's Streamable HTTP transport. Use `set_delivery_address` before checkout, or edit Profile in the UI. Disable the eval endpoint before exposing the application beyond trusted local testing. Regular signup/login also returns a bearer token. Each cart/order is scoped to its authenticated user; a group is an explicit invite-based exception with item ownership and host-only checkout.

Required tools: `search_restaurants`, `get_menu`, `add_to_cart`, `view_cart`, `preview_order`, `place_order`, `track_order`, `cancel_order`. Additional tools handle address, constraints, high-value acknowledgement, atomic restaurant replacement and milder swaps. The browser's commerce API and Genie both invoke the same real MCP client; they do not use a second ordering implementation. The official SDK exposes typed input schemas and a common typed result envelope.

## Verification

Use a disposable database; tests create accounts and orders. Enable the eval endpoint and run the app first:

```sh
.venv/bin/python -m pytest tests -q
.venv/bin/python evals/run.py
```

Set `AGENT_MODE=rules` for repeatable deterministic workflow tests, or `AGENT_MODE=ollama` for actual local model quality measurement. Set `RUN_BROWSER_TESTS=1` after installing Playwright/Chromium to include browser integration. `RUN_VOICE_TESTS=1` opts into real local TTS→Whisper tests; it requires installed voices/model. Audio exclusivity is additionally tested with simulated media/fetch races using Node.

Build-environment verification: **53 tests passed, 2 optional live voice tests skipped**. Real MySQL 8.4 and real HTTP MCP were used. Chromium desktop/mobile checks passed, including signup, restaurant/menu selection, checkout, chat navigation/clear, group navigation, session recovery and no horizontal overflow. Audio ownership/race tests use mocked media, and Ollama adapter tests use mocked responses; these are not claims of a live Mac microphone/model test.

The unchanged 40 supplied intents in **rules mode**: **40/40 passed**, **0 constraint violations**, **4.025 average tool calls**, **298.5 ms average latency**, **494 ms p95**, **$0 provider API cost**. Initially intent 5 failed: ten office portions with a ₹400 profile budget received a vague no-match reply. The bulk-order reply now explains the total budget, asks whether to reduce quantity or explicitly revise preferences, and states that any eventual order above ₹2,000 needs separate confirmation. The budget is never silently raised, and no unavailable item is substituted automatically. The fixture was not altered. This passes the supplied pattern-based rubric; it is not evidence of live Ollama understanding or a guarantee of hidden-test scores. Hardware/electricity are excluded from cost.

## Optional local Docker

Native startup is recommended on Apple Silicon so Ollama uses the host GPU. The optional `compose.yaml` runs app + a separate MySQL volume and calls host Ollama through `host.docker.internal`. Add `DOCKER_MYSQL_PASSWORD` and `DOCKER_MYSQL_ROOT_PASSWORD` (separate strong values) to `.env`, start Ollama, then `docker compose up --build -d`. Compose 2.23.1+ is needed for inline Dockerfile support. Your host Ollama must be reachable from containers; do not expose it to an untrusted network. The compose stack publishes the web app only on localhost. Its database is separate from native MySQL. Container speech downloads/cache are also separate. Multiple accounts share the service with per-user isolation; Docker does not create a separate server per user.

This optional Docker configuration has not been executed in the build environment. Live physical microphones, your Mac's system voices and your installed Ollama model still require a local smoke test. A public GitHub repository and publicly reachable HTTPS MCP deployment remain separate submission requirements; a localhost endpoint cannot be reached by remote evaluators.
