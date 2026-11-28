# Traffic & chaos

Two traffic generators (`load.py`, Locust) and one chaos controller
(`chaos.sh`). Chaos comes in two flavors that mean different things —
see [below](#persistent-vs-per-request-chaos).

## `load.py` — the default driver

```bash
uv run scripts/load.py                          # 5 rps for 30s, clean traffic
uv run scripts/load.py --fail-rate 0.5          # half of all checkouts fail
uv run scripts/load.py --delay-ms 2500          # inject 2.5s inventory latency
uv run scripts/load.py --rps 20 --duration 120  # heavier, longer run
```

| Flag | Default | Effect |
|---|---|---|
| `--url` | `http://mesh.localtest.me:8080` | Target base URL — point at a pod port-forward to isolate a replica |
| `--rps` | `5.0` | Requests per second (async, non-blocking) |
| `--duration` | `30.0` | Seconds to generate traffic |
| `--fail-rate` | `0.0` | Fraction of requests sent with `?fail=true` |
| `--delay-ms` | `0` | `?delay=` param added to every request |

Requests are randomized (customer, SKU, qty, tier, amount). Output is a
summary — `sent/ok/errors`, p50/p90/p99 latency, an error-status breakdown,
and the first few `X-Trace-Id`s you can paste into Tempo.

`make traffic` runs `load.py` with defaults against the gateway.

## `locustfile.py` — optional Locust driver

```bash
uv run locust -f scripts/locustfile.py --host http://mesh.localtest.me:8080
# open http://localhost:8089 and ramp users in the web UI
```

Weighted tasks: 8× normal checkout, 1× `?delay=2500`, 1× `?fail=true` —
a realistic mostly-good mix without touching service state.

## `chaos.sh` — the persistent switches

```bash
./scripts/chaos.sh leak              # memory-leak order pod #2 → real OOMKill
./scripts/chaos.sh fail 1.0          # payment: 100% HTTP 500 on ALL replicas
./scripts/chaos.sh latency 2500      # inventory: +2.5s on ALL replicas
./scripts/chaos.sh loglevel DEBUG    # order-service runtime log level
./scripts/chaos.sh reset             # everything back to normal
```

| Command | Default | What it hits |
|---|---|---|
| `leak` | — | `POST /chaos/leak-memory` on the **second** order pod only |
| `fail [rate]` | `1.0` | `POST /chaos/fail-rate?rate=` on **each** payment pod |
| `latency [ms]` | `2500` | `POST /chaos/latency?ms=` on **each** inventory pod |
| `loglevel [LEVEL]` | `DEBUG` | `POST /admin/log-level?level=` on **each** order pod |
| `reset` | — | fail=0, latency=0, loglevel=INFO across all three services |

### Why it port-forwards to every pod

A Kubernetes Service round-robins — POSTing chaos through the Service would
hit a random replica. `chaos.sh` enumerates pods by `app=` label and
`kubectl port-forward`s to each one in turn (ports `18100+`), so the setting
lands on **all** replicas deterministically. `leak` is the deliberate
exception: it targets replica #2 so the other two pods demonstrate
self-healing under load.

## Persistent vs per-request chaos

| | Persistent (`chaos.sh`) | Per-request (`load.py` flags) |
|---|---|---|
| State | Service-side in-memory flag on every pod | Just query params on that request |
| Scope | All traffic until reset | Only the load run |
| Mixes with other traffic | Yes — affects everything | No — only your requests |
| Demo value | "The service is broken" | "30% of *this* load failed" |

They stack: `--fail-rate 0.5 --delay-ms 2500` produces a run where half the
checkouts fail *and* the survivors are slow — good for exercising the RED
dashboard's separation of rate / errors / duration.

## Verify the wiring

```bash
make verify
```

`scripts/verify.sh` POSTs a checkout, captures `X-Trace-Id`, then polls until
it confirms (1) the trace in Tempo spans ≥3 service batches, (2) a correlated
log line in Loki via `{service_name="order-service"} |= "<traceId>"`, and
(3) spanmetrics `calls_total` series in Prometheus. Exit 0 = all three
signals land end-to-end.
