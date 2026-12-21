"""Stepped load: normal -> high -> peak -> normal."""
import os
import random

from locust import HttpUser, LoadTestShape, between, task


class Shopper(HttpUser):
    wait_time = between(0.5, 1.5)

    def on_start(self):
        # New connection per request, so traffic spreads to newly scaled pods.
        self.client.headers["Connection"] = "close"

    @task(9)
    def browse(self):
        self.client.get("/", name="GET /")

    @task(1)
    def order(self):
        self.client.post("/order", data={"product_id": random.randint(1, 5), "quantity": 1},
                         name="POST /order", allow_redirects=False)


class Steps(LoadTestShape):
    seconds = int(os.getenv("STAGE_SECONDS", "180"))
    users = [20, 60, 120, 20]

    def tick(self):
        stage = int(self.get_run_time() // self.seconds)
        if stage >= len(self.users):
            return None
        return self.users[stage], 10
