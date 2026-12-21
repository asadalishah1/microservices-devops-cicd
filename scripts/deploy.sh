#!/usr/bin/env bash
# Deploy the application to Minikube. Usage: DB_PASSWORD=... scripts/deploy.sh <image-tag>
set -euo pipefail
cd "$(dirname "$0")/.."
TAG=${1:?image tag required}
: "${DB_PASSWORD:?DB_PASSWORD is not set}"

minikube addons enable metrics-server
kubectl apply -f k8s/00-namespace.yaml
printf '%s' "$DB_PASSWORD" | kubectl -n shop create secret generic db-secret \
    --from-file=password=/dev/stdin --dry-run=client -o yaml | kubectl apply -f -

kubectl apply -f k8s/10-postgres.yaml
kubectl -n shop rollout status deploy/postgres --timeout=300s

for f in k8s/20-product.yaml k8s/21-order.yaml k8s/22-frontend.yaml; do
    sed "s/__TAG__/$TAG/g" "$f" | kubectl apply -f -
done
kubectl apply -f k8s/30-hpa.yaml

for d in product-service order-service frontend; do
    kubectl -n shop rollout status "deploy/$d" --timeout=300s
done

curl -fsS --retry 15 --retry-delay 4 --retry-all-errors "http://$(minikube ip):30080/" >/dev/null
echo "Application is reachable"
kubectl -n shop get deploy,pods,svc,hpa,pvc
kubectl get pv shop-postgres-pv
