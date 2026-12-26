"""All catalogue, diet, allergen, cart and budget decisions live here."""

import math, json
from datetime import datetime
from zoneinfo import ZoneInfo
from sqlalchemy import select
from .database import *
from .schemas import Search, CartEdit, allergens


class RuleError(Exception):
    def __init__(self, code, message):
        self.code = code
        super().__init__(message)


def require(condition, code, message):
    if not condition:
        raise RuleError(code, message)


DIETS = {
    "veg": {"veg", "jain"},
    "jain": {"jain"},
    "eggetarian": {"veg", "jain", "eggetarian"},
    "nonveg": {"veg", "jain", "eggetarian", "nonveg"},
}


def meets_diet(d, diet):
    return d["diet"] in DIETS.get(diet, set())


def user_profile(db, uid):
    u = db.get(User, uid)
    require(u is not None, "AUTH", "Sign in first.")
    return unpack(u, "profile")


def safe(d, p):
    require(
        meets_diet(d, p["diet"]),
        "DIET",
        "This dish does not meet your dietary preferences.",
    )
    require(
        d["allergens"] is not None,
        "UNKNOWN_ALLERGENS",
        "Allergen information is missing for this dish.",
    )
    require(
        not set(allergens(d["allergens"])) & set(allergens(p["allergens"])),
        "ALLERGEN",
        "This dish contains one of your restricted allergens.",
    )
    require(d["available"], "UNAVAILABLE", "This dish is unavailable.")


def distance(r, p):
    # Without an address coordinate, use the city's catalogue centroid, explicitly labelled.
    lat = p.get("latitude")
    lon = p.get("longitude")
    if lat is None or lon is None:
        lat, lon = CENTRES.get(p["city"].lower(), (r["latitude"], r["longitude"]))
    a, b = math.radians(lat), math.radians(r["latitude"])
    h = (
        math.sin((b - a) / 2) ** 2
        + math.cos(a)
        * math.cos(b)
        * math.sin(math.radians(r["longitude"] - lon) / 2) ** 2
    )
    return round(6371 * 2 * math.asin(min(1, math.sqrt(h))), 2)


CENTRES = {
    "mysuru": (12.2958, 76.6394),
    "bengaluru": (12.9716, 77.5946),
    "mumbai": (19.076, 72.8777),
    "delhi": (28.6139, 77.209),
    "hyderabad": (17.385, 78.4867),
    "chennai": (13.0827, 80.2707),
    "pune": (18.5204, 73.8567),
}


def dish_view(d, r, p):
    km = distance(r, p)
    return {
        **d,
        "restaurant": r["name"],
        "city": r["city"],
        "cuisine": r["cuisine"],
        "rating": r["rating"],
        "dish_rating": d.get("rating"),
        "open_hours": r.get("open_hours", ""),
        "price_band": r.get("price_band", 1),
        "open": r["open"],
        "delivery_fee_paise": r["delivery_fee_paise"],
        "distance_km": km,
        "eta_minutes": d["prep_minutes"] + math.ceil(km * 3),
        "estimated_total_paise": d["price_paise"] + r["delivery_fee_paise"],
        "location_basis": "address" if p.get("latitude") is not None else "city centre",
    }


def search(uid, filters: Search, restaurant_id=None, guest_profile=None):
    with transaction() as db:
        p = guest_profile if guest_profile is not None else user_profile(db, uid)
        out = []
        require(
            not filters.city or filters.city.lower() == p["city"].lower(),
            "CITY",
            "Change your delivery city in Profile first.",
        )
        extra = set(allergens(filters.allergens))
        budget = min(p["budget"], filters.max_price or p["budget"])
        for dr, rr in db.execute(
            select(Dish, Restaurant).join(
                Restaurant, Dish.restaurant_id == Restaurant.id
            )
        ):
            d, r = unpack(dr), unpack(rr)
            if r["city"].lower() != p["city"].lower() or not r["open"]:
                continue
            if restaurant_id and r["id"] != restaurant_id:
                continue
            try:
                safe(d, p)
            except RuleError:
                continue
            if extra & set(d["allergens"]):
                continue
            if filters.diet and not meets_diet(d, filters.diet):
                continue
            if filters.query and not any(
                all(word in field.lower() for word in filters.query.lower().split())
                for field in (d["name"], r["name"], r["cuisine"], d["category"])
            ):
                continue
            if filters.cuisine and filters.cuisine.lower() != r["cuisine"].lower():
                continue
            v = dish_view(d, r, p)
            if (
                v["estimated_total_paise"] > round(budget * 100)
                or r["rating"] < filters.min_rating
            ):
                continue
            if filters.max_eta and v["eta_minutes"] > filters.max_eta:
                continue
            if not filters.min_spice <= d["spice"] <= filters.max_spice:
                continue
            out.append(v)
        hour = datetime.now(ZoneInfo("Asia/Kolkata")).hour
        preferred = (
            "Breakfast" if hour < 11 else "Snacks" if 16 <= hour < 19 else "Meals"
        )
        key = {
            "price": lambda x: x["estimated_total_paise"],
            "eta": lambda x: x["eta_minutes"],
            "rating": lambda x: -x["rating"],
            "recommended": lambda x: (
                x["category"] != preferred,
                -x["rating"],
                x["estimated_total_paise"],
            ),
        }[filters.sort]
        out.sort(key=key)
        restaurants = {}
        for dish in out:
            rid = dish["restaurant_id"]
            if rid not in restaurants:
                restaurants[rid] = {
                    "id": rid, "name": dish["restaurant"], "city": dish["city"],
                    "cuisine": dish["cuisine"], "rating": dish["rating"], "open": dish["open"],
                    "open_hours": dish["open_hours"], "price_band": dish["price_band"],
                    "distance_km": dish["distance_km"], "delivery_fee_paise": dish["delivery_fee_paise"],
                    "min_total_paise": dish["estimated_total_paise"],
                    "min_eta": dish["eta_minutes"], "max_eta": dish["eta_minutes"],
                    "matching_dishes": 0,
                }
            restaurant = restaurants[rid]
            restaurant["matching_dishes"] += 1
            restaurant["min_total_paise"] = min(restaurant["min_total_paise"], dish["estimated_total_paise"])
            restaurant["min_eta"] = min(restaurant["min_eta"], dish["eta_minutes"])
            restaurant["max_eta"] = max(restaurant["max_eta"], dish["eta_minutes"])
        return {
            "restaurants": list(restaurants.values()),
            "restaurant_total": len(restaurants),
            "dishes": out[filters.offset : filters.offset + filters.limit],
            "total": len(out),
            "filters": filters.model_dump(),
        }


