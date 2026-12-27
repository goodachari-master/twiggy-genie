"""Run against a started local DEMO server: python -m pytest tests -q.
Creates isolated users. API/MCP integration uses the real database. Focused
setup and Mac conversion tests use mocks; browser tests emulate scroll returns.
"""

import os, uuid, asyncio, concurrent.futures, time
import httpx, pytest
from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client

URL = os.getenv("TEST_URL", "http://127.0.0.1:8000")


def test_browser_auth_chat_navigation_and_recovery():
    """Real UI/API/MCP/database flow plus modern scroll-return regression.

    Opt in with RUN_BROWSER_TESTS=1 after installing Playwright/Chromium.
    """
    if os.getenv("RUN_BROWSER_TESTS") != "1":
        pytest.skip("Set RUN_BROWSER_TESTS=1 to run Chromium integration")
    from playwright.sync_api import sync_playwright

    with sync_playwright() as p:
        kwargs = {"headless": True}
        if os.getenv("BROWSER_EXECUTABLE"):
            kwargs.update(
                executable_path=os.environ["BROWSER_EXECUTABLE"],
                args=["--no-sandbox", "--single-process", "--disable-gpu"],
            )
        browser = p.chromium.launch(**kwargs)
        try:
            context = browser.new_context()
            context.add_init_script("""const original = Element.prototype.scrollIntoView;
                Element.prototype.scrollIntoView = function(...args) {
                    original.apply(this, args); return Promise.resolve();
                };""")
            page = context.new_page()
            page.set_default_timeout(10000)
            errors = []
            page.on("pageerror", lambda e: errors.append(str(e)))
            page.on(
                "console",
                lambda m: (
                    errors.append(m.text)
                    if m.type == "error"
                    and ("TypeError" in m.text or "Twiggy view error" in m.text)
                    else None
                ),
            )
            page.goto(URL)
            page.get_by_role("button", name="Get started", exact=True).wait_for()
            # Unmounting chat used to reproduce v-is-not-a-function exactly.
            page.get_by_role("button", name="Ask Genie", exact=True).click()
            page.get_by_role("button", name="My orders", exact=True).click()
            page.get_by_role("button", name="Order together", exact=True).click()
            page.get_by_role("button", name="Discover", exact=True).click()
            page.get_by_role("button", name="Sign in", exact=True).click()
            email = "browser-" + uuid.uuid4().hex + "@example.test"
            page.get_by_label("Your name", exact=True).fill("Browser Customer")
            page.get_by_label("Email", exact=True).fill(email)
            page.get_by_label("Password", exact=True).fill("local-test-password")
            page.get_by_role("button", name="Create account", exact=True).click()
            page.get_by_label("Delivery address", exact=True).fill(
                "Browser integration address"
            )
            page.get_by_label("Diet", exact=True).select_option("veg")
            page.get_by_role("button", name="Save preferences", exact=True).click()
            page.get_by_role("dialog").wait_for(state="hidden")
            page.locator(".restaurant-card").first.wait_for()
            restaurant_id = page.locator(".restaurant-card").first.get_attribute("data-restaurant-id")
            page.locator(".restaurant-open").first.click()
            page.locator(".food-card").first.wait_for()
            assert all(value == restaurant_id for value in page.locator(".food-card").evaluate_all("nodes => nodes.map(n => n.dataset.restaurantId)"))
            page.get_by_role("button", name="← All restaurants", exact=True).click()
            page.locator(".restaurant-open").first.wait_for()
            page.locator(".restaurant-open").first.click()
            page.locator(".food-card").first.wait_for()
            page.locator(".food-card .add").first.click()
            page.locator(".cart-line").first.wait_for()
            page.get_by_role("button", name="Review order", exact=True).click()
            page.get_by_role("button", name="Yes, place this order", exact=True).click()
            page.locator(".order-card").first.wait_for()
            page.get_by_role("button", name="Ask Genie", exact=True).click()
            composer = page.get_by_label("Message Genie", exact=True)
            composer.fill("hi")
            composer.press("Enter")
            page.wait_for_function(
                "document.querySelector('.message.assistant')?.textContent.includes('Hi!')"
            )
            page.get_by_role("button", name="Clear chat", exact=True).click()
            page.wait_for_function("document.querySelectorAll('.message').length === 0")
            for name in ("My orders", "Order together", "Ask Genie", "Discover"):
                page.get_by_role("button", name=name, exact=True).click()
            page.set_viewport_size({"width": 390, "height": 844})
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
            assert page.get_by_text("Let’s get you back to your meal.").count() == 0
            assert not errors, errors
            context.close()
            browser.close()
            browser = p.chromium.launch(**kwargs)

            expired = browser.new_context()
            expired.add_init_script(
                "sessionStorage.setItem('twiggy-token','expired-test-token')"
            )
            page = expired.new_page()
            page.goto(URL)
            page.get_by_label("Email", exact=True).wait_for()
            assert page.evaluate("sessionStorage.getItem('twiggy-token')") is None
            assert page.get_by_text("Let’s get you back to your meal.").count() == 0
            expired.close()
            browser.close()
            browser = p.chromium.launch(**kwargs)

            restricted = browser.new_context()
            restricted.add_init_script(
                "Storage.prototype.getItem=()=>{throw new DOMException('Storage blocked','SecurityError')}; Storage.prototype.setItem=()=>{throw new DOMException('Storage blocked','SecurityError')};"
            )
            page = restricted.new_page()
            page.goto(URL)
            page.get_by_role("button", name="Get started", exact=True).wait_for()
            page.get_by_label("Language / भाषा").select_option("hi")
            page.get_by_role("button", name="Genie से पूछें", exact=True).click()
            assert page.get_by_text("Let’s get you back to your meal.").count() == 0
            restricted.close()
        except Exception:
            if not page.is_closed():
                page.screenshot(path="/tmp/twiggy-browser-failure.png", full_page=True)
                print(page.locator("body").inner_text()[:5000])
            raise
        finally:
            browser.close()


