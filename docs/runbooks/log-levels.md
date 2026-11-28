# Runbook A — Log Hierarchy & Runtime Log-Level Switching

**Concepts:** TRACE/DEBUG/INFO/WARN/ERROR levels · structured JSON logs ·
changing verbosity on a live pod without a restart.

## Setup

```bash
make forward                       # Grafana on :3000
uv run scripts/load.py --rps 2 --duration 60 &
```

## Steps

1. **Baseline (INFO):** open Grafana → Explore → Loki →
   `{service_name="order-service"}`
   Expect `INFO` lines like `order … placed successfully`. No DEBUG/TRACE.

2. **Drop to DEBUG on every order pod:**

   ```bash
   ./scripts/chaos.sh loglevel DEBUG
   ```

3. **Re-check Loki** — `DEBUG` lines appear (`parsed payload; evaluating
   customer tier=…`). No pods restarted (`kubectl -n mesh get pods` —
   RESTARTS unchanged).

4. **Go deeper — TRACE:**

   ```bash
   ./scripts/chaos.sh loglevel TRACE
   ```

   `TRACE` lines (level 5) show raw payloads. In Loki they appear with
   `level:"TRACE"` in the JSON.

5. **Filter by level:** `{service_name="order-service"} |~ "\"level\":\"TRACE\""`

6. **Restore:** `./scripts/chaos.sh reset` (or `loglevel INFO`).

## What you're looking at

Every log line is a JSON object:

```json
{"timestamp":"…","level":"DEBUG","service.name":"order-service",
 "trace_id":"4bf9…","span_id":"00f0…","message":"parsed payload…",
 "pod_name":"order-service-7f8b9-x1y2","logger":"order_service"}
```

`POST /admin/log-level?level=` calls `tmesh_telemetry.set_log_level()`, which
flips the root logger *and* both handlers (stdout JSON + OTLP) in-process —
that's why no restart is needed.
