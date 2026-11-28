"""Manual OpenTelemetry SDK wiring: traces, metrics, and logs over OTLP."""

import logging
import os
import sys

from opentelemetry import metrics, trace
from opentelemetry._logs import set_logger_provider
from opentelemetry.exporter.otlp.proto.grpc._log_exporter import OTLPLogExporter
from opentelemetry.exporter.otlp.proto.grpc.metric_exporter import OTLPMetricExporter
from opentelemetry.exporter.otlp.proto.grpc.trace_exporter import OTLPSpanExporter
from opentelemetry.sdk._logs import LoggerProvider, LoggingHandler
from opentelemetry.sdk._logs.export import BatchLogRecordProcessor
from opentelemetry.sdk.metrics import MeterProvider
from opentelemetry.sdk.metrics.export import PeriodicExportingMetricReader
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor

from .jsonlog import JsonFormatter, parse_level

_initialized = False


def init_telemetry(service_name: str | None = None) -> None:
    """Configure Tracer/Meter/Logger providers exporting OTLP to the collector.

    Also installs a structured-JSON stdout handler so `kubectl logs` stays
    useful. Respects OTEL_EXPORTER_OTLP_ENDPOINT, OTEL_SERVICE_NAME,
    POD_NAME, and LOG_LEVEL env vars. Idempotent.
    """
    global _initialized
    if _initialized:
        return
    _initialized = True

    resource = Resource.create(
        {
            "service.name": service_name or os.getenv("OTEL_SERVICE_NAME", "unknown"),
            "service.namespace": "telemetrymesh",
            "service.version": "0.1.0",
            "k8s.pod.name": os.getenv("POD_NAME", "local"),
            "k8s.namespace.name": os.getenv("POD_NAMESPACE", "local"),
        }
    )

    tracer_provider = TracerProvider(resource=resource)
    tracer_provider.add_span_processor(BatchSpanProcessor(OTLPSpanExporter()))
    trace.set_tracer_provider(tracer_provider)

    reader = PeriodicExportingMetricReader(OTLPMetricExporter())
    meter_provider = MeterProvider(resource=resource, metric_readers=[reader])
    metrics.set_meter_provider(meter_provider)

    logger_provider = LoggerProvider(resource=resource)
    logger_provider.add_log_record_processor(BatchLogRecordProcessor(OTLPLogExporter()))
    set_logger_provider(logger_provider)

    root = logging.getLogger()
    root.setLevel(parse_level(os.getenv("LOG_LEVEL", "INFO")))

    stdout_handler = logging.StreamHandler(sys.stdout)
    stdout_handler.setFormatter(JsonFormatter())
    root.addHandler(stdout_handler)

    otlp_handler = LoggingHandler(level=logging.NOTSET, logger_provider=logger_provider)
    root.addHandler(otlp_handler)

    # Keep uvicorn's own loggers on the same handlers instead of their default.
    for name in ("uvicorn", "uvicorn.error", "uvicorn.access", "fastapi"):
        lg = logging.getLogger(name)
        lg.propagate = True


def get_tracer(name: str) -> trace.Tracer:
    return trace.get_tracer(name, "0.1.0")


def set_log_level(level: str) -> int:
    """Switch the root logger level at runtime. Returns the numeric level."""
    numeric = parse_level(level)
    root = logging.getLogger()
    root.setLevel(numeric)
    for handler in root.handlers:
        handler.setLevel(numeric)
    return numeric