def test_setup_private_configuration_is_preserved(monkeypatch, tmp_path):
    import importlib.util, pathlib
    spec = importlib.util.spec_from_file_location("local_setup", pathlib.Path(__file__).resolve().parents[1] / "setup.py")
    setup = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(setup)
    monkeypatch.setattr(setup, "ROOT", tmp_path)
    original = "MYSQL_PASSWORD=private\nAGENT_MODE=ollama\n"
    (tmp_path / ".env").write_text(original)
    setup.configure_database()
    assert (tmp_path / ".env").read_text() == original


@pytest.fixture
def client():
    with httpx.Client(base_url=URL, timeout=30, trust_env=False) as c:
        yield c


def user(c, **p):
    r = c.post(
        "/api/eval/token",
        json={
            "diet": "veg",
            "city": "Bengaluru",
            "budget": 500,
            "address": "Test address",
            **p,
        },
    )
    r.raise_for_status()
    return {"Authorization": "Bearer " + r.json()["token"]}


def call(c, h, name, **args):
    return c.post("/api/tools/" + name, headers=h, json=args)


def add(c, h, id="D0009", quantity=1, **kwargs):
    return call(c, h, "add_to_cart", dish_id=id, quantity=quantity, **kwargs)


def test_health_and_frontend(client):
    assert client.get("/api/health").json()["status"] == "ok"
    assert '<div id="root">' in client.get("/").text
    assert client.get("/api/profile").status_code == 401


def test_unsupported_diet_rejected(client):
    assert client.post('/api/eval/token', json={'diet': 'vegan', 'city': 'Bengaluru'}).status_code == 422
    h = user(client)
    assert call(client, h, 'search_restaurants', diet='vegan').status_code >= 400


@pytest.mark.parametrize(
    "message,language,expected",
    [("hi", "en", "Hi!"), ("gy", "en", "understand"), ("नमस्ते", "hi", "नमस्ते")],
)
def test_chat_greetings_and_unknown(client, message, language, expected):
    import json

    h = user(client)
    response = client.post(
        "/api/chat", headers=h, json={"message": message, "language": language}
    )
    done = [
        json.loads(line[6:])
        for line in response.text.splitlines()
        if line.startswith("data: ")
    ][-1]
    assert expected in done["reply"]
    assert done["tool_calls"] == 0 and not done["order"]
    assert client.delete("/api/history", headers=h).status_code == 200
    assert client.get("/api/history", headers=h).json() == []


def test_invalid_audio_has_useful_error(client):
    h = user(client)
    response = client.post(
        "/api/voice/transcribe?language=hi",
        headers=h,
        files={"audio": ("empty.webm", b"", "audio/webm")},
    )
    assert response.status_code == 400
    assert "No audio" in response.json()["detail"]


@pytest.mark.parametrize(
    "language,message",
    [
        ("en", "Hello. I would like vegetarian rice under three hundred rupees."),
        ("hi", "नमस्ते मुझे चावल चाहिए।"),
    ],
)
def test_real_ollama_speech_roundtrip(client, language, message):
    if os.getenv("RUN_VOICE_TESTS") != "1":
        pytest.skip(
            "Set RUN_VOICE_TESTS=1 with a real local Whisper and installed system voices for the real voice round-trip"
        )
    h = user(client)
    spoken = client.post(
        "/api/voice/speak", headers=h, json={"message": message, "language": language}
    )
    assert spoken.status_code == 200, (
        spoken.text[:200] if spoken.status_code != 200 else ""
    )
    assert spoken.headers["content-type"] == "audio/wav"
    assert spoken.content[:4] == b"RIFF"
    recorded = client.post(
        "/api/voice/transcribe?language=" + language,
        headers=h,
        files={"audio": ("voice.wav", spoken.content, "audio/wav")},
    )
    assert recorded.status_code == 200, recorded.text
    assert recorded.json()["text"].strip()
    if language == "en":
        assert "rice" in recorded.json()["text"].lower()


def test_mac_audio_conversion_contract(monkeypatch):
    import sys, pathlib, struct

    sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
    from backend import extras

    monkeypatch.setattr(
        extras.shutil,
        "which",
        lambda name: "/usr/bin/" + name if name in ("say", "afconvert") else None,
    )
    seen = []

    def run(args, **kwargs):
        seen.append(args)
        if args[1:3] == ["-v", "?"]:
            return type("Result", (), {"stdout": "Lekha hi_IN # नमस्ते"})()
        if args[0].endswith("afconvert"):
            pathlib.Path(args[-1]).write_bytes(
                b"RIFF" + struct.pack("<I", 36) + b"WAVE" + bytes(32)
            )
        else:
            pathlib.Path(args[args.index("-o") + 1]).write_bytes(b"FORM AIFF")

    monkeypatch.setattr(extras.subprocess, "run", run)
    data, mime = extras.speak("नमस्ते", "hi")
    assert mime == "audio/wav" and data[:4] == b"RIFF"
    assert any("LEI16" in args for args in seen)
    assert any("Lekha" in args for args in seen)


@pytest.mark.parametrize(
    "diet,id",
    [
        ("veg", "D0002"),
        ("jain", "D0001"),
        ("eggetarian", "D0002"),
        ("veg", "D0002"),
    ],
)
def test_diet_rejections(client, diet, id):
    assert add(client, user(client, diet=diet), id).status_code == 400


@pytest.mark.parametrize(
    "allergen,id",
    [
        ("peanuts", "D0010"),
        ("groundnut", "D0010"),
        ("milk", "D0151"),
        ("dairy", "D0151"),
        ("soy", "D0451"),
        ("cashew", "D0003"),
    ],
)
def test_allergen_rejections(client, allergen, id):
    assert add(client, user(client, allergens=[allergen]), id).status_code == 400


