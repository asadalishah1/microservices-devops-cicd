#!/usr/bin/env bash
# Delete one product-service pod and one frontend pod while probing the app.
set -euo pipefail
cd "$(dirname "$0")/.."
mkdir -p results
HOST="http://$(minikube ip):30080"
{
    echo "--- before"; kubectl -n shop get pods -o wide
    for app in product-service frontend; do
        pod=$(kubectl -n shop get pod -l app=$app -o jsonpath='{.items[0].metadata.name}')
        echo "--- $(date +%T) deleting $pod"
        kubectl -n shop delete pod "$pod" --grace-period=0 --force
        ok=0; fail=0
        for _ in $(seq 60); do
            if curl -fs -m 3 -o /dev/null "$HOST/"; then ok=$((ok+1)); else fail=$((fail+1)); fi
            sleep 0.5
        done
        echo "requests after deleting $app pod: successful=$ok failed=$fail"
        kubectl -n shop get pods -l app=$app
    done
    echo "--- events"; kubectl -n shop get events --sort-by=.lastTimestamp | tail -25
} 2>&1 | tee results/fault-recovery.txt
