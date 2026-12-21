import requests

from app import create_app


class Reply:
    def __init__(self, body, status_code=200):
        self.body, self.status_code = body, status_code

    def json(self):
        return self.body

    def raise_for_status(self):
        pass


class FakeBackend:
    def __init__(self, down=False, order_reply=None):
        self.down = down
        self.order_reply = order_reply or Reply({"id": 7, "total": 900}, 201)

    def get(self, url, **kwargs):
        if self.down:
            raise requests.ConnectionError()
        if url.endswith("/products"):
            return Reply([{"id": 1, "name": "Tasbih", "price": 450, "stock": 9}])
        return Reply([])

    def post(self, url, **kwargs):
        if self.down:
            raise requests.ConnectionError()
        return self.order_reply


def client_for(backend):
    return create_app(http=backend).test_client()


def test_home_page_shows_products():
    reply = client_for(FakeBackend()).get("/")
    assert reply.status_code == 200
    assert b"Tasbih" in reply.data


def test_home_page_reports_backend_outage():
    assert client_for(FakeBackend(down=True)).get("/").status_code == 503


def test_successful_order_redirects_with_message():
    reply = client_for(FakeBackend()).post("/order", data={"product_id": "1", "quantity": "2"})
    assert reply.status_code == 302
    assert "Order+%237" in reply.location


def test_missing_quantity_shows_error():
    reply = client_for(FakeBackend()).post("/order", data={"product_id": "1"})
    assert "error=" in reply.location


def test_backend_error_message_is_shown():
    backend = FakeBackend(order_reply=Reply({"error": "not enough stock"}, 409))
    reply = client_for(backend).post("/order", data={"product_id": "1", "quantity": "2"})
    assert "not+enough+stock" in reply.location


def test_health_and_version():
    client = client_for(FakeBackend())
    assert client.get("/healthz").status_code == 200
    assert "version" in client.get("/version").get_json()