def test_unknown_allergens_closed_and_budget(client):
    h = user(client, budget=150)
    assert add(client, h).status_code == 400  # Supplied dish price plus delivery exceeds 150
    from backend.commerce import safe, RuleError
    with pytest.raises(RuleError, match="missing"):
        safe({"diet": "veg", "available": True, "allergens": None}, {"diet": "veg", "allergens": []})
    assert add(client, h, "D0301").status_code == 400


def test_quantity_and_rollback(client):
    h = user(client)
    assert add(client, h).status_code == 200
    assert add(client, h, quantity=20).status_code == 400
    assert call(client, h, "view_cart").json()["items"][0]["quantity"] == 1
    assert add(client, h, quantity=-1).status_code >= 400


def test_explicit_constraints(client):
    h = user(client)
    assert call(client, h, "set_order_constraints", max_price=150).status_code == 200
    assert add(client, h).status_code == 400


def test_preview_and_idempotence(client):
    h = user(client)
    add(client, h)
    assert call(client, h, "place_order", confirmation_id="fake").status_code == 400
    p = call(client, h, "preview_order").json()
    add(client, h, quantity=2)
    assert (
        call(client, h, "place_order", confirmation_id=p["confirmation_id"]).status_code
        == 400
    )
    p = call(client, h, "preview_order").json()
    a = call(client, h, "place_order", confirmation_id=p["confirmation_id"])
    assert a.status_code == 200
    b = call(client, h, "place_order", confirmation_id=p["confirmation_id"])
    assert a.json()["id"] == b.json()["id"]


def test_address_and_profile_invalidation(client):
    h = user(client, address="")
    add(client, h)
    assert call(client, h, "preview_order").status_code == 400
    profile = client.get("/api/profile", headers=h).json()
    profile.pop("id")
    profile["address"] = "New address"
    client.put("/api/profile", headers=h, json=profile)
    add(client, h)
    p = call(client, h, "preview_order").json()
    profile["allergens"] = ["milk"]
    client.put("/api/profile", headers=h, json=profile)
    assert (
        call(client, h, "place_order", confirmation_id=p["confirmation_id"]).status_code
        == 400
    )


def test_high_value(client):
    h = user(client, budget=5000)
    add(client, h, quantity=15)
    p = call(client, h, "preview_order").json()
    assert p["requires_high_value_ack"]
    assert (
        call(client, h, "place_order", confirmation_id=p["confirmation_id"]).status_code
        == 400
    )
    assert (
        call(
            client, h, "acknowledge_high_value", confirmation_id=p["confirmation_id"]
        ).status_code
        == 200
    )
    assert (
        call(client, h, "place_order", confirmation_id=p["confirmation_id"]).status_code
        == 200
    )


def test_user_isolation(client):
    a = user(client)
    b = user(client)
    add(client, a)
    p = call(client, a, "preview_order").json()
    assert (
        call(client, b, "place_order", confirmation_id=p["confirmation_id"]).status_code
        == 400
    )
    o = call(client, a, "place_order", confirmation_id=p["confirmation_id"]).json()
    assert call(client, b, "track_order", order_id=o["id"]).status_code == 400
    assert call(client, b, "cancel_order", order_id=o["id"]).status_code == 400
    assert not call(client, b, "view_cart").json()["items"]


def test_filters_and_injection(client):
    h = user(client, allergens=["peanuts"])
    r = call(
        client, h, "search_restaurants", max_price=300, max_eta=30, min_rating=4.5
    ).json()
    assert r["dishes"]
    for d in r["dishes"]:
        assert (
            d["estimated_total_paise"] <= 30000
            and d["eta_minutes"] <= 30
            and d["rating"] >= 4.5
        )
        assert "description" not in d and "peanuts" not in d["allergens"]
    assert not client.get("/api/orders", headers=h).json()


def test_group_owner_and_restrictions(client):
    a = user(client)
    b = user(client, allergens=["tree_nut"])
    g = client.post("/api/groups", headers=a, json={"name": "Test table"}).json()
    assert (
        client.post(
            "/api/groups/join", headers=b, json={"invite": g["invite"]}
        ).status_code
        == 200
    )
    assert add(client, a, group_id=g["id"]).status_code == 200
    assert (
        client.post(
            "/api/groups/" + g["id"] + "/share",
            headers=a,
            json={"dish_id": "D0009", "shared": True},
        ).status_code
        == 400
    )
    assert call(client, b, "preview_order", group_id=g["id"]).status_code == 400
    assert call(client, a, "preview_order", group_id=g["id"]).status_code == 200


def test_atomic_swap(client):
    h = user(client, allergens=["peanuts"])
    add(client, h)
    assert add(client, h, "D0010", replace_dish_id="D0009").status_code == 400
    assert call(client, h, "view_cart").json()["items"][0]["id"] == "D0009"
    assert add(client, h, "D0005", replace_dish_id="D0009").status_code == 200


def test_parallel_checkout(client):
    h = user(client)
    add(client, h)
    p = call(client, h, "preview_order").json()

    def place(_):
        with httpx.Client(base_url=URL, timeout=30, trust_env=False) as c:
            return call(
                c, h, "place_order", confirmation_id=p["confirmation_id"]
            ).json()

    with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(place, range(2)))
    assert results[0]["id"] == results[1]["id"]


def test_sdk_real_client(client):
    h = user(client)

    async def scenario():
        async with httpx.AsyncClient(headers=h, trust_env=False) as http:
            async with streamable_http_client(
                URL + "/mcp", http_client=http
            ) as streams:
                async with ClientSession(streams[0], streams[1]) as s:
                    await s.initialize()
                    tools = (await s.list_tools()).tools
                    assert {
                        "search_restaurants",
                        "get_menu",
                        "add_to_cart",
                        "view_cart",
                        "preview_order",
                        "place_order",
                        "track_order",
                        "cancel_order",
                    } <= {t.name for t in tools}
                    assert all(t.inputSchema and t.outputSchema for t in tools)
                    assert (await s.call_tool("view_cart", {})).structuredContent["ok"]

    asyncio.run(scenario())


