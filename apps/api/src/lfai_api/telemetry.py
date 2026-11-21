"""OpenTelemetry setup kept strictly inside the perimeter."""

from __future__ import annotations

from opentelemetry import trace
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import TracerProvider


def init_telemetry(service_name: str) -> trace.Tracer:
    """Initialize local OpenTelemetry TracerProvider without external egress."""
    resource = Resource.create({"service.name": service_name})
    provider = TracerProvider(resource=resource)
    trace.set_tracer_provider(provider)
    return trace.get_tracer(service_name)
