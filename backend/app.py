"""Same-origin web application, auth, API and real remote MCP endpoint."""

import asyncio, contextlib, hashlib, secrets, time, json, os
from contextlib import asynccontextmanager
from pathlib import Path
from argon2 import PasswordHasher
from fastapi import FastAPI, Request, HTTPException, UploadFile, File
from fastapi.responses import JSONResponse, FileResponse, StreamingResponse, Response
from fastapi.staticfiles import StaticFiles
from sqlalchemy import select, func
from .database import *
from .schemas import *
from . import commerce, orders, extras, agent
from .mcp_server import mcp, identity

ph = PasswordHasher()
catalogue_info = {}
attempts = {}
ai_attempts = {}


def limit_ai(uid):
    """Per-account limit; provider quotas still apply across every account."""
    now = time.monotonic()
    recent = [t for t in ai_attempts.get(uid, []) if t > now - 60]
    if len(recent) >= int(os.getenv("AI_REQUESTS_PER_MINUTE", "6")):
        raise HTTPException(429, "Please wait a minute before sending another AI request.")
    ai_attempts[uid] = recent + [now]
    if len(ai_attempts) > 10000:
        for key in list(ai_attempts):
            if not ai_attempts[key] or ai_attempts[key][-1] < now - 60:
                del ai_attempts[key]


@asynccontextmanager
async def lifespan(app):
    global catalogue_info
    catalogue_info = initialize()
    worker = asyncio.create_task(orders.simulator())
    async with mcp.session_manager.run():
        try:
            yield
        finally:
            worker.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await worker


app = FastAPI(title="Twiggy + Genie", lifespan=lifespan)


@app.exception_handler(commerce.RuleError)
async def rule_error(req, exc):
    return JSONResponse({"detail": str(exc), "code": exc.code}, status_code=400)


@app.middleware("http")
async def authenticate(req, call_next):
    public = ["/api/signup", "/api/login", "/api/eval/token", "/api/health", "/api/browse"]
    if req.url.path.startswith("/api/") or req.url.path.startswith("/mcp"):
        if req.url.path not in public:
            token = req.headers.get("authorization", "").removeprefix("Bearer ")
            with transaction() as db:
                t = db.get(Token, hashlib.sha256(token.encode()).hexdigest())
                if not t or t.expires < time.time():
                    return JSONResponse(
                        {"detail": "Please sign in again."}, status_code=401
                    )
                req.state.uid = t.user_id
                req.state.token = token
                ctx = identity.set(t.user_id)
            try:
                response = await call_next(req)
            finally:
                identity.reset(ctx)
        else:
            if req.method == "POST":
                key = (req.client.host, req.url.path)
                now = time.time()
                recent = [t for t in attempts.get(key, []) if t > now - 60]
                if len(recent) >= int(os.getenv("AUTH_RATE_LIMIT", "60")):
                    return JSONResponse(
                        {"detail": "Too many attempts; try again in one minute."},
                        status_code=429,
                    )
                attempts[key] = recent + [now]
            response = await call_next(req)
        response.headers["Cache-Control"] = "no-store"
    else:
        response = await call_next(req)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Referrer-Policy"] = "same-origin"
    return response


def issue(db, u):
    raw = secrets.token_urlsafe(32)
    db.add(
        Token(
            id=hashlib.sha256(raw.encode()).hexdigest(),
            user_id=u.id,
            expires=time.time() + 86400,
        )
    )
    return {"token": raw, "user_id": u.id}


def add_user(p, email=None, password=None):
    from sqlalchemy.exc import IntegrityError

    try:
        with transaction() as db:
            u = User(
                id=identifier(),
                email=email.lower() if email else None,
                password=ph.hash(password) if password else None,
                profile=p.model_dump_json(),
                conversation="[]",
                chat_state="{}",
            )
            db.add(u)
            db.add(Cart(id=u.id, owner_id=u.id, version=0, data=dump({"items": {}})))
            return issue(db, u)
    except IntegrityError:
        raise HTTPException(409, "This email is already registered.")


@app.post("/api/signup")
def signup(p: Signup):
    return add_user(
        Profile.model_validate(p.model_dump(exclude={"email", "password"})),
        p.email,
        p.password,
    )


@app.post("/api/eval/token")
def eval_token(p: Profile):
    if os.getenv("ENABLE_EVAL_TOKEN", "0") != "1":
        raise HTTPException(404)
    return {"token": add_user(p)["token"]}


@app.post("/api/login")
def login(p: Login):
    with transaction() as db:
        u = db.scalar(select(User).where(User.email == p.email.lower()))
        try:
            ph.verify(u.password if u else ph.hash("dummy-password-check"), p.password)
        except Exception:
            raise HTTPException(401, "Email or password is incorrect.")
        return issue(db, u)


@app.post("/api/logout")
def logout(req: Request):
    with transaction() as db:
        db.delete(db.get(Token, hashlib.sha256(req.state.token.encode()).hexdigest()))
    return {"ok": True}


@app.post("/api/browse")
def browse(filters: Search, city: str = "Bengaluru", restaurant_id: str | None = None):
    profile = Profile(city=city).model_dump()
    return commerce.search(None, filters, restaurant_id, guest_profile=profile)


@app.get("/api/profile")
def profile(req: Request):
    with transaction() as db:
        return {"id": req.state.uid, **commerce.user_profile(db, req.state.uid)}