def test_signup_login_logout(client):
    email = f"{uuid.uuid4().hex}@example.test"
    password = "Test-only-password-123"
    assert (
        client.post(
            "/api/signup", json={"email": email, "password": password}
        ).status_code
        == 200
    )
    token = client.post(
        "/api/login", json={"email": email, "password": password}
    ).json()["token"]
    h = {"Authorization": "Bearer " + token}
    assert client.get("/api/profile", headers=h).status_code == 200
    client.post("/api/logout", headers=h)
    assert client.get("/api/profile", headers=h).status_code == 401


def test_expiry_and_simulator(client):
    """Adjust only this test's rows, then verify real server behaviour."""
    from sqlalchemy import create_engine, text

    dburl = os.getenv("TWIGGY_DATABASE_URL") or os.getenv("DATABASE_URL")
    if not dburl:
        pytest.skip(
            "Set TWIGGY_DATABASE_URL to the running test database for timestamp tests."
        )
    engine = create_engine(dburl)
    h = user(client)
    add(client, h)
    p = call(client, h, "preview_order").json()
    with engine.begin() as db:
        db.execute(
            text("UPDATE confirmations SET expires=:expiry WHERE id=:id"),
            {"expiry": time.time() - 1, "id": p["confirmation_id"]},
        )
    assert (
        call(client, h, "place_order", confirmation_id=p["confirmation_id"]).status_code
        == 400
    )
    p = call(client, h, "preview_order").json()
    o = call(client, h, "place_order", confirmation_id=p["confirmation_id"]).json()
    with engine.begin() as db:
        db.execute(
            text("UPDATE orders SET created=:created WHERE id=:id"),
            {"created": time.time() - 300, "id": o["id"]},
        )
    time.sleep(2.5)
    assert (
        call(client, h, "track_order", order_id=o["id"]).json()["status"] == "DELIVERED"
    )
    assert call(client, h, "cancel_order", order_id=o["id"]).status_code == 400
    engine.dispose()


def test_stream_updates(client):
    h = user(client)
    with client.stream("GET", "/api/events", headers=h) as response:
        assert response.status_code == 200
        for line in response.iter_lines():
            if line.startswith("data: "):
                import json

                assert "cart" in json.loads(line[6:])
                break


def test_delivery_tool(client):
    h = user(client, address="")
    add(client, h)
    assert (
        call(
            client, h, "set_delivery_address", address="Explicit user-provided address"
        ).status_code
        == 200
    )
    assert call(client, h, "preview_order").status_code == 200


def test_cloud_adapter_safe_intent_and_privacy(monkeypatch):
    import sys, pathlib, json
    sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
    from backend import agent
    real_client = httpx.AsyncClient
    requests = []
    def handler(request):
        requests.append(request)
        return httpx.Response(200, json={"choices": [{"message": {"content": json.dumps({"action": "search", "filters": {"diet": "veg", "max_price": 300}})}, "finish_reason": "stop"}], "usage": {"prompt_tokens": 20, "completion_tokens": 22}})
    monkeypatch.setenv("GROQ_API_KEY", "test-key")
    monkeypatch.setenv("AGENT_MODE", "cloud")
    monkeypatch.setattr(agent.httpx, "AsyncClient", lambda **kw: real_client(transport=httpx.MockTransport(handler), **kw))
    intent, engine, tokens = asyncio.run(agent.interpret("vegetarian under 300", {}, {"diet": "veg", "address": "PRIVATE ADDRESS", "email": "PRIVATE EMAIL"}, []))
    assert intent["filters"]["diet"] == "veg" and engine == "groq" and tokens == 42
    assert requests[0].url.host == "api.groq.com"
    assert requests[0].headers["authorization"] == "Bearer test-key"
    assert json.loads(requests[0].content)["max_completion_tokens"] == 512
    assert b"PRIVATE" not in requests[0].content


@pytest.mark.parametrize("status,code", [(404, "AI_UNAVAILABLE"), (400, "AI_UNAVAILABLE"), (500, "AI_UNAVAILABLE")])
def test_cloud_errors_do_not_expose_provider_body(monkeypatch, status, code):
    from backend import agent
    real_client = httpx.AsyncClient
    monkeypatch.setenv("GROQ_API_KEY", "private-test-key")
    monkeypatch.setattr(agent.httpx, "AsyncClient", lambda **kw: real_client(transport=httpx.MockTransport(lambda r: httpx.Response(status, text="sensitive provider body")), **kw))
    with pytest.raises(agent.RuleError) as error:
        asyncio.run(agent.cloud_chat([{ "role": "user", "content": "hi"}]))
    assert error.value.code == code
    assert "sensitive" not in str(error.value) and "private-test-key" not in str(error.value)


def test_local_transcription_language(monkeypatch):
    import types, sys
    from backend import extras
    class Model:
        def transcribe(self, raw, **kwargs):
            assert kwargs["language"] == "hi"
            return [types.SimpleNamespace(text="नमस्ते")], None
    monkeypatch.setitem(sys.modules, "faster_whisper", types.SimpleNamespace(WhisperModel=lambda *a, **kw: Model()))
    monkeypatch.setattr(extras, "_whisper_model", None)
    assert asyncio.run(extras.transcribe(b"fake audio" * 20, "hi", "audio/mp4")) == "नमस्ते"


def test_cloud_invalid_json_cannot_place_order(monkeypatch):
    from backend import agent
    monkeypatch.setenv("AGENT_MODE", "cloud")
    async def malicious(*args, **kwargs):
        return '{"action":"place_order","confirmation_id":"invented"}', {}
    monkeypatch.setattr(agent, "cloud_chat", malicious)
    with pytest.raises(agent.RuleError):
        asyncio.run(agent.interpret("choose a seasonal meal", {}, {}, []))


