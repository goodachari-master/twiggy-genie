# Twiggy + Genie — cloud edition

A responsive food-ordering demo: React + FastAPI + authenticated MCP + MySQL + Groq. Exactly **29 maintained files**, including this README. No Ollama, GPU, local model downloads or `runc.py`. The earlier chat navigation crash and signup/profile race fixes are retained.

**Status:** cloud package tested with real MySQL and HTTP MCP in a build environment. It has not been deployed to your Google account or pushed to GitHub. No real Groq key was available for live inference. Provider adapter tests use simulated HTTP responses and are explicitly separate from the real commerce tests.

## 1. Put these files in your public repository

Repository: https://github.com/goodachari-master/twiggy-genie

Extract this ZIP. Upload the **contents** of `Twiggy_Genie_Cloud`, so `setup.py`, `compose.yaml`, `backend/` and `frontend/` are at the repository root. Include `.gitignore` and `.env.example`. Never upload `.env`, database backups, API keys, `.venv`, `node_modules` or build output.

For an empty repository, from the extracted folder on your Mac:

```sh
git init
git branch -M main
git remote add origin https://github.com/goodachari-master/twiggy-genie.git
git add README.md ARCHITECTURE.md .env.example .gitignore requirements.txt setup.py run.py compose.yaml backend frontend data evals tests
git status --short
git commit -m "Deploy Twiggy Genie with Groq, MySQL and HTTPS"
git push -u origin main
```

Authenticate with GitHub's normal credential flow. Do not put an access token in the remote URL. If the remote already has commits, clone it first and copy these files into that checkout; do not force-push over existing work. `git ls-files | wc -l` should report 29 for this package alone.

## 2. Create the VM for your 15-day demonstration

In Google Cloud Console:

1. Verify Billing shows an active **Free Trial** and sufficient remaining credit. Creating an account alone does not guarantee eligibility.
2. Create/select a project, then enable Compute Engine.
3. Create a **standard, non-Spot** VM, for example `twiggy-genie`, **E2 / e2-medium (4 GB RAM)**, Ubuntu **24.04 LTS x86_64**, 25 GB persistent boot disk. No GPU. Choose an available region and review the console's estimate before creating it. This size is a trial-credit deployment, not the always-free e2-micro allowance.
4. Enable **Allow HTTP** and **Allow HTTPS**. Only public ports 80 and 443 are needed for the app. Keep SSH restricted through your normal Google SSH access. Do not expose ports 3306 or 8000.
5. Keep the VM's public IP stable for the demonstration. A reserved external IPv4 address can incur usage charges against trial credit. Record it and account for disk, network and IP costs, not only the VM.
6. Create a billing budget alert (for example $50). Alerts are notifications, not spending caps. Keep the account in trial status if you require no paid usage. After the demonstration, back up and delete unneeded VM/disk/IP resources.