@app.put("/api/profile")
def update_profile(p: Profile, req: Request):
    with transaction() as db:
        u = lock(db, User, req.state.uid)
        old = unpack(u, "profile")
        u.profile = p.model_dump_json()
        changed = any(old.get(k) != getattr(p, k) for k in ("city", "diet", "allergens", "budget", "address", "latitude", "longitude"))
        c = lock(db, Cart, u.id)
        if changed:
            state = unpack(u, "chat_state")
            state.pop("preview", None)
            state.pop("high_prompted", None)
            u.chat_state = dump(state)
            c.version += 1
            for g in db.scalars(select(Group).with_for_update()).all():
                if u.id in unpack(g, "members"):
                    lock(db, Cart, g.id).version += 1
        warning = None
        try:
            commerce.quote(db, c)
        except commerce.RuleError as exc:
            warning = str(exc)
    return {"id": req.state.uid, **p.model_dump(), "cart_warning": warning}


@app.get("/api/health")
def health():
    with engine.connect() as db:
        db.exec_driver_sql("SELECT 1")
    return {
        "status": "ok",
        "database": engine.dialect.name,
        "catalogue": catalogue_info,
    }


@app.get("/api/system")
async def system(req: Request):
    import httpx
    model = os.getenv("OLLAMA_MODEL", "qwen3.5:4b")
    reachable, installed = False, False
    try:
        async with httpx.AsyncClient(timeout=3, trust_env=False) as http:
            r = await http.get(os.getenv("OLLAMA_URL", "http://127.0.0.1:11434").rstrip("/") + "/api/tags")
        r.raise_for_status()
        reachable = True
        installed = model in [m.get("name") for m in r.json().get("models", [])]
    except (httpx.HTTPError, ValueError):
        pass
    return {"provider": "ollama", "configured": reachable and installed,
            "ollama_reachable": reachable, "model_installed": installed,
            "model": model, "database": "connected", "agent_mode": os.getenv("AGENT_MODE", "ollama"),
            "catalogue": catalogue_info}


@app.post("/api/tools/{name}")
async def api_tool(name: str, req: Request):
    # Browser commerce also uses the authenticated MCP client.
    args = await req.json()
    async with agent.client(req.state.token) as client:
        return await agent.call(client, name, args)


@app.get("/api/orders")
def order_list(req: Request):
    return orders.list_orders(req.state.uid)


@app.get("/api/recommendations")
def recommendations(req: Request):
    return extras.recommendations(req.state.uid)


@app.get("/api/history")
def history(req: Request):
    with transaction() as db:
        return unpack(db.get(User, req.state.uid), "conversation")


@app.delete("/api/history")
async def forget(req: Request):
    async with agent._locks.setdefault(req.state.uid, asyncio.Lock()):
        with transaction() as db:
            u = lock(db, User, req.state.uid)
            u.conversation = "[]"
            u.chat_state = "{}"
    return {"ok": True}


@app.post("/api/chat")
async def chat(p: Chat, req: Request):
    limit_ai(req.state.uid)
    async def events():
        try:
            async for event in agent.respond(
                req.state.uid, req.state.token, p.message, p.language
            ):
                yield "data: " + dump(event) + "\n\n"
        except Exception as e:
            yield (
                "data: "
                + dump(
                    {
                        "type": "error",
                        "text": str(e)
                        if isinstance(e, commerce.RuleError)
                        else "Chat connection failed. You can continue browsing and ordering manually.",
                    }
                )
                + "\n\n"
            )

    return StreamingResponse(
        events(), media_type="text/event-stream", headers={"X-Accel-Buffering": "no"}
    )


@app.get("/api/events")
async def events(req: Request, group_id: str | None = None):
    async def stream():
        previous = None
        for _ in range(120):
            if await req.is_disconnected():
                break
            try:
                snapshot = {
                    "orders": orders.list_orders(req.state.uid),
                    "cart": commerce.view_cart(req.state.uid, group_id),
                }
                payload = dump(snapshot)
                if payload != previous:
                    yield "data: " + payload + "\n\n"
                    previous = payload
                else:
                    yield ": heartbeat\n\n"
            except commerce.RuleError:
                break
            await asyncio.sleep(2)

    return StreamingResponse(
        stream(), media_type="text/event-stream", headers={"X-Accel-Buffering": "no"}
    )


@app.post("/api/groups")
async def group_create(req: Request):
    data = await req.json()
    return extras.create_group(req.state.uid, str(data.get("name", "Lunch together")))


@app.post("/api/groups/join")
async def group_join(req: Request):
    return extras.join_group(req.state.uid, str((await req.json()).get("invite", "")))


@app.get("/api/groups/{gid}")
def group_get(gid: str, req: Request):
    return extras.group_info(req.state.uid, gid)


@app.post("/api/groups/{gid}/share")
async def group_share(gid: str, req: Request):
    data = await req.json()
    return extras.share_line(
        req.state.uid, gid, data["dish_id"], data.get("shared", False)
    )


@app.post("/api/voice/transcribe")
async def voice(req: Request, audio: UploadFile = File(...), language: str = "en"):
    limit_ai(req.state.uid)
    commerce.require(language in ("en", "hi"), "LANGUAGE", "Select English or Hindi.")
    raw = await audio.read(12_000_001)
    return {"text": await extras.transcribe(raw, language, audio.content_type or "audio/webm")}


@app.post("/api/voice/speak")
async def speak(p: Chat, req: Request):
    data, mime = await asyncio.to_thread(extras.speak, p.message, p.language)
    return Response(data, media_type=mime)


DIST = ROOT / "frontend/dist"
if DIST.exists():
    app.mount("/assets", StaticFiles(directory=DIST / "assets"), name="assets")


@app.get("/")
def home():
    if not (DIST / "index.html").exists():
        raise HTTPException(503, "Frontend not built. Run python setup.py.")
    return FileResponse(DIST / "index.html")


# Mount last: the MCP SDK owns the exact /mcp endpoint and protocol negotiation.
app.mount("/", mcp.streamable_http_app())
