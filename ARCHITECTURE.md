# Architecture

Browser React UI → same-origin FastAPI → authenticated MCP ClientSession → official FastMCP Streamable HTTP → commerce/order functions → SQLAlchemy/MySQL.

Genie adds a local Ollama intent parser before the same MCP client. It receives only dietary/city/budget preferences, bounded history and clean dish candidates, not raw restaurant descriptions, passwords or delivery address. Untrusted model output is parsed as data, never executed. Only the explicit confirmation workflow can call placement. Local Whisper handles recording; installed macOS `say` or Linux `espeak` produces WAV speech. There is no Groq request path.

## State and safety

A bearer token is stored as a SHA-256 digest in MySQL. Passwords use Argon2. All commerce lookups use the authenticated identity, never a user ID supplied in tool arguments. Group invites are random and expire; only line owners edit their items and only the host checks out. Shared items must satisfy every member's restrictions.

A cart has absolute quantities, version and explicit constraints. Mutations run in transactions with row locks and optional expected-version checks. Diet/allergen checks, open status, restaurant/city consistency, budget including fees, spice and ETA are enforced by commerce code. Constraints merge conservatively; only the explicit reset tool can release conversational restrictions. Profile restrictions remain separate. Milder swaps change only spice preferences and validate the entire replacement atomically.

Preview stores a five-minute confirmation bound to user, cart version and immutable quote. Placement checks it again under locks, recomputes the quote, checks high-value acknowledgement, creates one order and clears the cart atomically. The confirmation stores the created order ID, so retries return that order. Questions do not clear previews; successful cart changes invalidate them. Profile updates retain items but invalidate materially affected previews. Invalid items remain removable; neither the model nor UI can force checkout.

Orders progress PLACED → ACCEPTED → PREPARING → OUT_FOR_DELIVERY → DELIVERED through a timestamp-driven simulator. Restart catches up elapsed transitions. Cancelling is limited to the early states. SSE pushes cart/order snapshots; chat sends status, tool trace and finalized reply fragments. It is not native token streaming from Ollama.

## Audio and UI

A module-level audio controller owns at most one fetch/playback job and one microphone owner. Each job has an AbortController and identity. A late response is ignored if ownership changed; switching message or starting recording aborts the job, pauses media and releases its object URL. Unmount stops recording tracks/timers. Browsers cannot pause unrelated operating-system applications. Transcript review is deliberate: recording never automatically submits an order.

Guest reads are a separate public catalogue route with a fixed disclosed default profile and no cart identity. Authenticated discovery still uses MCP and the user's saved restrictions. Images are illustrations, not restaurant photographs. Without coordinates, ETA explicitly uses the city centre.

## Operational limits

One application worker owns per-user asynchronous chat locks and simulator. MySQL transactions protect cross-request cart/confirmation operations. Ollama inference capacity depends on host memory; simultaneous requests can queue or time out, with a clear error and saved cart. The sample evals test a deterministic workflow; live model understanding is a separate measurement. First-time model/dependency downloads require internet. This is a food-order simulation without payments or actual restaurant operations.
