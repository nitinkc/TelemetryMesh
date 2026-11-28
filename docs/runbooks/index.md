# Runbooks

Four guided incident scenarios — the intended learning path through the lab.
Each breaks the system a different way and walks you through finding it in
logs, metrics, and traces. They assume `make up` has run and `make forward`
is forwarding Grafana to :3000.

| Runbook | Breaks | You learn |
|---|---|---|
| [A — Log levels](log-levels.md) | nothing | TRACE→ERROR hierarchy, structured JSON, runtime log-level switching without restarts |
| [B — Latency bottleneck](latency-bottleneck.md) | inventory latency (+2.5 s) | P99 climb → exemplar jump → span waterfall → the exact slow hop |
| [C — OOMKill & self-heal](oomkill.md) | order pod memory (exit 137) | working-set vs limit, `OOMKilled`, readiness gating, per-pod attribution |
| [D — Error surge](error-surge.md) | payment 500s | error-rate spike, ERROR spans, origin-vs-propagated failure |

Suggested order: **A → B → C → D**. A teaches you the log format the other
three rely on; B and C are the "metric says what, trace says where, log says
why" loop; D ties errors to spans.

## The triage loop they all teach

```text
Dashboard (metric) → the WHAT    ("error rate is up / p99 is 2.5s / a pod died")
Trace waterfall    → the WHERE   ("inventory /reserve owns the latency")
Correlated logs    → the WHY     ("slow query detected: sleeping 2500 ms")
```

## Common setup

```bash
make forward                                 # Grafana :3000, Tempo :3100, Prom :9090
uv run scripts/load.py --rps 5 --duration 120 &   # background traffic
```

Then run the runbook's chaos command, watch the telemetry, and finish with
`./scripts/chaos.sh reset`.

Dashboards used: **TelemetryMesh — RED Metrics** (rate / errors / latency +
linked logs) and **TelemetryMesh — Pod Saturation** (memory / CPU / restarts
/ OOMKilled) — see [Observability stack](../observability-stack.md#dashboards).