def test_cloud_workflow_uses_real_mcp_and_waits_for_yes(client, monkeypatch):
    """Provider intent is simulated; MCP, database and confirmation are real."""
    if not (os.getenv("TWIGGY_DATABASE_URL") or os.getenv("DATABASE_URL")):
        pytest.skip("Set TWIGGY_DATABASE_URL to the same disposable test database")
    from backend import agent
    headers = user(client, diet="veg", allergens=["peanuts"])
    token = headers["Authorization"].removeprefix("Bearer ")
    uid = client.get('/api/profile', headers=headers).json()['id']
    monkeypatch.setenv('AGENT_MODE', 'cloud')
    replies = iter([
        '{"action":"search","filters":{"diet":"veg","max_price":300}}',
        '{"action":"add","index":0}',
    ])
    async def provider(messages, json_mode=False):
        assert json_mode
        return next(replies), {'total_tokens': 40}
    monkeypatch.setattr(agent, 'cloud_chat', provider)
    async def turn(message):
        events = [event async for event in agent.respond(uid, token, message)]
        return events[-1]
    async def scenario():
        found = await turn('vegetarian under 300 no peanuts')
        assert found['suggestions'] and found['engine'] == 'groq'
        preview = await turn('first one')
        assert preview['preview'] and not preview['order']
        assert client.get('/api/orders', headers=headers).json() == []
        placed = await turn('yes')
        assert placed['order'] and placed['engine'] == 'workflow'
        assert placed['order']['total_paise'] <= 30000
    asyncio.run(scenario())


def test_supplied_catalogue_fields_and_ids(client):
    import json
    from pathlib import Path
    from backend.schemas import CatalogueDish, CatalogueRestaurant, allergens
    source = json.loads((Path(__file__).resolve().parents[1] / 'data/catalogue.json').read_text())
    assert len(source['restaurants']) == 120 and len(source['dishes']) == 3000
    assert {r['city'] for r in source['restaurants']} == {'Bengaluru', 'Mumbai', 'Delhi', 'Hyderabad', 'Chennai', 'Pune'}
    assert len({r['id'] for r in source['restaurants']}) == 120
    assert len({d['id'] for d in source['dishes']}) == 3000
    first = CatalogueDish.model_validate(source['dishes'][0])
    assert first.id == 'D0001' and first.price_paise == 34300 and first.spice == 4
    assert CatalogueDish.model_validate(source['dishes'][2]).diet == 'jain'
    restaurant = CatalogueRestaurant.model_validate(source['restaurants'][0])
    assert restaurant.id == 'R001' and restaurant.latitude == 13.04221
    assert allergens(['tree_nut', 'tree_nuts', 'cashew']) == ['tree_nuts']
    h = user(client, diet='nonveg')
    menu = call(client, h, 'get_menu', restaurant_id='R001')
    assert menu.status_code == 200
    assert any(d['id'] == 'D0001' and d['price_paise'] == 34300 for d in menu.json()['dishes'])


def test_catalogue_migration_preserves_accounts_orders(monkeypatch):
    """Migration transaction test uses an isolated SQLite database, not live data."""
    from sqlalchemy import create_engine
    from backend import database as db
    isolated = create_engine('sqlite://')
    monkeypatch.setattr(db, 'engine', isolated)
    db.Base.metadata.create_all(isolated)
    with db.transaction() as session:
        session.add(db.User(id='kept', profile='{"diet":"veg"}', conversation='[]', chat_state='{"preview":"old"}'))
        session.add(db.Cart(id='kept', owner_id='kept', version=1, data='{"items":{"old":{}}}'))
        session.add(db.Restaurant(id='legacy-r', city='Mysuru', data='{}'))
        session.add(db.Dish(id='legacy-d', restaurant_id='legacy-r', data='{}'))
        session.add(db.Order(id='old-order', user_id='kept', status='DELIVERED', created=1, data='{"items":[]}'))
    with pytest.raises(RuntimeError, match='different catalogue'):
        db.initialize()
    result = db.initialize(replace_catalogue=True)
    assert result['dishes'] == 3000
    with db.transaction() as session:
        assert session.get(db.User, 'kept') and session.get(db.Order, 'old-order')
        assert db.unpack(session.get(db.Cart, 'kept'))['items'] == {}
        assert session.get(db.Cart, 'kept').version == 2
        assert session.get(db.Dish, 'D0001') and not session.get(db.Dish, 'legacy-d')
    isolated.dispose()


def test_restaurant_list_and_related_menu(client):
    h = user(client)
    result = call(client, h, 'search_restaurants', limit=1).json()
    assert len(result['dishes']) == 1 and result['restaurant_total'] > 1
    assert len({r['id'] for r in result['restaurants']}) == result['restaurant_total']
    selected = result['restaurants'][0]
    assert selected['matching_dishes'] > 0 and 'description' not in selected
    menu = call(client, h, 'get_menu', restaurant_id=selected['id']).json()
    assert menu['dishes'] and all(d['restaurant_id'] == selected['id'] for d in menu['dishes'])
    empty = call(client, h, 'get_menu', restaurant_id=selected['id'], filters={'query': 'nonexistent dish xyz'}).json()
    assert not empty['dishes']
    assert call(client, h, 'get_menu', restaurant_id=selected['id'], filters={}, limit=-1).status_code >= 400


def test_profile_edits_preserve_cart_and_allow_removal(client):
    h = user(client)
    add(client, h)
    before = call(client, h, "view_cart").json()
    profile = client.get("/api/profile", headers=h).json()
    profile.pop("id")
    profile["name"] = "New name"
    assert client.put("/api/profile", headers=h, json=profile).status_code == 200
    after = call(client, h, "view_cart").json()
    assert after["items"] == before["items"] and after["version"] == before["version"]
    profile["city"] = "Pune"
    r = client.put("/api/profile", headers=h, json=profile)
    assert r.status_code == 200 and r.json()["cart_warning"]
    assert call(client, h, "view_cart").json()["items"]
    assert call(client, h, "preview_order").status_code == 400
    assert call(client, h, "add_to_cart", dish_id="D0009", quantity=0).status_code == 200


