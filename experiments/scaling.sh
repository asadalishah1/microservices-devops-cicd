#!/usr/bin/env bash
# Same load twice: fixed 2 replicas, then with HPA. Results go to results/.
set -euo pipefail
cd "$(dirname "$0")/.."
HOST="http://$(minikube ip):30080"
export STAGE_SECONDS=${STAGE_SECONDS:-180}
mkdir -p results

[ -d .locust ] || python3 -m venv .locust
.locust/bin/pip install -q locust==2.32.4

run() {
    local label=$1
    ( while true; do
          kubectl -n shop get deploy product-service frontend --no-headers \
              | awk -v t="$(date +%T)" '{print t","$1","$2}'
          kubectl -n shop top pods --no-headers 2>/dev/null \
              | awk -v t="$(date +%T)" '{print t","$1","$2}' >> "results/$label-cpu.csv"
          sleep 10
      done ) > "results/$label-replicas.csv" &
    local watcher=$!
    .locust/bin/locust -f loadtest/locustfile.py --headless --host "$HOST" \
        --csv "results/$label" --html "results/$label.html" || true
    kill "$watcher" 2>/dev/null || true
}

rm -f results/*-cpu.csv
echo "### Run 1: without autoscaling"
kubectl delete -f k8s/30-hpa.yaml --ignore-not-found
kubectl -n shop scale deploy/product-service deploy/frontend --replicas=2
kubectl -n shop rollout status deploy/product-service
kubectl -n shop rollout status deploy/frontend
run without-hpa

echo "### Run 2: with autoscaling"
kubectl apply -f k8s/30-hpa.yaml
sleep 60
run with-hpa
kubectl -n shop describe hpa > results/hpa-events.txt
echo "Done. Compare results/without-hpa.html and results/with-hpa.html"
