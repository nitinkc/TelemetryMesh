"""Optional Locust equivalent of load.py.

    uv run locust -f scripts/locustfile.py --host http://mesh.localtest.me:8080

Then open http://localhost:8089 and ramp users from the web UI.
"""

import random

from locust import HttpUser, between, task

CUSTOMERS = ["u-alice", "u-bob", "u-carol", "u-dave"]
SKUS = ["SKU-1", "SKU-2", "SKU-3"]


def _body():
    return {
        "customer_id": random.choice(CUSTOMERS),
        "sku": random.choice(SKUS),
        "qty": random.randint(1, 5),
        "amount": round(random.uniform(9.99, 299.99), 2),
    }


class CheckoutUser(HttpUser):
    wait_time = between(0.2, 1.0)

    @task(8)
    def normal_checkout(self):
        self.client.post("/checkout", json=_body())

    @task(1)
    def slow_checkout(self):
        self.client.post("/checkout", json=_body(), params={"delay": 2500})

    @task(1)
    def failing_checkout(self):
        self.client.post("/checkout", json=_body(), params={"fail": "true"})
