"""order-service — orchestrates checkout: payment + inventory in parallel.

3 replicas. Demonstrates the full log hierarchy, dynamic log-level switching,
and a memory-leak chaos endpoint that triggers a real OOMKill.
"""

import asyncio
import logging
import os
import threading
import time
import uuid

import tmesh_telemetry as tm
from fastapi import FastAPI, Query
from fastapi.responses import JSONResponse
from pydantic import BaseModel

tm.init_telemetry("order-service")
log = logging.getLogger("order_service")

app = FastAPI(title="order-service")
tm.instrument_app(app)

PAY_URL = os.getenv("PAYMENT_SERVICE_URL", "http://payment-service:8000")
INV_URL = os.getenv("INVENTORY_SERVICE_URL", "http://inventory-service:8000")

_LEAK: list[bytearray] = []
_leak_started = False


class Checkout(BaseModel):
    customer_id: str = "anonymous"
    sku: str = "SKU-1"
    qty: int = 1
    tier: str = "standard"
    amount: float = 49.99


@app.post("/checkout")
async def checkout(order: Checkout, fail: bool = False, delay: int = 0):
    order_id = uuid.uuid4().hex[:12]
    log.trace("raw payload + headers: %s", order.model_dump())
    log.debug("parsed payload; evaluating customer tier=%s", order.tier)

    downstream = {"order_id": order_id, **order.model_dump()}
    async with tm.http_client() as client:
        pay_resp, inv_resp = await asyncio.gather(
            client.post(
                f"{PAY_URL}/charge",
                json=downstream,
                params={"fail": str(fail).lower()},
            ),
            client.post(
                f"{INV_URL}/reserve",
                json=downstream,
                params={"delay": delay},
            ),
            return_exceptions=True,
        )

    if isinstance(pay_resp, Exception) or pay_resp.status_code >= 500:
        detail = getattr(pay_resp, "status_code", str(pay_resp))
        log.error("order %s failed at payment step (%s)", order_id, detail)
        return JSONResponse(
            status_code=502,
            content={"order_id": order_id, "status": "payment_failed"},
        )
    if isinstance(inv_resp, Exception) or inv_resp.status_code >= 500:
        detail = getattr(inv_resp, "status_code", str(inv_resp))
        log.error("order %s failed at inventory step (%s)", order_id, detail)
        return JSONResponse(
            status_code=502,
            content={"order_id": order_id, "status": "inventory_failed"},
        )

    log.info("order %s placed successfully for %s", order_id, order.customer_id)
    return {"order_id": order_id, "status": "confirmed"}


@app.post("/admin/log-level")
async def set_level(level: str = Query(...)):
    numeric = tm.set_log_level(level)
    log.log(numeric, "runtime log level switched to %s", level.upper())
    return {"level": level.upper(), "numeric": numeric}


@app.post("/chaos/leak-memory")
async def leak_memory():
    """Append ~10 MiB chunks to a global list until the kernel OOMKills us."""
    global _leak_started
    if _leak_started:
        return {"status": "already leaking", "leaked_mib": len(_LEAK) * 10}
    _leak_started = True

    def _leak():
        while True:
            _LEAK.append(bytearray(10 * 1024 * 1024))
            if len(_LEAK) % 5 == 0:
                log.warning("memory leak: %d MiB allocated", len(_LEAK) * 10)
            time.sleep(0.05)

    threading.Thread(target=_leak, daemon=True).start()
    return {"status": "leaking", "note": "expect OOMKill (exit 137) at the 256Mi limit"}


@app.get("/healthz")
async def healthz():
    return {"status": "ok"}


@app.get("/ready")
async def ready():
    return {"status": "ready"}
