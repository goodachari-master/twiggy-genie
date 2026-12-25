# Architecture and review notes

```mermaid
flowchart TD
  Web[Browser] --> TLS[Caddy HTTPS]
  Client[External MCP client] --> TLS
  TLS --> API[FastAPI and React assets]
  API --> Genie[Genie workflow]
  Genie --> Groq[Groq intent API]
  Genie --> MCP[Authenticated MCP tools]
  API --> MCP
  MCP --> Rules[Commerce and confirmation rules]
  Rules --> DB[MySQL volume]
  API --> DB
```

## One VM, three containers

Caddy exposes ports 80/443 and forwards to the internal app on 8000. FastAPI serves the compiled React UI, authentication/profile/group endpoints, chat/order SSE and the official SDK's Streamable HTTP `/mcp` server. Browser commerce requests go through the official authenticated MCP HTTP client, as do Genie actions. MySQL's port is not published. The non-root app container has no Ollama process or model weights. DNS/certificates, Groq and the VM provider remain external availability dependencies.

Only one Uvicorn worker runs: chat locks and simulator scheduling are process-local. This supports concurrent demo users with per-user database ownership, not one container per person. It is not a horizontally scaled production cluster. Before multiple replicas, move locks/rate limits/event distribution to shared infrastructure and add schema migrations and load tests. MySQL transactions and row locks already protect cart/confirmation/order mutations.

`setup.py` uses standard-library Python to create private configuration, generate separate database secrets, invoke Docker Compose, check public health and export backups. Secrets are excluded from source and copied image files. VM administrators/Docker administrators can access container configuration; they must be trusted. `restart: unless-stopped` survives process failure and VM reboot, but cannot restart a stopped cloud VM or recover deleted storage. A named volume is persistence, not an off-VM backup.

## Data and modules

| File | Responsibility |
|---|---|
| database.py | SQLAlchemy tables, MySQL configuration, transactions and seed validation |
| schemas.py | Strict input models, diet/allergen normalization, catalogue contracts |
| commerce.py | Search, travel/prep ETA, closed checks, budgets, ownership, versioned cart edits |
| orders.py | Preview/confirmation, high-value acknowledgement, idempotent placement, cancellation and simulator |
| mcp_server.py | Official SDK transport, tool schemas and authenticated identity context |
| agent.py | Groq interpretation, persistent conversation, MCP adapter and consent workflow |
| extras.py | Group membership/shared-food checks, time-of-day suggestions, transcription and WAV speech |
| app.py | Auth, HTTP routes, rate limits, SSE and React serving |

Tables separate users, hashed tokens, restaurants, dishes, carts, confirmations, orders and groups. JSON text aggregates hold cart lines, immutable order snapshots and chat state. This compact demo schema is not intended as an enterprise analytics design. Seeding validates 120/3000 supplied records and never silently wipes an existing database. Mac-local users/orders are not migrated automatically.

## Confirmation is code, not a prompt

Preview validates the full quote and stores user/cart/version, address, five-minute expiry and totals. Place locks confirmation and cart, rechecks restrictions and current quote, creates one order, marks the confirmation consumed and clears the cart atomically. Invalid, foreign, expired or stale confirmations fail. Repeated use of a successful confirmation returns the existing order. Timestamps use double precision to avoid epoch rounding.

For orders above ₹2,000 the server additionally requires a separate acknowledgement. Genie first shows the preview, then asks about the high amount, then accepts the distinct confirmation phrase. No model output is allowed to trigger the yes branch. External MCP clients must ask their human; the server enforces the protocol but cannot prove an external client's UI obtained human consent.

## Ask versus act

Groq returns JSON intent limited to search/add/quantity/swap/cart/preview/reorder/clarify/conversation. It cannot return executable code, SQL or an unrestricted tool call. Conversation covers greetings and help, ambiguity prompts one question, and saved suggestions resolve references. Deterministic code executes supported actions through MCP and builds meal replies from actual tool results. Natural-language tracking/cancellation are not part of this parser's action set; users use the order screen, and external agents can call the corresponding MCP tools.