def cart_access(db, uid, group_id=None):
    if group_id:
        group = lock(db, Group, group_id)
        require(
            group is not None and uid in unpack(group, "members"),
            "FORBIDDEN",
            "This group is not accessible.",
        )
        cart = lock(db, Cart, group_id)
    else:
        cart = lock(db, Cart, uid)
    require(cart is not None, "CART", "Cart not found.")
    return cart


def quote(db, cart, validate=True):
    data = unpack(cart)
    items = []
    restaurant = None
    profiles = {}
    for key, line in data.get("items", {}).items():
        dr = db.get(Dish, line["dish_id"])
        require(dr is not None, "UNAVAILABLE", "Dish no longer exists.")
        d = unpack(dr)
        r = unpack(db.get(Restaurant, d["restaurant_id"]))
        if validate:
            require(r["open"], "CLOSED", "The restaurant is closed.")
            require(
                restaurant is None or restaurant == r["id"],
                "RESTAURANT",
                "One restaurant per cart.",
            )
        restaurant = r["id"]
        eater = user_profile(db, line["user_id"])
        profiles[line["user_id"]] = eater
        if validate:
            safe(d, eater)
            if line.get("shared"):
                g = db.get(Group, cart.id)
                for member in unpack(g, "members") if g else [cart.owner_id]:
                    safe(d, user_profile(db, member))
        p = user_profile(db, cart.owner_id)
        v = dish_view(d, r, p)
        require(
            not validate or r["city"].lower() == p["city"].lower(),
            "CITY",
            "Restaurant is outside your delivery city.",
        )
        items.append(
            {
                **v,
                **line,
                "key": key,
                "line_total_paise": d["price_paise"] * line["quantity"],
            }
        )
    subtotal = sum(i["line_total_paise"] for i in items)
    fee = items[0]["delivery_fee_paise"] if items else 0
    total = subtotal + fee
    p = user_profile(db, cart.owner_id)
    ceiling = data.get("constraints", {}).get("max_price")
    if validate:
        require(
            total <= round(min(p["budget"], ceiling or p["budget"]) * 100),
            "BUDGET",
            "The payable total exceeds your budget. Revise the budget explicitly in Profile or remove an item.",
        )
        constraints = data.get("constraints", {})
        for i in items:
            require(
                not set(allergens(constraints.get("allergens", [])))
                & set(i["allergens"] or []),
                "ALLERGEN",
                "Dish violates the allergens specified for this order.",
            )
            if constraints.get("diet"):
                require(
                    meets_diet(i, constraints["diet"]),
                    "DIET",
                    "Dish violates this order’s diet.",
                )
            require(
                constraints.get("min_spice", 0)
                <= i["spice"]
                <= constraints.get("max_spice", 5),
                "SPICE",
                "Dish does not match the requested spice level.",
            )
    eta = max([i["eta_minutes"] for i in items] or [0])
    if validate and data.get("constraints", {}).get("max_eta"):
        require(
            eta <= data["constraints"]["max_eta"],
            "ETA",
            "Cart exceeds the requested delivery estimate.",
        )
    totals = {
        m: sum(i["line_total_paise"] for i in items if i["user_id"] == m)
        for m in profiles
    }
    return {
        "cart_id": cart.id,
        "version": cart.version,
        "items": items,
        "subtotal_paise": subtotal,
        "delivery_fee_paise": fee,
        "tax_paise": 0,
        "total_paise": total,
        "eta_minutes": eta,
        "address": p["address"],
        "constraints": data.get("constraints", {}),
        "member_totals": totals,
        "budget_remaining_paise": round(min(p["budget"], ceiling or p["budget"]) * 100) - total,
        "location_basis": "address" if p.get("latitude") is not None else "city centre",
    }


