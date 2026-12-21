import pytest
import requests

from app import create_app
from db import make_engine


class Reply:
    def __init__(self, status_code, body):
        self.status_code, self.body = status_code, body

    def json(self):
        return self.body


class FakeProducts:
    """Stands in for the product service."""
    def __init__(self, reply=None, down=False):
        self.reply = reply or Reply(200, {"id": 1, "name": "Tasbih", "price": 450, "stock": 9})
        self.down = down

    def post(self, url, **kwargs):
        if self.down:
            raise requests.ConnectionError()
        return self.reply


def make_client(fake):
    return create_app(make_engine("sqlite://"), http=fake).test_client()


def test_creates_and_lists_order():
    client = make_client(FakeProducts())
    reply = client.post("/orders", json={"product_id": 1, "quantity": 2})
    assert reply.status_code == 201
    assert reply.get_json()["total"] == 900
    assert client.get("/orders").get_json()[0]["product_name"] == "Tasbih"


@pytest.mark.parametrize("payload", [{}, {"product_id": 1}, {"product_id": 1, "quantity": 0},
                                     {"product_id": "1", "quantity": 1}, {"product_id": 1, "quantity": 101}])
def test_rejects_invalid_order(payload):
    assert make_client(FakeProducts()).post("/orders", json=payload).status_code == 400


def test_out_of_stock_is_passed_through():
    client = make_client(FakeProducts(Reply(409, {"error": "not enough stock"})))
    reply = client.post("/orders", json={"product_id": 1, "quantity": 2})
    assert reply.status_code == 409
    assert client.get("/orders").get_json() == []


def test_product_service_down():
    reply = make_client(FakeProducts(down=True)).post("/orders", json={"product_id": 1, "quantity": 1})
    assert reply.status_code == 503


def test_health_and_ready():
    client = make_client(FakeProducts())
    assert client.get("/healthz").status_code == 200
    assert client.get("/readyz").status_code == 200
