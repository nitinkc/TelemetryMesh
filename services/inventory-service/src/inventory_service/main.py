"""inventory-service — SKU availability + reservation.

Chaos: `?delay=<ms>` per-request or a persistent latency via /chaos/latency
simulates a slow SQL lock — it shows up as a fat span on the trace waterfall.
"""

import asyncio
import logging

import tmesh_telemetry as tm
from fastapi import FastAPI, Query
from pydantic import BaseModel

tm.init_telemetry("inventory-service")
log = logging.getLogger("inventory_service")

app = FastAPI(title="inventory-service")
tm.instrument_app(app)

_state = {"delay_ms": 0}


class Reserve(BaseModel):
    order_id: str = "?"
    sku: str = "SKU-1"
    qty: int = 1


@app.post("/reserve")
async def reserve(body: Reserve, delay: int = 0):
    delay_ms = delay or _state["delay_ms"]
    log.debug("acquiring row lock on sku=%s", body.sku)
    if delay_ms > 0:
        log.warning("slow query detected: sleeping %d ms (simulated lock)", delay_ms)
        await asyncio.sleep(delay_ms / 1000)
    log.info("reserved %d x %s for order %s", body.qty, body.sku, body.order_id)
    return {"status": "reserved", "order_id": body.order_id}


@app.post("/chaos/latency")
async def set_latency(ms: int = Query(..., ge=0)):
    _state["delay_ms"] = ms
    log.warning("chaos: injected latency set to %d ms", ms)
    return {"delay_ms": ms}


@app.get("/healthz")
async def healthz():
    return {"status": "ok"}


@app.get("/ready")
async def ready():
    return {"status": "ready"}
