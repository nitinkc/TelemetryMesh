#!/usr/bin/env bash
# End-to-end observability check:
#   1. POST /checkout -> capture X-Trace-Id
#   2. trace found in Tempo   (span tree covers >=3 services)
#   3. correlated log found in Loki ({service_name="order-service"} |= trace_id)
#   4. spanmetrics RED series present in Prometheus
set -uo pipefail

GW="${GW_URL:-http://mesh.localtest.me:8080}"
PF_PID=""
cleanup() { [ -n "$PF_PID" ] && kill "$PF_PID" 2>/dev/null; }
trap cleanup EXIT

pf() { # $1=svc label grep, $2=local port, $3=remote port
    local svc
    svc=$(kubectl -n obs get svc -o name | grep -E "$1" | grep -v headless | grep -v memberlist | head -1)
    [ -z "$svc" ] && { echo "no svc matching '$1' in ns obs"; return 1; }
    kubectl -n obs port-forward "$svc" "$2:$3" >/dev/null 2>&1 &
    sleep 2
}

echo "[1/4] POST $GW/checkout"
RESP_HEADERS=$(curl -s -D - -o /tmp/tmesh-resp.json -X POST "$GW/checkout" \
    -H 'content-type: application/json' \
    -d '{"customer_id":"verify-bot","sku":"SKU-1","qty":1,"amount":42.0}')
echo "$RESP_HEADERS" | head -1
cat /tmp/tmesh-resp.json; echo

TRACE_ID=$(echo "$RESP_HEADERS" | grep -i '^x-trace-id:' | tr -d '\r' | awk '{print $2}')
if [ -z "${TRACE_ID:-}" ]; then
    echo "FAIL: no X-Trace-Id header on response — is the gateway up?"
    exit 1
fi
echo "trace_id = $TRACE_ID"

# Give batch processors + scrape intervals time to deliver.
echo "[2/4] waiting for telemetry to land (up to ~40s)..."

pf 'tempo' 3100 3100 || exit 1
TEMPO_OK=0
for _ in $(seq 1 8); do
    if curl -sf "http://localhost:3100/api/traces/$TRACE_ID" -o /tmp/tmesh-trace.json 2>/dev/null; then
        BATCHES=$(python3 -c 'import json,sys; d=json.load(open("/tmp/tmesh-trace.json")); print(len(d.get("batches", [])))' 2>/dev/null || echo 0)
        if [ "$BATCHES" -ge 3 ]; then TEMPO_OK=1; break; fi
    fi
    sleep 5
done
[ "$TEMPO_OK" = 1 ] && echo "  ok  trace in Tempo spans $BATCHES service batches" \
                   || echo "  FAIL trace not found in Tempo"

pf 'loki' 3101 3100 || exit 1
NOW_NS=$(python3 -c 'import time; print(int(time.time()*1e9))')
START_NS=$(python3 -c 'import time; print(int((time.time()-900)*1e9))')
LOKI_OK=0
for _ in $(seq 1 6); do
    curl -sf -G "http://localhost:3101/loki/api/v1/query_range" \
        --data-urlencode "query={service_name=\"order-service\"} |= \"$TRACE_ID\"" \
        --data-urlencode "start=$START_NS" --data-urlencode "end=$NOW_NS" \
        --data-urlencode 'limit=5' -o /tmp/tmesh-loki.json 2>/dev/null
    COUNT=$(python3 -c 'import json; d=json.load(open("/tmp/tmesh-loki.json")); print(sum(len(s["values"]) for s in d["data"]["result"]))' 2>/dev/null || echo 0)
    [ "$COUNT" -gt 0 ] && { LOKI_OK=1; break; }
    sleep 5
done
[ "$LOKI_OK" = 1 ] && echo "  ok  $COUNT correlated log line(s) in Loki" \
                   || echo "  FAIL no logs for trace in Loki"

pf 'prometheus$' 9090 9090 || exit 1
PROM_OK=0
for _ in $(seq 1 6); do
    curl -sf -G "http://localhost:9090/api/v1/query" \
        --data-urlencode 'query=sum({__name__=~"calls_total|traces_spanmetrics_calls_total|traces_span_metrics_calls_total"})' \
        -o /tmp/tmesh-prom.json 2>/dev/null
    VAL=$(python3 -c 'import json; d=json.load(open("/tmp/tmesh-prom.json")); r=d["data"]["result"]; print(float(r[0]["value"][1]) if r else 0)' 2>/dev/null || echo 0)
    python3 -c "import sys; sys.exit(0 if $VAL > 0 else 1)" && { PROM_OK=1; break; }
    sleep 5
done
[ "$PROM_OK" = 1 ] && echo "  ok  spanmetrics RED series in Prometheus (calls=$VAL)" \
                   || echo "  FAIL no spanmetrics series in Prometheus"

echo
if [ "$TEMPO_OK" = 1 ] && [ "$LOKI_OK" = 1 ] && [ "$PROM_OK" = 1 ]; then
    echo "ALL CHECKS PASSED"
    exit 0
else
    echo "SOME CHECKS FAILED — see above."
    exit 1
fi
