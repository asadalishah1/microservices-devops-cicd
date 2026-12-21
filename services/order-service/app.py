"""Order service: places orders after reserving stock in the product service."""
import os

import requests
from flask import Flask, jsonify, request
from sqlalchemy import text

from db import init_schema, make_engine
from metrics import init_metrics


def setup_tables(conn):
    id_type = "SERIAL PRIMARY KEY" if conn.dialect.name == "postgresql" else "INTEGER PRIMARY KEY AUTOINCREMENT"
    conn.execute(text(
        f"CREATE TABLE IF NOT EXISTS orders (id {id_type}, product_id INTEGER NOT NULL,"
        "product_name VARCHAR(100) NOT NULL, quantity INTEGER NOT NULL, total INTEGER NOT NULL)"
    ))


def create_app(engine=None, http=requests):
    app = Flask(__name__)
    engine = engine or make_engine()
    init_schema(engine, setup_tables)
    init_metrics(app, "order-service")
    products = os.getenv("PRODUCT_SERVICE_URL", "http://product-service:5001")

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

    @app.get("/orders")
    def list_orders():
        with engine.connect() as conn:
            rows = [dict(r) for r in conn.execute(text(
                "SELECT id, product_id, product_name, quantity, total FROM orders ORDER BY id DESC LIMIT 10"
            )).mappings()]
        return jsonify(rows)

    @app.post("/orders")
    def create_order():
        data = request.get_json(silent=True)
        data = data if isinstance(data, dict) else {}
        product_id, quantity = data.get("product_id"), data.get("quantity")
        if type(product_id) is not int or type(quantity) is not int or not 0 < quantity <= 100:
            return jsonify(error="product_id and a quantity from 1 to 100 are required"), 400

        try:
            reply = http.post(f"{products}/products/{product_id}/reserve",
                              json={"quantity": quantity}, timeout=5)
        except requests.RequestException:
            return jsonify(error="product service unavailable"), 503
        if reply.status_code != 200:
            status = reply.status_code if reply.status_code in (400, 404, 409) else 502
            return jsonify(error=reply.json().get("error", "could not reserve stock")), status

        product = reply.json()
        order = {"product_id": product_id, "product_name": product["name"],
                 "quantity": quantity, "total": product["price"] * quantity}
        try:
            with engine.begin() as conn:
                order["id"] = conn.execute(text(
                    "INSERT INTO orders (product_id, product_name, quantity, total) "
                    "VALUES (:product_id, :product_name, :quantity, :total) RETURNING id"), order).scalar_one()
        except Exception:
            # Give the stock back so a failed order does not lose items.
            http.post(f"{products}/products/{product_id}/release", json={"quantity": quantity}, timeout=5)
            raise
        return jsonify(order), 201

    return app
