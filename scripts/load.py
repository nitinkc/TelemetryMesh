#!/usr/bin/env python3
"""TelemetryMesh traffic driver.

Examples:
    uv run scripts/load.py                          # 5 rps for 30s, clean traffic
    uv run scripts/load.py --fail-rate 0.5          # half of all checkouts fail
    uv run scripts/load.py --delay-ms 2500          # inject 2.5s inventory latency
    uv run scripts/load.py --rps 20 --duration 120  # heavier, longer run
"""

import argparse
import asyncio
import random
import time

import httpx

CUSTOMERS = ["u-alice", "u-bob", "u-carol", "u-dave", "u-erin", "u-fred"]
SKUS = ["SKU-1", "SKU-2", "SKU-3", "SKU-42"]
TIERS = ["standard", "standard", "gold", "platinum"]


def parse_args():
    p = argparse.ArgumentParser(description="TelemetryMesh load generator")
    p.add_argument("--url", default="http://mesh.localtest.me:8080")
    p.add_argument("--rps", type=float, default=5.0)
    p.add_argument("--duration", type=float, default=30.0)
    p.add_argument("--fail-rate", type=float, default=0.0,
                   help="fraction of requests sent with fail=true")
    p.add_argument("--delay-ms", type=int, default=0,
                   help="inventory delay param added to every request")
    return p.parse_args()


async def one_request(client, url, args):
    params = {}
    if args.delay_ms:
        params["delay"] = args.delay_ms
    if random.random() < args.fail_rate:
        params["fail"] = "true"
    body = {
        "customer_id": random.choice(CUSTOMERS),
        "sku": random.choice(SKUS),
        "qty": random.randint(1, 5),
        "tier": random.choice(TIERS),
        "amount": round(random.uniform(9.99, 499.99), 2),
    }
    started = time.perf_counter()
    try:
        resp = await client.post(f"{url}/checkout", json=body, params=params)
        return {
            "status": resp.status_code,
            "elapsed": time.perf_counter() - started,
            "trace_id": resp.headers.get("x-trace-id"),
        }
    except Exception as exc:  # noqa: BLE001 - report, don't crash the run
        return {"status": f"ERR:{type(exc).__name__}",
                "elapsed": time.perf_counter() - started, "trace_id": None}


async def main():
    args = parse_args()
    results = []
    trace_ids = []
    interval = 1.0 / args.rps
    deadline = time.monotonic() + args.duration

    async with httpx.AsyncClient(timeout=60.0) as client:
        while time.monotonic() < deadline:
            task = asyncio.create_task(one_request(client, args.url, args))
            task.add_done_callback(
                lambda t: results.append(t.result()) if not t.cancelled() else None
            )
            await asyncio.sleep(interval)
        # drain in-flight
        pending = [t for t in asyncio.all_tasks() if t is not asyncio.current_task()]
        if pending:
            await asyncio.gather(*pending, return_exceptions=True)

    ok = [r for r in results if r["status"] == 200]
    bad = [r for r in results if r["status"] != 200]
    lat = sorted(r["elapsed"] for r in ok) or [0.0]

    def pct(p):
        return lat[min(len(lat) - 1, int(len(lat) * p))]

    print(f"\nsent={len(results)}  ok={len(ok)}  errors={len(bad)}")
    print(f"latency p50={pct(.5):.3f}s  p90={pct(.9):.3f}s  p99={pct(.99):.3f}s")
    if bad:
        from collections import Counter
        print("error breakdown:", dict(Counter(r["status"] for r in bad)))
    trace_ids = [r["trace_id"] for r in results if r["trace_id"]]
    for tid in trace_ids[:5]:
        print("trace:", tid)


if __name__ == "__main__":
    asyncio.run(main())
