"""Transactional confirmations, safe retries, simulator and order ownership."""

import asyncio, os, time
from sqlalchemy import select
from .database import *
from .commerce import require, cart_access, quote

STAGES = ["PLACED", "ACCEPTED", "PREPARING", "OUT_FOR_DELIVERY", "DELIVERED"]


def preview(uid, group_id=None):
    with transaction() as db:
        c = cart_access(db, uid, group_id)
        require(c.owner_id == uid, "OWNER", "Only the group owner can check out.")
        q = quote(db, c)
        require(q["items"], "EMPTY", "Your cart is empty.")
        require(
            q["address"].strip(), "ADDRESS", "Add a delivery address in Profile first."
        )
        cid = identifier()
        expires = time.time() + 300
        db.add(
            Confirmation(
                id=cid,
                user_id=uid,
                cart_id=c.id,
                version=c.version,
                expires=expires,
                quote=dump(q),
            )
        )
        return {
            **q,
            "confirmation_id": cid,
            "expires_at": expires,
            "requires_high_value_ack": q["total_paise"] > 200000,
        }


def acknowledge(uid, cid):
    with transaction() as db:
        cf = lock(db, Confirmation, cid)
        require(
            cf is not None and cf.user_id == uid,
            "CONFIRMATION",
            "Confirmation not found.",
        )
        if cf.order_id:
            return {"acknowledged": True, "order_id": cf.order_id, "total_paise": unpack(cf, "quote")["total_paise"]}
        c = cart_access(db, uid, cf.cart_id if cf.cart_id != uid else None)
        require(
            cf.expires > time.time() and cf.version == c.version,
            "EXPIRED",
            "Preview expired or cart changed. Preview again.",
        )
        cf.acknowledged = 1
        return {"acknowledged": True, "total_paise": unpack(cf, "quote")["total_paise"]}


def place(uid, cid):
    with transaction() as db:
        cf = lock(db, Confirmation, cid)
        require(
            cf is not None and cf.user_id == uid,
            "CONFIRMATION",
            "A valid preview confirmation is required.",
        )
        if cf.order_id:
            return serialize(db.get(Order, cf.order_id))
        c = cart_access(db, uid, cf.cart_id if cf.cart_id != uid else None)
        require(
            cf.expires > time.time() and cf.version == c.version,
            "EXPIRED",
            "Preview expired or cart changed. Preview again.",
        )
        q = quote(db, c)
        require(
            q == unpack(cf, "quote"),
            "QUOTE_CHANGED",
            "Price, address or catalogue changed. Preview again.",
        )
        require(
            q["total_paise"] <= 200000 or cf.acknowledged,
            "HIGH_VALUE",
            "A separate acknowledgement is required above ₹2,000.",
        )
        oid = identifier()
        now = time.time()
        q["events"] = [{"status": "PLACED", "at": now}]
        order = Order(id=oid, user_id=uid, status="PLACED", created=now, data=dump(q))
        db.add(order)
        cf.order_id = oid
        c.data = dump({"items": {}, "constraints": {}})
        c.version += 1
        return serialize(order)


def serialize(o):
    return {"id": o.id, "status": o.status, "created_at": o.created, **unpack(o)}


def track(uid, oid, cancel=False):
    with transaction() as db:
        o = lock(db, Order, oid)
        require(o is not None and o.user_id == uid, "NOT_FOUND", "Order not found.")
        advance(o)
        if cancel:
            require(
                o.status in ["PLACED", "ACCEPTED"],
                "CANCEL_WINDOW",
                "This order can no longer be cancelled.",
            )
            data = unpack(o)
            o.status = "CANCELLED"
            data["events"].append({"status": o.status, "at": time.time()})
            o.data = dump(data)
        return serialize(o)


def advance(o):
    if o.status in ["CANCELLED", "DELIVERED"]:
        return
    step = max(1, float(os.getenv("SIMULATOR_STEP_SECONDS", "25")))
    index = min(4, int((time.time() - o.created) / step))
    data = unpack(o)
    old = STAGES.index(o.status)
    for n in range(old + 1, index + 1):
        data["events"].append({"status": STAGES[n], "at": o.created + n * step})
    o.status = STAGES[max(old, index)]
    o.data = dump(data)


def list_orders(uid):
    with transaction() as db:
        rows = db.scalars(
            select(Order)
            .where(Order.user_id == uid)
            .order_by(Order.created.desc())
            .limit(30)
            .with_for_update()
        ).all()
        # Elapsed-time simulator works even when no server process stays awake.
        for o in rows:
            advance(o)
        return [serialize(o) for o in rows]


async def simulator():
    while True:
        await asyncio.sleep(2)

        def tick():
            with transaction() as db:
                for o in db.scalars(
                    select(Order)
                    .where(Order.status.notin_(["DELIVERED", "CANCELLED"]))
                    .with_for_update()
                ).all():
                    advance(o)

        await asyncio.to_thread(tick)
