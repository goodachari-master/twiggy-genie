"""Official MCP SDK transport and tools; shared by Genie and external clients."""

import os
from contextvars import ContextVar
from mcp.server.fastmcp import FastMCP
from mcp.server.fastmcp.server import Settings
from mcp.server.transport_security import TransportSecuritySettings
from .schemas import *
from . import commerce, orders

identity = ContextVar("twiggy_identity", default=None)
# Resolve the SDK's forward reference after FastMCP has been imported, before
# BaseSettings reads environment values (notably under Python 3.13).
Settings.model_rebuild()
hosts = ["127.0.0.1:*", "localhost:*"] + [
    h.strip() for h in os.getenv("PUBLIC_HOSTS", "").split(",") if h.strip()
]
# Vercel supplies these hostnames; never trust an arbitrary incoming Host.
for variable in ("VERCEL_URL", "VERCEL_PROJECT_PRODUCTION_URL"):
    host = os.getenv(variable, "").strip()
    if host and host not in hosts:
        hosts.append(host)
mcp = FastMCP(
    "Twiggy",
    stateless_http=True,
    json_response=True,
    streamable_http_path="/mcp",
    transport_security=TransportSecuritySettings(
        allowed_hosts=hosts,
        allowed_origins=["http://127.0.0.1:*", "http://localhost:*"]
        + ["https://" + h for h in hosts[2:]],
    ),
)


def result(fn, *args, **kwargs):
    try:
        commerce.require(identity.get(), "AUTH", "Authentication required.")
        return ToolResult(data=fn(identity.get(), *args, **kwargs))
    except commerce.RuleError as e:
        return ToolResult(ok=False, code=e.code, message=str(e))


@mcp.tool()
def search_restaurants(
    query: str = "",
    cuisine: str = "",
    city: str | None = None,
    diet: Diet | None = None,
    allergens: list[str] = [],
    max_price: float | None = None,
    max_eta: int | None = None,
    min_rating: float = 0,
    min_spice: int = 0,
    max_spice: int = 5,
    sort: Literal["recommended", "price", "eta", "rating"] = "recommended",
    limit: int = 24,
    offset: int = 0,
) -> ToolResult:
    """Discover safe open restaurants through matching dishes. max_price is rupees including delivery; ETA is estimated minutes. Profile restrictions always apply."""
    return result(commerce.search, Search(**locals()))


@mcp.tool()
def get_menu(restaurant_id: str, limit: int = 100, offset: int = 0, filters: Search | None = None) -> ToolResult:
    """Get eligible dishes at one restaurant, with prices, allergens and estimates."""
    selection = Search.model_validate({**(filters.model_dump() if filters else {}), "limit": limit, "offset": offset})
    return result(commerce.search, selection, restaurant_id)


@mcp.tool()
def add_to_cart(
    dish_id: str,
    quantity: int = 1,
    replace_dish_id: str | None = None,
    expected_version: int | None = None,
    group_id: str | None = None,
) -> ToolResult:
    """Set ABSOLUTE quantity, 0 removes. replace_dish_id swaps atomically. Safety rules run in code."""
    return result(commerce.edit_cart, CartEdit(**locals()))


@mcp.tool()
def view_cart(group_id: str | None = None) -> ToolResult:
    """Get authoritative cart, fee-inclusive total and version."""
    return result(commerce.view_cart, group_id)


@mcp.tool()
def set_delivery_address(
    address: str, latitude: float | None = None, longitude: float | None = None
) -> ToolResult:
    """Save a delivery address explicitly supplied by the user. Required before preview if their profile lacks one."""
    return result(commerce.delivery_address, address, latitude, longitude)


@mcp.tool()
def set_order_constraints(
    max_price: float | None = None,
    max_eta: int | None = None,
    diet: Diet | None = None,
    allergens: list[str] = [],
    min_spice: int = 0,
    max_spice: int = 5,
) -> ToolResult:
    """Bind explicit order constraints to cart. Never relax constraints without asking."""
    return result(commerce.constraints, Search(**locals()))


@mcp.tool()
def reset_order_preferences(expected_version: int) -> ToolResult:
    """Only after explicit human confirmation: reset conversational preferences, never profile safety restrictions."""
    return result(commerce.reset_constraints, expected_version)


@mcp.tool()
def start_new_cart(dish_id: str, expected_version: int) -> ToolResult:
    """Only after human chooses Start new cart. Atomically replace personal cart with one dish; preserve constraints."""
    return result(commerce.start_new_cart, dish_id, expected_version)


@mcp.tool()
def swap_milder(old_id: str, new_id: str, expected_version: int) -> ToolResult:
    """After explicit less-spicy request: atomic same-restaurant swap, only spice preferences are relaxed."""
    return result(commerce.milder_swap, old_id, new_id, expected_version)


@mcp.tool()
def preview_order(group_id: str | None = None) -> ToolResult:
    """Create an expiring preview. Show it to the human and wait for explicit approval before placing."""
    return result(orders.preview, group_id)


@mcp.tool()
def acknowledge_high_value(confirmation_id: str) -> ToolResult:
    """Only after a separate explicit human acknowledgement of an order above ₹2,000."""
    return result(orders.acknowledge, confirmation_id)


@mcp.tool()
def place_order(confirmation_id: str) -> ToolResult:
    """Place only after human confirms the current preview. Invalid/expired confirmations fail."""
    return result(orders.place, confirmation_id)


@mcp.tool()
def track_order(order_id: str) -> ToolResult:
    """Track an order belonging to the authenticated user."""
    return result(orders.track, order_id)


@mcp.tool()
def cancel_order(order_id: str) -> ToolResult:
    """Cancel a PLACED or ACCEPTED order belonging to the user."""
    return result(orders.track, order_id, True)
