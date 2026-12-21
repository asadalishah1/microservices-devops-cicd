#!/usr/bin/env bash
# Deploy Prometheus, kube-state-metrics and Grafana. Needs GRAFANA_PASSWORD.
set -euo pipefail
cd "$(dirname "$0")/.."
: "${GRAFANA_PASSWORD:?GRAFANA_PASSWORD is not set}"

kubectl apply -f monitoring/00-namespace.yaml
printf '%s' "$GRAFANA_PASSWORD" | kubectl -n monitoring create secret generic grafana-secret \
    --from-file=admin-password=/dev/stdin --dry-run=client -o yaml | kubectl apply -f -
kubectl -n monitoring create configmap grafana-dashboards \
    --from-file=monitoring/dashboards/ --dry-run=client -o yaml | kubectl apply -f -
kubectl apply -f monitoring/kube-state-metrics.yaml -f monitoring/prometheus.yaml -f monitoring/grafana.yaml

for d in kube-state-metrics prometheus grafana; do
    kubectl -n monitoring rollout status "deploy/$d" --timeout=300s
done
kubectl -n monitoring get pods,svc