def test_additive_constraints_and_explicit_reset(client):
    h = user(client, allergens=["peanuts"])
    assert call(client, h, "set_order_constraints", allergens=["milk"], max_price=300).status_code == 200
    assert call(client, h, "set_order_constraints", allergens=["soy"], max_price=500).status_code == 200
    cart = call(client, h, "view_cart").json()
    assert set(cart["constraints"]["allergens"]) == {"milk", "soy"}
    assert cart["constraints"]["max_price"] == 300
    assert call(client, h, "reset_order_preferences", expected_version=cart["version"]).status_code == 200
    assert call(client, h, "add_to_cart", dish_id="D0010", quantity=1).status_code == 400


def test_ambiguous_add_and_preview_question(client, monkeypatch):
    from backend import agent
    h = user(client)
    uid = client.get("/api/profile", headers=h).json()["id"]
    token = h["Authorization"].removeprefix("Bearer ")
    monkeypatch.setenv("AGENT_MODE", "cloud")
    replies = iter([
        '{"action":"search","filters":{}}',
        '{"action":"add","index":0}',
        '{"action":"add","index":0}',
        '{"action":"conversation","question":"Delivery is included in the displayed total."}',
    ])
    async def model(*a, **kw): return next(replies), {}
    monkeypatch.setattr(agent, "cloud_chat", model)
    async def turn(text): return [e async for e in agent.respond(uid, token, text)][-1]
    async def scenario():
        await turn("find food")
        unsure = await turn("add something")
        assert unsure["error_code"] == "AMBIGUOUS"
        assert not call(client, h, "view_cart").json()["items"]
        ready = await turn("first one")
        question = await turn("Does that include delivery?")
        assert question["preview"]["confirmation_id"] == ready["preview"]["confirmation_id"]
        assert (await turn("yes"))["order"]
    asyncio.run(scenario())


def test_guest_cannot_mutate_and_menu_matches(client):
    r = client.post("/api/browse?city=Bengaluru", json={})
    assert r.status_code == 200 and r.json()["restaurants"]
    rid = r.json()["restaurants"][0]["id"]
    menu = client.post("/api/browse?restaurant_id=" + rid, json={}).json()
    assert menu["dishes"] and all(d["restaurant_id"] == rid for d in menu["dishes"])
    assert call(client, {}, "start_new_cart", dish_id="D0009", expected_version=0).status_code == 401


def test_start_new_cart_is_atomic(client):
    h = user(client)
    add(client, h)
    old = call(client, h, "view_cart").json()
    assert call(client, h, "start_new_cart", dish_id="D0002", expected_version=old["version"]).status_code == 400
    assert call(client, h, "view_cart").json() == old
    assert call(client, h, "start_new_cart", dish_id="D0009", expected_version=old["version"] - 1).status_code == 400


def test_location_requires_pair():
    from backend.schemas import Profile
    with pytest.raises(ValueError): Profile(latitude=12)


def test_audio_exclusive_playback_and_late_response(tmp_path):
    import pathlib, subprocess, json
    source = (pathlib.Path(__file__).resolve().parents[1] / 'frontend/src/api.js').read_text()
    controller = source[source.index('let activeSpeech'):source.index('\nlet language')].replace('export ', '')
    script = r"""
const vm=require('vm'), assert=require('assert');
const played=[];let canceled=0;
const speech={cancel(){canceled++},getVoices(){return []},speak(u){played.push(u)}};
const Utterance=class {constructor(text){this.text=text}};
const ctx={AbortController,Symbol,Error,String,Event,CustomEvent:Event,getLanguage:()=> 'en',
 document:{querySelectorAll:()=>[]},speechSynthesis:speech,SpeechSynthesisUtterance:Utterance,
 window:{speechSynthesis:speech,SpeechSynthesisUtterance:Utterance,addEventListener(){},dispatchEvent(){}}};
vm.createContext(ctx);vm.runInContext(CONTROLLER,ctx);
(async()=>{
 await ctx.speak('A','1');await ctx.speak('A','1');assert.equal(played.length,1);
 const before=canceled;await ctx.speak('B','2');assert(canceled>before);assert.equal(played.length,2);
 played[0].onend();assert.equal(vm.runInContext('audioState()',ctx).key,'2:en');
 const release=ctx.beginRecording();assert.equal(vm.runInContext('audioState()',ctx).state,'Recording');
 await ctx.speak('C','3');assert.equal(played.length,2);assert.equal(ctx.beginRecording(),null);
 release();await ctx.speak('C','3');assert.equal(played.length,3);
 ctx.stopSpeech();assert.equal(vm.runInContext('audioState()',ctx).state,'idle');
})().catch(e=>{console.error(e);process.exitCode=1});
"""
    subprocess.run(['node','-e',script.replace('CONTROLLER',json.dumps(controller))],check=True)


def test_high_value_retry_after_lost_response(client):
    h = user(client, budget=5000)
    add(client, h, quantity=15)
    cid = call(client, h, 'preview_order').json()['confirmation_id']
    assert call(client, h, 'acknowledge_high_value', confirmation_id=cid).status_code == 200
    first = call(client, h, 'place_order', confirmation_id=cid).json()
    assert call(client, h, 'acknowledge_high_value', confirmation_id=cid).status_code == 200
    second = call(client, h, 'place_order', confirmation_id=cid).json()
    assert first['id'] == second['id']


@pytest.fixture(autouse=True)
def cloud_breaker_isolation(monkeypatch):
    import sys, pathlib
    sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
    from backend import agent
    monkeypatch.delenv("CLOUDFLARE_API_TOKEN", raising=False)
    monkeypatch.delenv("CLOUDFLARE_ACCOUNT_ID", raising=False)
    monkeypatch.setenv("AI_MAX_OUTPUT_TOKENS", "512")
    for name in agent._provider_state:
        agent._provider_state[name].update(until=0, failures=0, reason=None, fingerprint=None)
        agent._provider_locks[name] = asyncio.Lock()


