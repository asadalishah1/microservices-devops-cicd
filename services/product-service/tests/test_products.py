import pytest

from app import create_app
from db import make_engine


@pytest.fixture
def client():
    return create_app(make_engine("sqlite://")).test_client()


def test_health_and_ready(client):
    assert client.get("/healthz").status_code == 200
    assert client.get("/readyz").status_code == 200


def test_lists_seeded_products(client):
    products = client.get("/products").get_json()
    assert len(products) == 5
    assert products[0]["name"] == "Prayer Mat"


def test_unknown_product_is_404(client):
    assert client.get("/products/999").status_code == 404
    assert client.post("/products/999/reserve", json={"quantity": 1}).status_code == 404


def test_reserve_reduces_stock_and_release_restores_it(client):
    before = client.get("/products/1").get_json()["stock"]
    assert client.post("/products/1/reserve", json={"quantity": 3}).get_json()["stock"] == before - 3
    client.post("/products/1/release", json={"quantity": 3})
    assert client.get("/products/1").get_json()["stock"] == before


@pytest.mark.parametrize("quantity", [0, -1, 101, "2", 1.5, True, None])
def test_reserve_rejects_bad_quantity(client, quantity):
    assert client.post("/products/1/reserve", json={"quantity": quantity}).status_code == 400


def test_cannot_oversell(monkeypatch):
    engine = make_engine("sqlite://")
    client = create_app(engine).test_client()
    with engine.begin() as conn:
        conn.exec_driver_sql("UPDATE products SET stock = 2 WHERE id = 1")
    assert client.post("/products/1/reserve", json={"quantity": 3}).status_code == 409
    assert client.get("/products/1").get_json()["stock"] == 2


def test_metrics_endpoint_counts_requests(client):
    client.get("/products")
    body = client.get("/metrics").get_data(as_text=True)
    assert 'http_requests_total{endpoint="/products"' in body
