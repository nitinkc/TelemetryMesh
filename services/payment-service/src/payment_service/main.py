"""payment-service — simulates a third-party card processor.

Chaos: `?fail=true` on /charge or a persistent rate via /chaos/fail-rate
produces HTTP 500s, ERROR logs with stack traces, and otel.status_code=ERROR
spans.
"""

import asyncio
import logging
import random

import tmesh_telemetry as tm
from fastapi import FastAPI, HTTPException, Query
from pydantic import BaseModel

tm.init_telemetry("payment-service")
log = logging.getLogger("payment_service")

app = FastAPI(title="payment-service")
tm.instrument_app(app)

_state = {"fail_rate": 0.0}


class Charge(BaseModel):
    order_id: str = "?"
    customer_id: str = "anonymous"
    amount: float = 49.99


@app.post("/charge")
async def charge(body: Charge, fail: bool = False):
    rate = 1.0 if fail else _state["fail_rate"]
    if random.random() < rate:
        try:
            raise RuntimeError("card processor timeout (simulated)")
        except RuntimeError:
            log.exception("payment failed for order %s", body.order_id)
            raise HTTPException(
                status_code=500, detail="payment processing failed"
            )

    log.debug("authorizing card for customer %s", body.customer_id)
    await asyncio.sleep(random.uniform(0.02, 0.08))  # processor latency
    log.info("charged order %s amount=%.2f", body.order_id, body.amount)
    return {"status": "authorized", "order_id": body.order_id}


@app.post("/chaos/fail-rate")
async def set_fail_rate(rate: float = Query(..., ge=0.0, le=1.0)):
    _state["fail_rate"] = rate
    log.warning("chaos: fail rate set to %.0f%%", rate * 100)
    return {"fail_rate": rate}


@app.get("/healthz")
async def healthz():
    return {"status": "ok"}


@app.get("/ready")
async def ready():
    return {"status": "ready"}
