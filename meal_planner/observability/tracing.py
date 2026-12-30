"""OpenTelemetry distributed tracing setup for end-to-end request linking."""

import os

from opentelemetry import trace
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor, ConsoleSpanExporter

_INITIALIZED = False


def init_tracing() -> trace.Tracer:
    """Initialize OpenTelemetry TracerProvider once and return the package tracer."""
    global _INITIALIZED
    service_name = os.getenv("OTEL_SERVICE_NAME", "school-meal-planner-agent")
    if not _INITIALIZED:
        resource = Resource.create({"service.name": service_name})
        provider = TracerProvider(resource=resource)
        if os.getenv("OTEL_CONSOLE_EXPORT", "false").lower() == "true":
            provider.add_span_processor(BatchSpanProcessor(ConsoleSpanExporter()))
        trace.set_tracer_provider(provider)
        _INITIALIZED = True
    return trace.get_tracer("meal_planner")


def get_tracer() -> trace.Tracer:
    """Return the configured OpenTelemetry tracer."""
    return init_tracing()
