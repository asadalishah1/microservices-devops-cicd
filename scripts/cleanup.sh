#!/usr/bin/env bash
# Remove Kubernetes resources, storage, containers and images. Usage: scripts/cleanup.sh <image-tag>
set -uo pipefail
cd "$(dirname "$0")/.."
TAG=${1:-latest}
USER_NAME=${DOCKERHUB_USER:-asadalishah1}

kubectl delete namespace monitoring --ignore-not-found --timeout=180s
kubectl delete clusterrole,clusterrolebinding shop-prometheus shop-kube-state-metrics --ignore-not-found
kubectl delete namespace shop --ignore-not-found --timeout=180s   # deployments, services, HPA, PVC
kubectl delete pv shop-postgres-pv --ignore-not-found
minikube ssh -- sudo rm -rf /data/shop-postgres

docker compose -f docker-compose.test.yml --profile test down -v --remove-orphans
for s in frontend product-service order-service; do
    docker images --format '{{.Repository}}:{{.Tag}}' "$USER_NAME/shop-$s" | xargs -r docker rmi -f
    minikube image rm "docker.io/$USER_NAME/shop-$s:$TAG" || true
done
docker image prune -f
echo "Cleanup finished"
