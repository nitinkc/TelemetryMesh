"""edge-gateway — the lab's front door.

Generates the root W3C trace context when callers don't supply a traceparent,
then forwards checkouts to order-service. Query params (`fail`, `delay`) are
passed through so the load generator can drive chaos through the front door.
"""

import logging
import os

import tmesh_telemetry as tm
from fastapi import FastAPI, Request, Response

tm.init_telemetry("edge-gateway")
log = logging.getLogger("edge_gateway")

app = FastAPI(title="edge-gateway")
tm.instrument_app(app)

ORDER_URL = os.getenv("ORDER_SERVICE_URL", "http://order-service:8000")


@app.post("/checkout")
async def checkout(request: Request):
    body = await request.json()
    params = dict(request.query_params)
    log.info("Forwarding checkout for customer %s", body.get("customer_id", "?"))
    async with tm.http_client() as client:
        upstream = await client.post(
            f"{ORDER_URL}/checkout", json=body, params=params
        )
    return Response(
        content=upstream.content,
        status_code=upstream.status_code,
        media_type="application/json",
    )


@app.get("/healthz")
async def healthz():
    return {"status": "ok"}


@app.get("/ready")
async def ready():
    return {"status": "ready"}
