# Runbook C — Pod Saturation → OOMKill → Self-Heal

**Concepts:** working-set vs limit · `OOMKilled` / exit 137 · kubelet restart ·
readiness gate → zero dropped requests.

## Steps

1. **Watch the pods:** in a terminal,
   `kubectl -n mesh get pods -l app=order-service -w`
   and open the `TelemetryMesh — Pod Saturation` dashboard in Grafana.

2. **Start traffic** so you can see availability during the kill:

   ```bash
   uv run scripts/load.py --rps 5 --duration 120 &
   ```

3. **Trigger the leak on replica #2:**

   ```bash
   ./scripts/chaos.sh leak
   ```

   This port-forwards to the second order pod and calls `/chaos/leak-memory`,
   which appends ~10 MiB every 50 ms to a global list.

4. **Observe the sequence:**
   - Dashboard: the pod's `container_memory_working_set_bytes` line climbs
     ~200 MiB in ~1s until it hits the 256Mi limit.
   - `kubectl -n mesh get pods -w`: `OOMKilled` → restart → `Running` →
     `1/1 Ready`. `kubectl get events -n mesh` shows the kill + restart.
   - `kube_pod_container_status_restarts_total` +1 and
     `last_terminated_reason = OOMKilled` flips to 1 on the stat panel.
   - **Traffic keeps succeeding** — readiness pulls the dying pod out of the
     Service endpoints before the kernel kills it, and 2 healthy replicas
     carry the load.

5. **Find it in telemetry:** Loki `{service_name="order-service"} |~ "memory leak"`
   shows the WARN lines (`memory leak: NNN MiB allocated`) attributed to the
   leaking `pod_name` — that's how you'd identify *which* replica leaked in
   production.

## Optional: uneven replica load

Want one hot pod? Point load at a single pod via
`kubectl -n mesh port-forward pod/order-service-<id> 8001:8000` and run
`uv run scripts/load.py --url http://localhost:8001 --rps 50`. Its CPU line on
the saturation dashboard diverges from its siblings — service-level metrics
hide that; per-pod metrics reveal it.
