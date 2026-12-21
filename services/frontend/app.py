"""Web frontend: talks to the product and order services."""
import os
import socket

import requests
from flask import Flask, jsonify, redirect, render_template, request, url_for

from metrics import init_metrics


def create_app(http=requests):
    app = Flask(__name__)
    init_metrics(app, "frontend")
    products_url = os.getenv("PRODUCT_SERVICE_URL", "http://product-service:5001")
    orders_url = os.getenv("ORDER_SERVICE_URL", "http://order-service:5002")
    version = os.getenv("APP_VERSION", "dev")

    def fetch(url):
        try:
            reply = http.get(url, timeout=5)
            reply.raise_for_status()
            return reply.json(), True
        except requests.RequestException:
            return [], False

    @app.get("/healthz")
    @app.get("/readyz")
    def healthz():
        return jsonify(status="ok", version=version)

    @app.get("/version")
    def show_version():
        return jsonify(version=version, pod=socket.gethostname())

    @app.get("/")
    def index():
        products, products_ok = fetch(f"{products_url}/products")
        orders, orders_ok = fetch(f"{orders_url}/orders")
        page = render_template(
            "index.html", products=products, orders=orders, version=version, pod=socket.gethostname(),
            message=request.args.get("message"), error=request.args.get("error"),
            degraded=not (products_ok and orders_ok))
        return page, 200 if products_ok else 503

    @app.post("/order")
    def place_order():
        product_id = request.form.get("product_id", type=int)
        quantity = request.form.get("quantity", type=int)
        if product_id is None or quantity is None:
            return redirect(url_for("index", error="Choose a product and a quantity"))
        try:
            reply = http.post(f"{orders_url}/orders",
                              json={"product_id": product_id, "quantity": quantity}, timeout=10)
            body = reply.json()
        except (requests.RequestException, ValueError):
            return redirect(url_for("index", error="Order service unavailable"))
        if reply.status_code == 201:
            return redirect(url_for("index", message=f"Order #{body['id']} placed, total Rs {body['total']}"))
        return redirect(url_for("index", error=body.get("error", "Order failed")))

    return app
