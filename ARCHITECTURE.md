# Architecture

React UI → same-origin FastAPI → authenticated official MCP ClientSession → FastMCP Streamable HTTP tools → commerce/order services → SQLAlchemy/PyMySQL → TiDB Cloud Starter over verified TLS.

Genie interprets open-ended text through Groq, falling back to Cloudflare Workers AI on quota, service or response failures. Cloudflare Tunnel is unrelated and unnecessary for inference. No local language-model runtime is present. Optional server-side Whisper is speech recognition, not a chat fallback. Installed system voices generate speech output.

## Model routing and efficiency

Only exact commands bypass the model. Commands containing additional restrictions remain model-parsed. Confirmation handling is separate from interpretation and calls tools only after a valid preview. All provider outputs must be valid JSON with an allowed action and validated filter/quantity fields. No provider reasoning content is returned or stored.

A concise stable system prompt plus compact state replaces full menu/history uploads. At most six dish references and four bounded history messages are sent, with profile/active restrictions preserved. Saved address, email and password fields and restaurant descriptions are excluded. User text/history can of course contain personal text the user supplied. Max completion tokens default to 512; GPT-OSS reasoning effort is low. Tool-result replies do not need another inference request.

Per-provider shared locks prevent a concurrent-user retry storm. A Groq quota rejection records Retry-After and the relevant exhausted token/request reset duration. Requests during that cooldown go directly to Workers AI. The next AI-requiring request after cooldown acts as the recovery probe; success restores Groq priority. There is no polling task. Timeout/invalid response retries use backoff; authentication/model-access failures use a longer cooldown. Cloudflare daily-allocation error 3036 waits until the next UTC daily window; other limits use available headers/backoff. At most one attempt per provider is made per turn. If both fail, typed error plus manual browsing is available; ordering is never fabricated.

Cooldowns are process-local and reset on restart. One worker is required. Provider configuration/status reads do not call an inference API. UI shows the responding engine, and API usage reports both attempts and measured tokens. Unknown billing remains null; rules/workflow-only turns report zero inference cost. There is no shared response cache containing user data.

## Database and commerce

TiDB has separate TIDB_* credentials and a dedicated database. TLS enforces CA-chain and hostname verification; the MySQL-compatible session starts in pessimistic transaction mode. The native MySQL configuration is retained only for explicit legacy/disposable test mode. Existing local data is not silently copied; a new TiDB database starts fresh.

Passwords use Argon2; bearer tokens are stored as digests. Authentication supplies identity for every cart/order tool, not caller-provided user IDs. Cart mutations use row locks and expected versions. Profile edits preserve cart items while invalidating affected previews. Diet/allergen safety, restaurant availability, city, fee-inclusive budget, spice and ETA are enforced in code. Explicit preference reset never relaxes profile restrictions. Milder swaps and restaurant replacement are atomic.

Preview saves a five-minute confirmation bound to the user, cart/version and immutable quote. Placement revalidates all of them and the high-value acknowledgement, creates an order and clears the cart in one transaction. The stored order ID makes retries idempotent. Confirmation IDs stay in code because the model cannot reliably enforce authorization or freshness. Questions retain previews; mutations invalidate them.

Group invite membership is explicit. Only line owners edit items, shared dishes satisfy every member, and only the host checks out. The simulator advances orders by elapsed timestamps. SSE pushes cart/order snapshots and streams finalized chat response fragments; this is not native model token streaming. No actual payments/delivery operations occur.

## Audio, UI and operational boundaries

One controller owns playback and pending speech requests. Switching messages or starting microphone recording cancels old playback/fetch work; late responses cannot restart it. Navigation releases tracks, timers and object URLs. Microphone permission remains in the browser; unrelated system audio cannot be muted by the site. Transcripts are editable before submission.

The app supports guest read-only menus, explicit cart-switch confirmation, responsive layout, group subtotals, Hindi/English common UI, back navigation, clear chat and expiry-aware checkout. Allergen unknowns are not safe; kitchen cross-contact is not verified. ETAs based on city centres are labelled estimates.

External AI/database connections do not host the application. A continuously running host and public HTTPS endpoint are needed for remote users/MCP clients. Free service quotas are finite. Optional Docker runs the app only. Live TiDB, live provider model quality, physical microphone and Docker execution are separate from the mock-adapter and real-MySQL regression checks performed in the build environment.