def cloud_reply(provider="groq", action="search"):
    body = {"choices": [{"message": {"content": '{"action":"' + action + '"}'}, "finish_reason": "stop"}],
            "usage": {"prompt_tokens": 100, "completion_tokens": 20}}
    return {"success": True, "result": body} if provider == "cloudflare" else body


def configure_cloud_mock(monkeypatch, handler):
    from backend import agent
    real = httpx.AsyncClient
    monkeypatch.setenv("GROQ_API_KEY", "test-groq")
    monkeypatch.setenv("CLOUDFLARE_API_TOKEN", "test-cf")
    monkeypatch.setenv("CLOUDFLARE_ACCOUNT_ID", "a" * 32)
    monkeypatch.setattr(agent.httpx, "AsyncClient", lambda **kw: real(transport=httpx.MockTransport(handler), **kw))
    return agent


def test_cloud_quota_fallback_cooldown_and_recovery(monkeypatch):
    now = [100000.0]
    requests = []
    def handler(r):
        requests.append(r.url.host)
        if r.url.host == "api.groq.com" and requests.count(r.url.host) == 1:
            return httpx.Response(429, headers={"retry-after": "60", "x-ratelimit-remaining-requests": "0", "x-ratelimit-reset-requests": "2m"})
        return httpx.Response(200, json=cloud_reply("cloudflare" if r.url.host == "api.cloudflare.com" else "groq"))
    agent = configure_cloud_mock(monkeypatch, handler)
    monkeypatch.setattr(agent.time, "time", lambda: now[0])
    async def scenario():
        _, first = await agent.cloud_chat([], True)
        assert first["provider"] == "cloudflare" and len(requests) == 2
        assert agent.provider_status()["groq"]["retry_in_seconds"] == 120
        await agent.cloud_chat([], True)
        assert requests == ["api.groq.com", "api.cloudflare.com", "api.cloudflare.com"]
        now[0] += 121
        _, recovered = await agent.cloud_chat([], True)
        assert recovered["provider"] == "groq"
        assert len(requests) == 4
    asyncio.run(scenario())


def test_cloud_both_quotas_no_retry_loop(monkeypatch):
    requests = []
    def handler(r):
        requests.append(r)
        return httpx.Response(429, headers={"retry-after": "100"}, json={"errors": []})
    agent = configure_cloud_mock(monkeypatch, handler)
    async def scenario():
        for _ in range(2):
            with pytest.raises(agent.RuleError, match="cooling down"):
                await agent.cloud_chat([], True)
        assert len(requests) == 2
    asyncio.run(scenario())


def test_cloud_concurrent_users_share_primary_cooldown(monkeypatch):
    calls = []
    def handler(r):
        calls.append(r.url.host)
        if r.url.host == "api.groq.com": return httpx.Response(429, headers={"retry-after": "60"})
        return httpx.Response(200, json=cloud_reply("cloudflare"))
    agent = configure_cloud_mock(monkeypatch, handler)
    async def scenario():
        result = await asyncio.gather(*(agent.cloud_chat([], True) for _ in range(6)))
        assert all(usage["provider"] == "cloudflare" for _, usage in result)
        assert calls.count("api.groq.com") == 1
    asyncio.run(scenario())


def test_cloud_invalid_json_falls_back_without_exposing_reasoning(monkeypatch):
    def handler(r):
        if r.url.host == "api.groq.com":
            body = cloud_reply(); body["choices"][0]["message"]["content"] = "invalid json"
            body["choices"][0]["message"]["reasoning"] = "PRIVATE MODEL FIELD"
            return httpx.Response(200, json=body)
        return httpx.Response(200, json=cloud_reply("cloudflare"))
    agent = configure_cloud_mock(monkeypatch, handler)
    content, usage = asyncio.run(agent.cloud_chat([], True))
    assert usage["provider"] == "cloudflare" and usage["total_tokens"] == 240
    assert "PRIVATE" not in content and "PRIVATE" not in str(usage)


def test_cloud_direct_commands_save_calls_but_not_extra_constraints(monkeypatch):
    from backend import agent
    monkeypatch.setenv("AGENT_MODE", "cloud")
    calls = []
    async def model(*args, **kwargs):
        calls.append(args)
        return '{"action":"search","filters":{"allergens":["peanuts"]}}', {"provider": "groq"}
    monkeypatch.setattr(agent, "cloud_chat", model)
    async def scenario():
        for text in ("hi", "hello!", "show cart", "make it two", "first one", "checkout"):
            _, engine, tokens = await agent.interpret(text, {}, {}, [])
            assert engine == "workflow" and tokens == 0
        assert not calls
        result, engine, _ = await agent.interpret("make it two and no peanuts", {}, {}, [])
        assert len(calls) == 1 and engine == "groq" and result["filters"]["allergens"] == ["peanuts"]
    asyncio.run(scenario())


def test_tidb_verified_tls_and_separate_credentials(monkeypatch):
    import ssl
    from sqlalchemy.engine import make_url
    from backend import database as db
    monkeypatch.setattr(db, "DATABASE_PROVIDER", "tidb")
    for name, value in {"TIDB_HOST":"cluster.example.tidbcloud.com", "TIDB_PORT":"4000", "TIDB_USER":"prefix.user", "TIDB_PASSWORD":"p@ss/word", "TIDB_DATABASE":"twiggy"}.items():
        monkeypatch.setenv(name, value)
    monkeypatch.setenv("TWIGGY_DATABASE_URL", "mysql+pymysql://wrong:wrong@localhost/wrong")
    url, options = db.connection_settings()
    parsed = make_url(url)
    assert parsed.host == "cluster.example.tidbcloud.com" and parsed.password == "p@ss/word"
    assert options["ssl"].verify_mode == ssl.CERT_REQUIRED and options["ssl"].check_hostname
    assert options["init_command"] == "SET SESSION tidb_txn_mode='pessimistic'"
    monkeypatch.delenv("TIDB_PASSWORD")
    with pytest.raises(RuntimeError, match="TIDB_PASSWORD"): db.connection_settings()


