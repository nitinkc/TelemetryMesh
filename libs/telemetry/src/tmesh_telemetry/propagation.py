"""W3C Trace Context propagation helpers (traceparent / tracestate)."""

from opentelemetry import trace
from opentelemetry.context import Context
from opentelemetry.propagate import inject
from opentelemetry.propagators.textmap import Getter
from opentelemetry.trace.propagation.tracecontext import TraceContextTextMapPropagator

propagator = TraceContextTextMapPropagator()


class _HeadersGetter(Getter):
    def get(self, carrier, key):
        return [carrier.get(key)] if carrier.get(key) else None

    def keys(self, carrier):
        return list(carrier.keys())


_getter = _HeadersGetter()


def extract_context(headers) -> Context:
    """Build an OTel Context from inbound HTTP headers (empty context if absent)."""
    carrier = {k.lower(): v for k, v in headers.items()}
    return propagator.extract(carrier, getter=_getter)


def inject_headers(headers: dict) -> dict:
    """Mutate + return a headers dict with traceparent/tracestate injected."""
    inject(headers)
    return headers


def current_traceparent() -> str | None:
    """Return a W3C traceparent header value for the current span, or None."""
    carrier: dict = {}
    inject(carrier)
    return carrier.get("traceparent")


def current_trace_id() -> str | None:
    ctx = trace.get_current_span().get_span_context()
    return f"{ctx.trace_id:032x}" if ctx.is_valid else None
