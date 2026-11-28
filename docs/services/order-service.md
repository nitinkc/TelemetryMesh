# order-service

The orchestrator — and the service where most of the teaching lives.
`services/order-service/src/order_service/main.py`.

**Replicas:** 3 · **Image:** `telemetrymesh/order-service:dev`

## What it does

Accepts a `Checkout` payload, then calls payment and inventory **in parallel**
with `asyncio.gather`:

```python
pay_resp, inv_resp = await asyncio.gather(
    client.post(f"{PAY_URL}/charge", json=downstream,
                params={"fail": str(fail).lower()}),
    client.post(f"{INV_URL}/reserve", json=downstream,
                params={"delay": delay}),
    return_exceptions=True,
)
```

Because both calls are children of the same SERVER span started at ~the same
offset, the Tempo waterfall instantly separates *slow downstream* from
*serial call chain* — the point of
[Runbook B](../runbooks/latency-bottleneck.md).

Failure handling maps downstream 5xx/exceptions to a clean **502**:

- payment failed → `{"status": "payment_failed"}` + `log.error(...)`
- inventory failed → `{"status": "inventory_failed"}` + `log.error(...)`

That means the RED dashboard shows the error on **both** order-service (the
reporting hop) and payment-service (the origin) — see
[Runbook D](../runbooks/error-surge.md).

## The log hierarchy

`checkout` deliberately logs at three levels:

| Level | Line |
|---|---|
| TRACE | `raw payload + headers: …` (custom level 5 — see [Telemetry library](../telemetry-library.md)) |
| DEBUG | `parsed payload; evaluating customer tier=…` |
| INFO | `order … placed successfully for …` |
| ERROR | `order … failed at payment/inventory step` |

Switch levels on a live pod — no restart:

```bash
./scripts/chaos.sh loglevel DEBUG     # all 3 replicas
```

`POST /admin/log-level?level=` calls `tm.set_log_level()`, which flips the
root logger *and* both handlers (stdout JSON + OTLP) in-process.

## Chaos: memory leak → real OOMKill

`POST /chaos/leak-memory` starts a daemon thread appending ~10 MiB to a
global list every 50 ms:

```python
def _leak():
    while True:
        _LEAK.append(bytearray(10 * 1024 * 1024))
        if len(_LEAK) % 5 == 0:
            log.warning("memory leak: %d MiB allocated", len(_LEAK) * 10)
        time.sleep(0.05)
```

The pod hits its 256Mi memory limit in ~1 s and gets OOMKilled (exit 137);
the kubelet restarts it and readiness gates traffic until `/ready` passes.
Walkthrough: [Runbook C](../runbooks/oomkill.md).

## Configuration

| Env var | Default | Purpose |
|---|---|---|
| `PAYMENT_SERVICE_URL` | `http://payment-service:8000` | Downstream |
| `INVENTORY_SERVICE_URL` | `http://inventory-service:8000` | Downstream |
| `OTEL_SERVICE_NAME` | `order-service` | Resource attribute |

## Endpoints

| Endpoint | Purpose |
|---|---|
| `POST /checkout` | Orchestrate the order (`?fail=`, `?delay=` pass through) |
| `POST /admin/log-level?level=` | Runtime log-level switch |
| `POST /chaos/leak-memory` | Trigger the OOMKill demo |
| `GET /healthz` / `GET /ready` | Probes |
