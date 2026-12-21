"""Product service: catalogue and stock."""
import os
import time

from flask import Flask, jsonify, request
from sqlalchemy import text

from db import init_schema, make_engine
from metrics import init_metrics

SEED = [
    ("Prayer Mat", 2500, 500000),
    ("Miswak Pack", 300, 500000),
    ("Tasbih", 450, 500000),
    ("Quran Stand", 1800, 500000),
    ("Attar 12ml", 950, 500000),
]


def setup_tables(conn):
    conn.execute(text(
        "CREATE TABLE IF NOT EXISTS products ("
        "id INTEGER PRIMARY KEY, name VARCHAR(100) NOT NULL,"
        "price INTEGER NOT NULL, stock INTEGER NOT NULL)"
    ))
    if conn.execute(text("SELECT COUNT(*) FROM products")).scalar() == 0:
        conn.execute(
            text("INSERT INTO products (id, name, price, stock) VALUES (:id, :name, :price, :stock)"),
            [{"id": i, "name": n, "price": p, "stock": s} for i, (n, p, s) in enumerate(SEED, 1)],
        )


def parse_quantity(payload):
    quantity = payload.get("quantity") if isinstance(payload, dict) else None
    if type(quantity) is int and 0 < quantity <= 100:
        return quantity
    return None


def create_app(engine=None):
    app = Flask(__name__)
    engine = engine or make_engine()
    init_schema(engine, setup_tables)
    init_metrics(app, "product-service")

    # Optional read cache. 0 = off (baseline). Used for the optimisation experiment.
    cache_ttl = float(os.getenv("CACHE_TTL_SECONDS", "0"))
    cache = {"at": 0.0, "rows": None}

    def fetch_one(conn, product_id):
        row = conn.execute(
            text("SELECT id, name, price, stock FROM products WHERE id = :id"), {"id": product_id}
        ).mappings().first()
        return dict(row) if row else None

    @app.get("/healthz")
    def healthz():
        return jsonify(status="ok", version=os.getenv("APP_VERSION", "dev"))

    @app.get("/readyz")
    def readyz():
        try:
            with engine.connect() as conn:
                conn.execute(text("SELECT 1"))
        except Exception:
            return jsonify(status="database unavailable"), 503
        return jsonify(status="ready")

    @app.get("/products")
    def list_products():
        if cache_ttl and cache["rows"] is not None and time.monotonic() - cache["at"] < cache_ttl:
            return jsonify(cache["rows"])
        with engine.connect() as conn:
            rows = [dict(r) for r in conn.execute(
                text("SELECT id, name, price, stock FROM products ORDER BY id")).mappings()]
        cache.update(at=time.monotonic(), rows=rows)
        return jsonify(rows)

    @app.get("/products/<int:product_id>")
    def get_product(product_id):
        with engine.connect() as conn:
            product = fetch_one(conn, product_id)
        return (jsonify(product), 200) if product else (jsonify(error="product not found"), 404)

    @app.post("/products/<int:product_id>/reserve")
    def reserve(product_id):
        quantity = parse_quantity(request.get_json(silent=True))
        if quantity is None:
            return jsonify(error="quantity must be a whole number from 1 to 100"), 400
        with engine.begin() as conn:
            # Single conditional UPDATE, so two replicas can never oversell.
            changed = conn.execute(
                text("UPDATE products SET stock = stock - :q WHERE id = :id AND stock >= :q"),
                {"q": quantity, "id": product_id},
            ).rowcount
            product = fetch_one(conn, product_id)
        if product is None:
            return jsonify(error="product not found"), 404
        if not changed:
            return jsonify(error="not enough stock"), 409
        cache["rows"] = None
        return jsonify(product)

    @app.post("/products/<int:product_id>/release")
    def release(product_id):
        quantity = parse_quantity(request.get_json(silent=True))
        if quantity is None:
            return jsonify(error="quantity must be a whole number from 1 to 100"), 400
        with engine.begin() as conn:
            conn.execute(text("UPDATE products SET stock = stock + :q WHERE id = :id"),
                         {"q": quantity, "id": product_id})
        cache["rows"] = None
        return jsonify(status="released")

    return app
