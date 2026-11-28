# Diagrams

Four draw.io diagrams live in `diagrams/`. Open them in
[draw.io](https://app.diagrams.net/) or the VS Code `Draw.io Integration`
extension — they're editable sources, not exports.

| File | Shows |
|---|---|
| `01-telemetry-topology.drawio` | The whole mesh: traffic → ingress → services → otelcol → Prometheus/Loki/Tempo → Grafana |
| `02-trace-propagation.drawio` | W3C `traceparent` flow: middleware extraction → SERVER spans → `http_client` injection across the fan-out |
| `03-triage-loop.drawio` | The dashboard → trace → logs investigation loop the [runbooks](runbooks/index.md) teach |
| `04-pod-lifecycle-oomkill.drawio` | The OOMKill sequence: leak → 256Mi limit → exit 137 → kubelet restart → readiness gate |

Reading order matches the runbooks: topology for orientation, propagation
for understanding why one `trace_id` spans four services, triage loop for the
method, pod lifecycle for [Runbook C](runbooks/oomkill.md).

!!! tip "Prefer rendered images?"
    Export each `.drawio` to PNG/SVG (File → Export in the editor, or
    `drawio --export` with the desktop CLI) and check them in alongside the
    sources if you want inline images in this site.