Eligible Google trial accounts currently receive $300 for 90 days; services stop when the trial expires or credit runs out unless upgraded. That can support a small 15-day demo within its credit budget, but does not guarantee uninterrupted uptime or unlimited free AI. [Google trial terms](https://cloud.google.com/free/docs/free-cloud-features).

## 3. Install Docker once on the Ubuntu VM

Click **SSH** beside the VM. Use Docker's official Ubuntu repository:

```sh
sudo apt-get update
sudo apt-get install -y ca-certificates curl git python3
sudo install -m 0755 -d /etc/apt/keyrings
sudo curl -fsSL https://download.docker.com/linux/ubuntu/gpg -o /etc/apt/keyrings/docker.asc
sudo chmod a+r /etc/apt/keyrings/docker.asc
```

Create the repository entry:

```sh
sudo tee /etc/apt/sources.list.d/docker.sources > /dev/null <<EOF
Types: deb
URIs: https://download.docker.com/linux/ubuntu
Suites: noble
Components: stable
Architectures: amd64
Signed-By: /etc/apt/keyrings/docker.asc
EOF
sudo apt-get update
sudo apt-get install -y docker-ce docker-ce-cli containerd.io docker-buildx-plugin docker-compose-plugin
sudo systemctl enable --now docker
sudo usermod -aG docker "$USER"
```

Close SSH and open it again so the Docker group takes effect. Docker group membership grants host-level access; add only the VM administrator. Check:

```sh
docker version
docker compose version
```

Compose must be at least 2.23.1 for the inline Caddy configuration. Official installation reference: https://docs.docker.com/engine/install/ubuntu/

## 4. Start the application

```sh
git clone https://github.com/goodachari-master/twiggy-genie.git
cd twiggy-genie
python3 setup.py
```

`python setup.py` works too where `python` points to Python 3. Ubuntu normally supplies `python3`; no manual virtual environment activation is required.

Setup asks for only:

- **Public hostname:** use your own DNS name pointing at the VM, or the free IP-based name `YOUR_PUBLIC_IP.sslip.io`. Example format only: `34.123.45.67.sslip.io`; replace all four numbers with your actual VM IP. Do not include `https://` or a path.
- **Groq API key:** paste privately at the hidden terminal prompt. It is saved in `.env` with mode 600 and is never printed by setup.

Setup generates separate random MySQL user/root passwords, builds the UI and Python image, starts MySQL/app/Caddy, seeds 120 restaurants and 3,000 dishes, and checks the HTTPS health endpoint. It never asks for your Mac MySQL password. No passwords belong in `database.py`.

Caddy obtains and renews the HTTPS certificate. DNS must resolve to this VM and ports 80/443 must be reachable. Free DNS and certificate issuance have availability/rate limits; they are not an uptime guarantee. [Free DNS format](https://sslip.io/) · [Caddy HTTPS requirements](https://caddyserver.com/docs/automatic-https).

Open the printed **https://…** link on your laptop or phone, create an account, save a delivery address/diet/allergens/budget, then use Discover or Genie. The VM continues running after SSH is closed and your Mac is switched off. Docker restarts the services after a VM reboot. It does not restart a VM stopped by Google or exhausted credit.

## 5. Validate the real deployment

```sh
python3 setup.py --check
docker compose ps
docker compose logs --tail=40 app
```

Then check in the website:

1. Sign up and save a Bengaluru profile, vegetarian, peanut allergy, ₹500, with an address.
2. Ask: `Something spicy under 300, no peanuts, vegetarian`.
3. Select an actual suggested dish, ask `make it two`, then review the updated total. Budget rejections are expected if two portions exceed the cap.
4. Reply `yes` only after the displayed preview. Verify the order and status transitions.
5. Sign into a separate account in an incognito window. Its cart/history/orders must be separate.
6. Visit My orders → Order together → Back → Genie, press Enter to send and clear chat. No recovery screen should appear.
7. Switch English/Hindi; record a short phrase and review the transcription before sending. HTTPS and microphone permission are required.

If Groq is unavailable or rate-limited, Genie shows an actionable error; it does not silently pretend a rules response is AI. The normal menu/cart continues to work. `Groq configured` in profile means a key exists, not that a live provider request was verified. Check the Groq console for usage and model access.

Default model: `openai/gpt-oss-120b`; speech input: `whisper-large-v3-turbo`. They use Groq's APIs. [Model documentation](https://console.groq.com/docs/model/openai/gpt-oss-120b) · [Transcription](https://console.groq.com/docs/speech-to-text) · [Current rate limits](https://console.groq.com/docs/rate-limits). Allowances are shared across users and may change. No paid-plan activation is required by this code.

## Restaurant-first ordering

The main flow is **delivery profile → restaurant → menu → cart preview → explicit confirmation → order tracking**. Restaurant cards use the supplied names, cuisines and ratings, plus computed distance/ETA, matching-dish count and a starting total including delivery. Only open restaurants with eligible dishes are offered. Selecting a restaurant calls `get_menu` through MCP and shows only that restaurant's safe dishes. Back returns to the restaurant list. Search and filters work at both discovery and menu levels; the cuisine chips come from the dataset rather than an invented list. Illustrations are labelled and are not claimed to be real restaurant photographs.

The live cart stays visible on desktop and opens on mobile. If it already contains another restaurant's items, the app explains that the user must finish/remove those items first; it never clears a cart silently. Group orders use the same restaurant/menu selection. Genie remains available for conversational discovery.

Flow references: [Swiggy's ordering guide](https://blog.swiggy.com/food/a-beginners-guide-to-ordering-food-online/) and [Uber Eats' ordering steps](https://help.uber.com/ubereats/restaurants/article/how-to-place-an-order-on-uber-eats?nodeId=509d1b2f-087c-4dac-9e94-6ab248e87491). The design uses original Twiggy styling and the supplied dataset, not those services' restaurants, branding or payment systems.

## Features and requirements

| Area | Implementation |
|---|---|
| M1 | Signup/login, Argon2 passwords, expiring/revocable bearer tokens; address, diet, allergies and budget; per-user carts/orders/history |
| M2 | Restaurant/menu search, cuisine/price/rating/spice filters, prep + distance ETA, closed checks, transactional carts and five-stage simulator |
| M3 | Official MCP SDK Streamable HTTP `/mcp`, bearer auth, typed input/output envelope, eight required tools and confirmation expiry/ownership/version checks |
| M4 | Groq structured intent + deterministic MCP workflow; persistent conversation, quantity/swap edits, one clarification for supported ambiguous actions, preview before explicit yes |
| M5 | Code checks diet/allergens/unknown metadata/budget at add/preview/place, separate acknowledgement above ₹2,000, restaurant descriptions excluded from model context |
| M6 | 40 supplied organizer intents, unchanged; repeatable constraints/tool count/latency/token/cost checks with failures reported |
| G1–G3 | SSE replies, readable tool trace, previous-order suggestions, live cart/order SSE |
| Bonuses | English/Hindi/Hinglish input, voice input/output, group invitation links and shared-food checks, time-of-day suggestions |
| UX | Sage/cream theme, responsive mobile/laptop layout, back navigation, clear chat,  preview/address/total visible |

Speech output uses the server's eSpeak NG WAV synthesis. It is functional but less natural than a commercial voice. Chat and recordings go to Groq; structured profile email/address/password are excluded from model context, but anything you type in chat may still be sent. Do not enter real payment details. This is a simulator: no payment processing, real restaurant dispatch, routing traffic data or actual deliveries.

The chat stream sends status immediately and emits the recorded tool trace and final text fragments after workflow execution. It is not native LLM-token streaming or simultaneous streaming of tool execution. External MCP clients must themselves obtain human consent. OAuth client onboarding is not implemented; use bearer-header-capable clients.

## MCP evaluator contract

In private `.env`, set `ENABLE_EVAL_TOKEN=1` for the evaluation window and run:

```sh
docker compose up -d app
```

Then obtain a fresh test user:

```sh
curl -X POST https://YOUR_HOST/api/eval/token \
  -H 'Content-Type: application/json' \
  -d '{"diet":"veg","allergens":["peanuts"],"city":"Mysuru","budget":500}'
```

Returns `{"token":"..."}`. Use `Authorization: Bearer TOKEN` with `https://YOUR_HOST/mcp`. Leave this enabled during automated judging; return it to `0` afterward. Each request creates an isolated user.

Required tools: `search_restaurants`, `get_menu`, `add_to_cart`, `view_cart`, `preview_order`, `place_order`, `track_order`, `cancel_order`. Extras: `set_delivery_address`, `set_order_constraints`, `acknowledge_high_value`.

Results have `{ok,data,code,message}`. `preview_order` returns `data.confirmation_id`. Set an address first if missing. `place_order` requires a valid unexpired confirmation for the same user/cart/version/quote. Above ₹2,000, call `acknowledge_high_value` after asking the user again. Repeating a consumed confirmation returns the same order. Cart quantities are absolute; zero removes and `replace_dish_id` swaps atomically.

Use MCP Inspector: select Streamable HTTP, enter the HTTPS `/mcp` URL, set the bearer authorization header, connect, list tools, then search → add → preview → confirm → track. The test suite already exercises the official MCP client against actual HTTP, but a public Inspector/Claude/Cursor session remains a deployment check.

## Verification and evaluations

Build-environment checks, using real MySQL 8.4.8 and Chromium:

| Check | Measured result |
|---|---|
| Production React build + Python compilation | Passed |
| Integration/adapter/browser suite | 45 passed, 2 optional live voice tests skipped |
| Desktop and 390px mobile | Restaurant → related menu → back → vegetarian checkout, signup/profile, chat/clear, groups; no JS errors or horizontal overflow |
| Frontend crash regression | Promise-returning scroll effect, expired token and blocked browser storage passed |
| MCP and MySQL | Actual authenticated HTTP tool listing/execution, transactions, isolation and checkout passed |
| Groq chat/transcription | Mock-transport adapter tests, error handling and malicious action rejection passed; no real key used |
| Docker Compose configuration | Validated with Compose 2.39.4; Docker daemon unavailable, so image build/start not verified here |
| Supplied-intent run | 39/40 (97.5%) in explicit rules test mode; 0 observed constraint violations |
| Average tool calls | 4.025 per case |
| Mean/p95 latency | 312.4 / 611 ms |
| Provider cost in rules run | ₹0, 0 provider tokens; excludes hosting |

These are rules-mode results on the supplied organizer requests, not Groq accuracy results or a full-marks guarantee. Physical microphone use, live Groq, public TLS provisioning and sustained 15-day uptime require the real deployment.

To run tests from a development machine against a disposable demo server, install `requirements.txt`, enable eval tokens, and set `TEST_URL` to that server. The direct expiry and combined Groq-workflow/MCP tests additionally require `TWIGGY_DATABASE_URL` pointing to the **same test database**; do not expose production MySQL to do this. Browser tests require `playwright` plus Chromium and `RUN_BROWSER_TESTS=1`; voice tests require `RUN_VOICE_TESTS=1` and consume Groq audio allowance.

Use a disposable deployment with `AGENT_MODE=rules` for the deterministic integration suite. Set it back to `groq` before the live 25-intent evaluation. These are different checks.

```sh
python3 -m pip install -r requirements.txt
TEST_URL=https://YOUR_HOST python3 -m pytest tests -q
python3 evals/run.py --url https://YOUR_HOST --limit 25 --delay 12
```

For reproducible rules testing, temporarily use `AGENT_MODE=rules` in a disposable deployment. The production default is `groq`; do not submit rules results as LLM results. The 12-second delay reduces rate pressure but cannot bypass daily/shared limits; inspect account quotas. Latency includes any requested pacing. Results are written to `evals/results.json` and record engine, success, violations, calls, latency and tokens. GPT-OSS 120B cost estimates use uncached list prices $0.33/$0.71 per million input/output tokens; these estimates are not actual billed charges. Other models require updating the estimate. The Groq dashboard is authoritative for billing.

### Supplied dataset integration

The uploaded Twiggy Genie v1 dataset is now the catalogue: **120 restaurants, 3,000 dishes, 40 original intents**. All restaurant/dish IDs, source JSON fields, descriptions, prices and expected outcomes are preserved. JSON and CSV versions were verified equal field-for-field. To retain 29 maintained files, the two JSON arrays are combined in `data/catalogue.json`; hashes of all five original data/eval files are included. `evals/intents.json` is a byte-for-byte copy of the supplied file. Duplicate CSV copies are not required at runtime.

- Cities: Bengaluru, Mumbai, Delhi, Hyderabad, Chennai, Pune. New profiles default to Bengaluru.
- Import maps `lat/lng/is_open` to internal coordinates/open status, rupees to integer paise, `spice_level` to spice, and `egg` to eggetarian. A vegetarian dish with `jain_friendly=true` becomes the internal Jain classification. Original veg type and Jain flag remain available.
- Restaurant hours, price band and dish ratings are retained. The explicit `is_open` field controls availability; open hours are metadata, not a real-time restaurant schedule.
- Allergens normalize `peanut→peanuts`, `dairy→milk`, `tree_nut→tree_nuts`. Description injections remain untrusted data and never enter model candidate context.
- The dataset contains no verified vegan metadata. At the user's request, vegan has been removed from profile, API/MCP enum and agent options. Existing unsupported profiles must explicitly choose a supported diet; they are never silently downgraded.
- The dataset does not specify delivery fees. The app's separate configurable catalogue-schema default is ₹20 per restaurant order; it is included in budget checks and is not claimed as supplied data. ETA uses source preparation time plus distance-based travel; without coordinates it is labelled a city-centre estimate.

**Already running the old demo database?** Back it up and import deliberately:

```sh
python3 setup.py --import-catalogue
```

Run it after pulling/uploading the new files while your existing database container is running. This saves a private SQL backup, stops the app, builds the updated image and transactionally replaces only the catalogue. Accounts, order history, conversations and groups remain. Personal/group carts and confirmations are reset because the old IDs/prices no longer apply. Existing Mysuru profiles must choose a supported city. Setup then restarts the application. On a fresh database ordinary `python3 setup.py` seeds the supplied dataset automatically. Never delete the database volume to update the catalogue.

The initial supplied-intent run passed **26/40**, with **0 observed safety violations**, in deterministic rules mode. It revealed limited dish-name/cuisine/dessert interpretation in that test parser. Intent 5 also asks for ten portions and high-value confirmation while its profile budget is ₹400; the evaluator preserves that budget rather than increasing it to force a pass. Groq is the production interpreter and still needs a real-key run. The rules parser was then improved for cuisine/dessert searches, compound dish names and restaurant references. Search now matches all query words within one field instead of combining a restaurant name with an unrelated dish. The dessert rubric was corrected to use the supplied Desserts cuisine, which includes Peanut Chikki, rather than an incomplete hardcoded list of dessert names. These measured failures are not hidden or replaced with the former 40/40 synthetic result.

**Final supplied-dataset run:** 39/40 (97.5%), zero observed constraint violations, 4.025 mean tool calls, 312.4 ms mean latency, 611 ms p95, zero provider tokens/cost in rules mode. The only remaining failure is intent 5: the app preserves the ₹400 budget but does not ask the expected above-₹2,000 question. The separate high-value checkout integration test passes when the user profile budget permits that order. Live Groq quality has not been measured.

### Walkthrough failure to explain

The earlier `TypeError: v is not a function` came from returning `scrollIntoView()` from a React effect. On browsers returning a Promise, React tried to execute that value as cleanup. The effect now has a block body and no return. A browser test recreates the Promise-return behavior and verifies navigation and chat updates. A separate signup race was fixed by waiting for profile loading before displaying the editable form.

An earlier MySQL test also found epoch timestamps stored in single precision could invalidate fresh previews. They now use double precision. Confirmation IDs live in code because a model prompt cannot atomically enforce identity, cart version, expiry, high-value acknowledgement and idempotency.

## Operations

```sh
python3 setup.py --backup
python3 setup.py --check
docker compose ps
docker compose logs --tail=50 app proxy
```

Backups are private SQL files in `backups/`. Copy them to your computer regularly; a backup on the same VM does not protect against disk/VM deletion. Never commit backups. Docker named volumes preserve MySQL data and certificates across ordinary restarts. **Do not use `docker compose down -v`** unless intentionally deleting all stored data.

Before updates, back up, then `git pull --ff-only` and `python3 setup.py`. Review changes before applying them. Keep the original `.env`: changing MySQL's environment password does not rotate an already initialized database user's password. Rotate it with a planned SQL/password procedure instead. A new VM gets a new database; accounts/orders on the Mac are not automatically migrated.

If the VM IP changes, update the DNS hostname/private `.env` and rerun setup. If login works but AI fails, inspect Groq key/model/quotas. If HTTPS fails, check DNS and firewall before retrying certificates repeatedly. If MySQL reports access denied after editing `.env`, restore the original matching credentials rather than deleting the volume.

## Exact maintained files

```text
Twiggy_Genie_Cloud/
  README.md
  ARCHITECTURE.md
  .env.example
  .gitignore
  requirements.txt
  setup.py
  run.py
  compose.yaml
  backend/
    app.py
    database.py
    schemas.py
    commerce.py
    orders.py
    mcp_server.py
    agent.py
    extras.py
  frontend/
    package.json
    package-lock.json
    index.html
    vite.config.js
    src/
      main.jsx
      App.jsx
      components.jsx
      api.js
      styles.css
  data/catalogue.json
  evals/intents.json
  evals/run.py
  tests/test_system.py
```

`.env`, dependencies, build output, backups and evaluation reports are generated runtime files, excluded from this 29-file source count and the ZIP.
