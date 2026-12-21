#!/usr/bin/env bash
# Request the app twice a second and count successes. Stop with Ctrl+C.
HOST="http://$(minikube ip):30080"
ok=0; fail=0
trap 'echo; echo "successful=$ok failed=$fail"; exit 0' INT TERM
while true; do
    body=$(curl -s -m 3 -w ' %{http_code}' "$HOST/version")
    if [[ $body == *" 200" ]]; then ok=$((ok+1)); else fail=$((fail+1)); fi
    echo "$(date +%T) $body"
    sleep 0.5
done
