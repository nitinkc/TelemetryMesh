"""httpx.AsyncClient factory that wraps each request in a CLIENT span and
injects the W3C traceparent header so downstream services join the trace."""

import httpx
from opentelemetry import context, trace
from opentelemetry.propagate import inject
from opentelemetry.trace import SpanKind, Status, StatusCode

tracer = trace.get_tracer("tmesh_telemetry.client", "0.1.0")


async def _on_request(request: httpx.Request) -> None:
    name = f"{request.method} {request.url.path}"
    span = tracer.start_span(
        name, kind=SpanKind.CLIENT, context=context.get_current()
    )
    span.set_attribute("http.request.method", request.method)
    span.set_attribute("url.full", str(request.url))
    token = context.attach(trace.set_span_in_context(span))
    request.extensions["otel_span"] = span
    request.extensions["otel_token"] = token
    inject(request.headers)


async def _on_response(response: httpx.Response) -> None:
    request = response.request
    span: trace.Span | None = request.extensions.get("otel_span")
    token = request.extensions.get("otel_token")
    if token is not None:
        context.detach(token)
    if span is None:
        return
    span.set_attribute("http.response.status_code", response.status_code)
    if response.status_code >= 400:
        span.set_status(Status(StatusCode.ERROR))
    span.end()


def http_client(timeout: float = 15.0, **kwargs) -> httpx.AsyncClient:
    return httpx.AsyncClient(
        timeout=timeout,
        event_hooks={"request": [_on_request], "response": [_on_response]},
        **kwargs,
    )