Profile diet/allergens/default budget are not relaxed by a model. Current order restrictions bind to the cart. Cart modifications invalidate confirmations. Exact explicit affirmative user messages act only on a saved current preview. Group shopping uses the group UI; Genie operates on the personal cart and visibly switches back to it. Past-order suggestions are revalidated for current price, availability and restrictions.

Production uses Groq. Missing keys, HTTP 429, bad credentials and provider failures produce helpful errors without exposing provider response bodies or keys. There is no silent rules fallback. `AGENT_MODE=rules` is an explicit deterministic testing mode with its engine labelled in evaluation results. Inference has a bounded response size and timeout; chat/transcription share a per-user request limit, while Groq's organization-wide quotas still apply. The provider request receives dietary preferences and conversation; account email/password/address fields are omitted, but user-typed private information in chat can still be sent.

## Guardrails and trust

- Random bearer tokens are stored as SHA-256 digests, expire after 24 hours and revoke on logout. Passwords use Argon2.
- Identity derives from authentication; tools cannot select an arbitrary user.
- Allergen aliases normalize, unknown metadata fails closed, and final checks repeat at cart edit, preview and placement.
- Supported diets are vegetarian, Jain, eggetarian and non-vegetarian. Vegan was removed because the supplied dataset does not certify it.
- Budgets include delivery. ETA uses prep plus straight-line distance at a defined travel speed, not live road routing.
- Descriptions with injection strings are omitted from model context. React escapes displayed text. Model prose never runs as code.
- Group members can edit only their own lines. Shared food must satisfy every member; only the owner checks out. Joining or changing relevant profiles invalidates group previews.
- Only Caddy is public. The application trusts proxy headers inside the private Docker network; do not publish its internal port directly with that configuration.
- Public evaluation-token creation is disabled by default. Enable it during judging and disable it afterward.

## Streaming, voice and language

SSE sends status, the recorded tool trace and final reply fragments; this is not native provider token streaming. A separate event stream sends changed cart/orders and heartbeats, with frontend reconnect. The simulator transitions PLACED → ACCEPTED → PREPARING → OUT_FOR_DELIVERY → DELIVERED and catches up from timestamps on restart/read. Cancellation is allowed only before preparation.

Microphone recording negotiates browser formats and uploads through the authenticated backend to Groq Whisper. The interface discloses cloud transmission and leaves the transcript editable before sending. eSpeak NG on the server returns English/Hindi WAV. The retained Mac speech helper converts AIFF to WAV if used outside Docker. No protected music is included. English/Hindi interface strings and intent language are supported; some detailed validation diagnostics remain English. Full acoustic/device and live-provider testing must happen on the deployment.

## Verification boundaries

The suite uses real MySQL and actual MCP HTTP for commerce, plus Chromium for desktop/mobile UI. Provider adapter cases mock only Groq HTTP responses; they do not measure language-model quality. Rules-mode end-to-end conversations cover all 40 supplied intents and report both successes and failures. README records measured numbers and remaining live checks. Docker Compose configuration is validated separately; a Docker daemon was not available for container execution here.

The original chat crash was reproduced by making `scrollIntoView` return a Promise. React effects must return a cleanup function or nothing; the fixed effect returns nothing. Navigation, chat updates, expiry recovery and blocked storage are browser-tested. Signup now awaits profile loading so a late response cannot erase form edits. These checks validate concrete failures instead of assuming a successful build proves the UI works.

## 15-day trial operation

Use a standard VM rather than Spot, persistent disk, stable public hostname, automatic Docker restart and off-VM backups. Stay within the eligible account's remaining trial credit and monitor billing. Budget alerts do not cap spending. There is no guarantee of 24/7 uptime or unlimited free Groq requests. Do not upgrade to paid billing accidentally. Public GitHub delivery, public TLS, live Groq access remain deployment/submission steps.

## Restaurant discovery

Search computes eligible dishes first, then groups the full filtered result into distinct restaurants before dish pagination. This keeps menu counts/starting totals accurate rather than grouping only the first 24 dishes. Restaurant cards expose no descriptions. Selecting a card invokes the existing authenticated get_menu tool, with validated filters. Menus retain profile constraints and a single restaurant ID; the same ordering rules remain authoritative. The UI provides a menu back action, live cart and explicit cross-restaurant cart guidance.