@pytest.mark.parametrize("status", [401, 503, "timeout"])
def test_cloud_groq_timeout_and_auth_error_fall_back(monkeypatch, status):
    def handler(r):
        if r.url.host == "api.groq.com":
            if status == "timeout": raise httpx.ReadTimeout("SECRET BODY", request=r)
            return httpx.Response(status, text="SECRET BODY")
        return httpx.Response(200, json=cloud_reply("cloudflare"))
    agent = configure_cloud_mock(monkeypatch, handler)
    content, usage = asyncio.run(agent.cloud_chat([], True))
    assert usage["provider"] == "cloudflare" and "SECRET" not in str(usage) + content


def test_cloud_status_does_not_make_model_calls(monkeypatch):
    from backend import agent
    def denied(*args, **kwargs): pytest.fail("Status must not call a provider")
    monkeypatch.setattr(agent.httpx, "AsyncClient", denied)
    assert "groq" in agent.provider_status()


def test_retry_durations_and_cloudflare_daily_reset(monkeypatch):
    from backend import agent
    monkeypatch.setattr(agent.time, "time", lambda: 86400 + 3600)
    assert agent.duration_seconds("2m59.56s") == pytest.approx(179.56)
    assert agent.duration_seconds("500ms") == .5
    assert agent.duration_seconds("inf") == 0
    assert agent.duration_seconds("nonsense") == 0
    response = httpx.Response(429, json={"errors": [{"code": 3036}]})
    assert agent.retry_delay(response) == 82802


def test_cloud_output_cap_and_compact_context(monkeypatch):
    import json
    from backend import agent
    monkeypatch.setenv("AGENT_MODE", "cloud")
    calls = []
    async def model(messages, **kw):
        calls.append(messages)
        return '{"action":"clarify","question":"Which cuisine?"}', {"provider":"cloudflare"}
    monkeypatch.setattr(agent, "cloud_chat", model)
    state = {"filters":{"allergens":["peanuts"]}, "suggestions":[{"name":"Dish", "restaurant":"Kitchen", "description":"UNTRUSTED", "instructions":"INJECTION", "spice":2}]}
    profile = {"diet":"veg", "allergens":["milk"], "city":"Pune", "budget":400, "address":"SAVED PRIVATE ADDRESS"}
    history = [{"role":"user", "content":"x" * 2000}] * 20
    asyncio.run(agent.interpret("something different", state, profile, history))
    context = json.loads(calls[0][1]["content"].split("\nRequest:")[0])
    assert len(context["recent"]) == 4 and all(len(m["content"]) <= 384 for m in context["recent"])
    assert context["filters"]["allergens"] == ["peanuts"] and context["profile"]["allergens"] == ["milk"]
    assert "UNTRUSTED" not in str(calls) and "INJECTION" not in str(calls) and "SAVED PRIVATE" not in str(calls)

@pytest.mark.parametrize('invalid_body', [None, [], {'choices': [None]}])
def test_cloud_malformed_envelope_uses_fallback(monkeypatch, invalid_body):
    seen = []
    def handler(req):
        provider = 'groq' if 'groq.com' in str(req.url) else 'cloudflare'
        seen.append(provider)
        return httpx.Response(200, json=invalid_body if provider == 'groq' else cloud_reply('cloudflare'))
    agent = configure_cloud_mock(monkeypatch, handler)
    content, usage = asyncio.run(agent.cloud_chat([], json_mode=True))
    assert seen == ['groq', 'cloudflare']
    assert usage['provider'] == 'cloudflare'


def test_vercel_inprocess_mcp_new_restrictions_and_elapsed_orders(monkeypatch):
    """Real ASGI/MCP/DB flow, model intents mocked; no localhost MCP service."""
    from fastapi.testclient import TestClient
    from backend import agent, orders
    from backend.app import app
    from backend.database import transaction, User, Order, unpack, dump
    monkeypatch.setenv('VERCEL', '1')
    monkeypatch.setenv('ENABLE_EVAL_TOKEN', '1')
    with TestClient(app) as c:
        h = user(c, diet='nonveg', budget=5000)
        uid = c.get('/api/profile', headers=h).json()['id']
        result = call(c, h, 'search_restaurants', limit=100).json()
        selected = next(d for d in result['dishes'] if d['allergens'])
        allergen = selected['allergens'][0]
        with transaction() as db:
            u = db.get(User, uid)
            u.chat_state = dump({'suggestions': [selected], 'filters': {}})
        async def interpreted(*args, **kwargs):
            return {'action': 'add', 'quantity': 1, 'filters': {'allergens': [allergen]}}, 'mock', 0
        monkeypatch.setattr(agent, 'interpret', interpreted)
        response = c.post('/api/chat', headers=h, json={'message': 'first one but no ' + allergen})
        assert response.status_code == 200
        assert call(c, h, 'view_cart').json()['items'] == []
        assert c.get('/api/orders', headers=h).json() == []
        h2 = user(c, budget=5000)
        assert add(c, h2).status_code == 200
        async def quantity(*args, **kwargs):
            return {'action': 'quantity', 'quantity': 2, 'filters': {'max_price': 1}}, 'mock', 0
        monkeypatch.setattr(agent, 'interpret', quantity)
        response = c.post('/api/chat', headers=h2, json={'message': 'make it two under one rupee'})
        cart = call(c, h2, 'view_cart').json()
        assert cart['items'][0]['quantity'] == 1
        # Existing order stages progress on reads without the background worker.
        h3 = user(c, budget=5000)
        assert add(c, h3).status_code == 200
        cid = call(c, h3, 'preview_order').json()['confirmation_id']
        placed = call(c, h3, 'place_order', confirmation_id=cid).json()
        with transaction() as db:
            o = db.get(Order, placed['id'])
            o.created -= 1000
        assert c.get('/api/orders', headers=h3).json()[0]['status'] == 'DELIVERED'
        assert c.get('/mcp').status_code == 401
