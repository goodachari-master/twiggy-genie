"""Local database, normalized catalogue and transaction-locked aggregates."""

import os, json, secrets, time
from pathlib import Path
from contextlib import contextmanager
from dotenv import load_dotenv
from sqlalchemy import (
    create_engine,
    Column,
    String,
    Text,
    Integer,
    Float,
    select,
    inspect,
    delete,
)
from sqlalchemy.orm import DeclarativeBase, Session
from sqlalchemy.engine import URL as ConnectionURL
from .schemas import CatalogueDish, CatalogueRestaurant

ROOT = Path(__file__).resolve().parents[1]
load_dotenv(ROOT / ".env")
# Credentials remain server-side. TiDB settings are separate from native MySQL.
DATABASE_PROVIDER = os.getenv("DATABASE_PROVIDER", "mysql").lower()
MYSQL_HOST = os.getenv("MYSQL_HOST", "127.0.0.1")
MYSQL_PORT = int(os.getenv("MYSQL_PORT", "3306"))
MYSQL_USER = os.getenv("MYSQL_USER", "twiggy")
MYSQL_PASSWORD = os.getenv("MYSQL_PASSWORD", "")
MYSQL_DATABASE = os.getenv("MYSQL_DATABASE", "twiggy_genie")


def connection_settings():
    if DATABASE_PROVIDER == "tidb":
        import ssl, certifi
        required = ("TIDB_HOST", "TIDB_USER", "TIDB_PASSWORD", "TIDB_DATABASE")
        missing = [key for key in required if not os.getenv(key)]
        if missing:
            raise RuntimeError("Set these values in private .env: " + ", ".join(missing))
        context = ssl.create_default_context(cafile=os.getenv("TIDB_CA_CERT") or certifi.where())
        context.check_hostname = True
        context.verify_mode = ssl.CERT_REQUIRED
        url = ConnectionURL.create("mysql+pymysql", username=os.environ["TIDB_USER"],
                                   password=os.environ["TIDB_PASSWORD"], host=os.environ["TIDB_HOST"],
                                   port=int(os.getenv("TIDB_PORT", "4000")), database=os.environ["TIDB_DATABASE"])
        return url.render_as_string(hide_password=False), {"connect_timeout": 10, "read_timeout": 30, "write_timeout": 30, "ssl": context,
                   "init_command": "SET SESSION tidb_txn_mode='pessimistic'"}
    if DATABASE_PROVIDER != "mysql":
        raise RuntimeError("DATABASE_PROVIDER must be tidb or mysql.")
    url = os.getenv("TWIGGY_DATABASE_URL") or ConnectionURL.create(
        "mysql+pymysql", username=MYSQL_USER, password=MYSQL_PASSWORD,
        host=MYSQL_HOST, port=MYSQL_PORT, database=MYSQL_DATABASE).render_as_string(hide_password=False)
    return url, {"check_same_thread": False} if url.startswith("sqlite") else {"connect_timeout": 5}


URL, CONNECT_ARGS = connection_settings()
engine = create_engine(URL, pool_pre_ping=True, pool_recycle=300, pool_size=2, max_overflow=1, pool_timeout=10, connect_args=CONNECT_ARGS)


class Base(DeclarativeBase):
    pass


class User(Base):
    __tablename__ = "users"
    id = Column(String(40), primary_key=True)
    email = Column(String(200), unique=True, nullable=True)
    password = Column(Text)
    profile = Column(Text, nullable=False)
    conversation = Column(Text, default="[]")
    chat_state = Column(Text, default="{}")


class Token(Base):
    __tablename__ = "tokens"
    id = Column(String(64), primary_key=True)
    user_id = Column(String(40), index=True)
    expires = Column(Float(53))


class Restaurant(Base):
    __tablename__ = "restaurants"
    id = Column(String(40), primary_key=True)
    city = Column(String(80), index=True)
    data = Column(Text)


class Dish(Base):
    __tablename__ = "dishes"
    id = Column(String(40), primary_key=True)
    restaurant_id = Column(String(40), index=True)
    data = Column(Text)


class Cart(Base):
    __tablename__ = "carts"
    id = Column(String(40), primary_key=True)
    owner_id = Column(String(40), index=True)
    version = Column(Integer, default=0)
    data = Column(Text, default="{}")


