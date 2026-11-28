"""FastAPI middleware: extract W3C context, open a SERVER span, tag responses."""

from opentelemetry import trace
from opentelemetry.trace import SpanKind, Status, StatusCode
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request

from .propagation import extract_context

tracer = trace.get_tracer("tmesh_telemetry.middleware", "0.1.0")

_SKIP_PATHS = {"/healthz", "/ready"}


class OtelHttpMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        if request.url.path in _SKIP_PATHS:
            return await call_next(request)

        parent_ctx = extract_context(request.headers)
        span_name = f"{request.method} {request.url.path}"
        with tracer.start_as_current_span(
            span_name, context=parent_ctx, kind=SpanKind.SERVER
        ) as span:
            span.set_attribute("http.request.method", request.method)
            span.set_attribute("url.path", request.url.path)
            if request.query_params:
                span.set_attribute("url.query", str(request.query_params))
            try:
                response = await call_next(request)
            except Exception:
                span.set_status(Status(StatusCode.ERROR))
                span.record_exception(__import__("sys").exc_info()[1])
                raise
            span.set_attribute("http.response.status_code", response.status_code)
            if response.status_code >= 500:
                span.set_status(Status(StatusCode.ERROR))
            response.headers["X-Trace-Id"] = f"{span.get_span_context().trace_id:032x}"
            return response


def instrument_app(app) -> None:
    app.add_middleware(OtelHttpMiddleware)