def view_cart(uid, group_id=None):
    with transaction() as db:
        return quote(db, cart_access(db, uid, group_id), False)


def edit_cart(uid, edit: CartEdit):
    with transaction() as db:
        c = cart_access(db, uid, edit.group_id)
        require(
            edit.expected_version is None or c.version == edit.expected_version,
            "STALE_CART",
            "Cart changed. Refresh and try again.",
        )
        data = unpack(c)
        lines = data.setdefault("items", {})
        key = uid + ":" + edit.dish_id
        if edit.replace_dish_id:
            lines.pop(uid + ":" + edit.replace_dish_id, None)
        if edit.quantity:
            lines[key] = {
                "dish_id": edit.dish_id,
                "quantity": edit.quantity,
                "user_id": uid,
                "shared": False,
            }
        else:
            lines.pop(key, None)
        c.data = dump(data)
        result = quote(db, c, validate=edit.quantity > 0)
        c.version += 1
        result["version"] = c.version
        return result


def constraints(uid, filters: Search):
    from .agent import merge_filters
    with transaction() as db:
        c = cart_access(db, uid)
        data = unpack(c)
        previous = data.get("constraints", {})
        incoming = {k: v for k, v in filters.model_dump(exclude_unset=True).items()
                    if k in ("max_price", "max_eta", "diet", "allergens", "min_spice", "max_spice") and v is not None}
        data["constraints"] = merge_filters(previous, incoming)
        if data["constraints"] != previous:
            c.data = dump(data)
            c.version += 1
        # Constraints may make an existing cart ineligible. Keep it editable;
        # preview/place always validate and reject it.
        return quote(db, c, False)


def reset_constraints(uid, expected_version):
    with transaction() as db:
        c = cart_access(db, uid)
        require(c.version == expected_version, "STALE_CART", "Cart changed. Refresh and try again.")
        data = unpack(c)
        data["constraints"] = {}
        c.data = dump(data)
        c.version += 1
        u = lock(db, User, uid)
        state = unpack(u, "chat_state")
        for key in ("filters", "preview", "suggestions", "high_prompted"):
            state.pop(key, None)
        u.chat_state = dump(state)
        return quote(db, c, False)


def start_new_cart(uid, dish_id, expected_version):
    with transaction() as db:
        c = cart_access(db, uid)
        require(c.version == expected_version, "STALE_CART", "Cart changed. Review it before replacing.")
        data = unpack(c)
        data["items"] = {uid + ":" + dish_id: {"dish_id": dish_id, "quantity": 1, "user_id": uid, "shared": False}}
        c.data = dump(data)
        result = quote(db, c)  # Failure rolls back the entire replacement.
        c.version += 1
        result["version"] = c.version
        return result


def milder_swap(uid, old_id, new_id, expected_version):
    with transaction() as db:
        c = cart_access(db, uid)
        require(c.version == expected_version, "STALE_CART", "Cart changed. Refresh and try again.")
        data = unpack(c)
        key = uid + ":" + old_id
        require(key in data.get("items", {}), "NOT_FOUND", "Choose an item in your own cart.")
        old, new = unpack(db.get(Dish, old_id)), db.get(Dish, new_id)
        require(new is not None, "NOT_FOUND", "Replacement not found.")
        new = unpack(new)
        require(old["restaurant_id"] == new["restaurant_id"] and new["spice"] < old["spice"], "SPICE", "Choose a milder dish at this restaurant.")
        line = data["items"].pop(key)
        line["dish_id"] = new_id
        data["items"][uid + ":" + new_id] = line
        limits = data.setdefault("constraints", {})
        limits["min_spice"] = 0
        limits["max_spice"] = min(limits.get("max_spice", 5), old["spice"] - 1)
        c.data = dump(data)
        result = quote(db, c)
        c.version += 1
        result["version"] = c.version
        return result


def delivery_address(uid, address, latitude=None, longitude=None):
    from .schemas import Profile

    with transaction() as db:
        u = lock(db, User, uid)
        p = unpack(u, "profile")
        p.update(address=address, latitude=latitude, longitude=longitude)
        p = Profile.model_validate(p)
        require(p.address.strip(), "ADDRESS", "Delivery address is required.")
        u.profile = p.model_dump_json()
        c = lock(db, Cart, uid)
        c.version += 1
        for group in db.scalars(select(Group).where(Group.owner_id == uid)).all():
            gc = lock(db, Cart, group.id)
            gc.version += 1
        return {"address": p.address, "latitude": p.latitude, "longitude": p.longitude}