class Confirmation(Base):
    __tablename__ = "confirmations"
    id = Column(String(64), primary_key=True)
    user_id = Column(String(40), index=True)
    cart_id = Column(String(40))
    version = Column(Integer)
    expires = Column(Float(53))
    quote = Column(Text)
    acknowledged = Column(Integer, default=0)
    order_id = Column(String(40), nullable=True)


class Order(Base):
    __tablename__ = "orders"
    id = Column(String(40), primary_key=True)
    user_id = Column(String(40), index=True)
    status = Column(String(32))
    created = Column(Float(53))
    data = Column(Text)


class Group(Base):
    __tablename__ = "groups"
    id = Column(String(40), primary_key=True)
    owner_id = Column(String(40))
    invite = Column(String(64), unique=True)
    expires = Column(Float(53))
    members = Column(Text)
    name = Column(String(80))


def identifier():
    return secrets.token_hex(16)


def dump(obj):
    return json.dumps(obj, ensure_ascii=False)


def unpack(row, field="data"):
    return json.loads(getattr(row, field))


@contextmanager
def transaction():
    with Session(engine, expire_on_commit=False) as db:
        with db.begin():
            yield db


def lock(db, model, key):
    return db.scalar(select(model).where(model.id == key).with_for_update())


def initialize(replace_catalogue=False, read_only=False):
    inspector = inspect(engine)
    if inspector.has_table("users") and "conversation" not in {
        c["name"] for c in inspector.get_columns("users")
    }:
        raise RuntimeError(
            "This database belongs to the earlier development ZIP. Set MYSQL_DATABASE to a NEW database in backend/database.py, then rerun setup.py. Existing data is preserved."
        )
    if not read_only:
        Base.metadata.create_all(engine)
    elif not inspector.has_table("dishes"):
        raise RuntimeError("TiDB is not initialized. Run the one-time database seed command in VERCEL_SETUP.md before deploying.")
    source = json.loads((ROOT / "data/catalogue.json").read_text())
    restaurants = [CatalogueRestaurant.model_validate(r) for r in source["restaurants"]]
    dishes = [CatalogueDish.model_validate(d) for d in source["dishes"]]
    ids = {r.id for r in restaurants}
    if len(ids) != len(restaurants) or len({d.id for d in dishes}) != len(dishes):
        raise ValueError("Duplicate catalogue IDs")
    if any(d.restaurant_id not in ids for d in dishes):
        raise ValueError("Dish has unknown restaurant")
    with transaction() as db:
        existing = set(db.scalars(select(Restaurant.id)).all())
        existing_dishes = set(db.scalars(select(Dish.id)).all())
        if existing and not replace_catalogue and (existing != ids or existing_dishes != {d.id for d in dishes}):
            raise RuntimeError("The database contains a different catalogue. Run python3 setup.py --import-catalogue to back it up and import the supplied dataset. Accounts and orders are preserved; carts/previews are reset.")
        if read_only and (existing != ids or existing_dishes != {d.id for d in dishes}):
            raise RuntimeError("TiDB catalogue is missing or different. Seed the supplied catalogue before deployment; production startup never overwrites it.")
        if replace_catalogue:
            db.execute(delete(Confirmation))
            for cart in db.scalars(select(Cart).with_for_update()).all():
                cart.data = dump({"items": {}})
                cart.version += 1
            for user in db.scalars(select(User).with_for_update()).all():
                user.chat_state = "{}"
            db.execute(delete(Dish))
            db.execute(delete(Restaurant))
        if not db.scalar(select(Restaurant.id).limit(1)):
            db.add_all(
                [
                    Restaurant(id=r.id, city=r.city, data=r.model_dump_json())
                    for r in restaurants
                ]
            )
            db.add_all(
                [
                    Dish(
                        id=d.id, restaurant_id=d.restaurant_id, data=d.model_dump_json()
                    )
                    for d in dishes
                ]
            )
    return {
        "restaurants": len(restaurants),
        "dishes": len(dishes),
        "source": source.get("source", "custom"),
        "cities": sorted({r.city for r in restaurants}),
        "cuisines": sorted({r.cuisine for r in restaurants}),
    }
