# Deploy the complete Twiggy app to the existing Vercel project

This update changes the existing frontend-only deployment into one FastAPI project serving the React build, /api and /mcp at the same origin. Keep your existing public domain. Do not create another frontend-only project. This is a prepared update, not a live deployment or a guarantee of free unlimited usage.

## 1. Apply the update

Put Twiggy_Vercel_Fixes.py in the project folder beside setup.py, then run:

```bash
python3 Twiggy_Vercel_Fixes.py
```

It verifies the source files match the uploaded version before writing, backs up changed files under ignored runtime/, and leaves your private .env and dataset untouched. If a source file changed since the upload, it stops instead of overwriting it. Do not run an older Cloud/Local updater afterward: that would undo this patch.

## 2. Prepare TiDB once, before production startup

Create/select a database in your TiDB Cloud Starter cluster. In your LOCAL .env set DATABASE_PROVIDER=tidb and the TIDB_HOST, TIDB_PORT, TIDB_USER, TIDB_PASSWORD and TIDB_DATABASE values from TiDB's connection dialog. The code uses verified TLS. Do not use localhost, a Mac-specific CA path or local MySQL credentials for TiDB.

From your project folder, using your existing virtual environment:

```bash
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -c 'from backend.database import initialize; print(initialize())'
```

Expected catalogue: 120 restaurants and 3,000 dishes. Existing compatible accounts/orders remain. A different catalogue is rejected; do not reset it blindly. This does NOT migrate users/orders from your old local MySQL server to TiDB. Production startup checks the existing catalogue without creating tables or replacing data. Do not set VERCEL=1 in your local .env for this seed command.

## 3. Set Vercel production environment variables

Project -> Settings -> Environment Variables. Add these for Production:

| Name | Value |
|---|---|
| DATABASE_PROVIDER | tidb |
| TIDB_HOST | Your TiDB hostname |
| TIDB_PORT | Port shown by TiDB (usually 4000) |
| TIDB_USER | Your TiDB username |
| TIDB_PASSWORD | Your TiDB password |
| TIDB_DATABASE | Database prepared above |
| AGENT_MODE | cloud |
| GROQ_API_KEY | Your NEW Groq key |
| GROQ_MODEL | openai/gpt-oss-20b, or an available compatible model |
| CLOUDFLARE_ACCOUNT_ID | Your 32-character account ID |
| CLOUDFLARE_API_TOKEN | Your NEW token authorized for Workers AI |
| CLOUDFLARE_MODEL | @cf/google/gemma-4-26b-a4b-it, or an available compatible model |
| PUBLIC_HOSTS | twiggy-genie-rho-pink.vercel.app |
| ENABLE_EVAL_TOKEN | 0 (set 1 temporarily only for evaluator access) |
| AI_REQUESTS_PER_MINUTE | 6 |
| AI_MAX_OUTPUT_TOKENS | 512 |

Use a separate database and provider keys for preview deployments if enabling them. Vercel supplies VERCEL and its deployment hostname automatically. No VITE_ secrets, DATABASE_URL concatenation, Ollama or tunnel are required. Do not add MCP_INTERNAL_URL on Vercel: internal authenticated MCP traffic stays inside the ASGI app. Keep Groq/Cloudflare credentials server-side. Revoke the keys previously detected by GitHub.

## 4. Change existing Vercel project settings BEFORE pushing

Project -> Settings -> Build and Deployment (the label may vary):

| Setting | New value |
|---|---|
| Root Directory | Repository root: clear `frontend` (UI may show `./`) |
| Framework Preset | FastAPI |
| Build Command override | OFF; use the checked-in vercel.json |
| Output Directory override | OFF; do NOT leave `dist` |
| Install Command override | OFF; automatic Python dependency install |

The checked-in build command runs `npm --prefix frontend ci && npm --prefix frontend run build`. The root app.py exports the backend ASGI app; do not use python setup.py as the Vercel build command. Python is pinned to 3.12. The function duration is 120 seconds; enable Fluid compute if your project is still on a legacy configuration and ensure your plan accepts that duration. No permanent background process is required.

## 5. Commit only the update files and push

The updater prints a narrow `git add` command. Use it, then:

```bash
git diff --cached --stat
git commit -m "Deploy full Twiggy API and frontend on Vercel"
git push origin main
```

Do not use `git add .` while .env files or backup folders might be tracked. `.gitignore` does not untrack files already committed. If necessary run `git rm --cached --ignore-unmatch .env` (keeps the local file). Do not bypass GitHub secret protection.

The push triggers a new deployment. If it does not, use Deployments -> Redeploy after saving settings. No force push is needed for these new changes.

## 6. Verify the deployment

Open https://twiggy-genie-rho-pink.vercel.app/api/health. Expect JSON with status `ok`, database `tidb`, restaurants 120 and dishes 3000. Then test:

1. Guest restaurant browsing and opening a restaurant's menu.
2. Signup/login, profile and allergy restrictions.
3. Add a dish, edit quantity and view the cart.
4. Preview an order: no order should exist until explicit confirmation.
5. Confirm once, retry the same confirmation: only one order should exist.
6. Track the order; elapsed-time status advances on reads without a daemon.
7. Genie chat and readable tool traces. Check provider status and a real model reply.
8. Sign out: profile, preview and pending chat results must clear.
9. Browser speech in English/Hindi, microphone permission and mobile layout.

GET /mcp without a bearer token should return 401, not a public tool listing. For an evaluator, temporarily enable ENABLE_EVAL_TOKEN=1 and redeploy; POST /api/eval/token with a profile returns the MCP bearer token. Point an MCP client at https://twiggy-genie-rho-pink.vercel.app/mcp with that Authorization bearer token. Disable evaluator token creation after the evaluation.

If health returns 404: confirm root/framework settings and deployed commit. If it returns 500: open Vercel Runtime Logs; check TiDB variables, network access, seeded tables and TLS. Do not paste credentials or full database URLs into chat.

## Changes and limits

- Internal browser/Genie actions still use the official MCP client and Streamable HTTP protocol, now through an ASGI transport. External MCP remains authenticated at /mcp.
- Order lists advance stages transactionally from timestamps; short SSE connections reconnect in the browser. The cloud app does not rely on an endless simulator task.
- TiDB connections use a small bounded pool per instance, verified TLS and pessimistic transactions.
- Heavy Whisper/AV packages are excluded from standard requirements. Voice uses browser speech APIs, not a local model or macOS `say`. Browser speech recognition may send audio to the browser provider. Supported languages/voices depend on the browser/device; typing always works. This does not control sound in other apps or tabs.
- New allergy/budget filters are bound before cart mutations; malformed provider envelopes fall back; logout clears more account state and discards stale stream callbacks.
- Provider cooldowns, per-user chat locks and app rate limits remain per-process, not shared across serverless instances. This can cause redundant fallback probes or concurrent conversation races under scale. Database checkout confirmation/idempotence remains transactional. A shared limiter/lease store is a separate hardening task; do not claim globally enforced quotas.
- Free provider/Vercel/TiDB allowances are finite and may change. This is not a promise of unlimited 24/7 usage.

## Validation

Validation completed on this update:

- React production build: passed.
- Python compilation: passed.
- Selected API/MCP/guardrail/provider-mock/audio-controller regressions: **62 passed, 1 skipped, 8 deselected**. The selection excludes MySQL concurrency, real local speech and unrelated setup checks; it is not the entire suite.
- Supplied intent evaluation: **40/40 passed**, **0 reported constraint violations**, average **4.025 tool calls**, average **273.95 ms** locally, in **rules/workflow mode** with no provider requests. This does not measure LLM accuracy or hosted latency.
- Update script: preflight, application and repeat-run idempotence passed on a copy of the uploaded source.
- A separate browser regression attempt could not start: this environment's Chromium launcher points to a missing browser binary. No successful browser UI test is claimed.

Local checks use a disposable SQLite database and a deterministic intent parser, not your private TiDB database or paid/provider APIs. SQLite checks do not validate TiDB row locking or concurrent checkout. Real Vercel routing, TiDB connectivity, provider access and physical microphone/speaker behavior must be checked after deployment.

Official deployment reference: https://vercel.com/docs/frameworks/backend/fastapi
