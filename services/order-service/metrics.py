"""Prometheus request metrics shared by all endpoints of a service."""
import time

from flask import Response, g, request
from prometheus_client import CONTENT_TYPE_LATEST, Counter, Histogram, generate_latest

REQUESTS = Counter("http_requests_total", "HTTP requests", ["service", "method", "endpoint", "status"])
LATENCY = Histogram("http_request_duration_seconds", "HTTP request latency", ["service", "endpoint"])
SKIPPED = ("/metrics", "/healthz", "/readyz")


def init_metrics(app, service):
    @app.before_request
    def start_timer():
        g.start = time.perf_counter()

    @app.after_request
    def record(response):
        if request.path not in SKIPPED:
            endpoint = request.url_rule.rule if request.url_rule else "unmatched"
            REQUESTS.labels(service, request.method, endpoint, response.status_code).inc()
            LATENCY.labels(service, endpoint).observe(time.perf_counter() - g.start)
        return response

    @app.get("/metrics")
    def metrics():
        return Response(generate_latest(), content_type=CONTENT_TYPE_LATEST)
