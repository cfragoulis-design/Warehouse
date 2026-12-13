from __future__ import annotations

import inspect
from typing import Any, Mapping

from fastapi import Request
from fastapi.templating import Jinja2Templates
from starlette.background import BackgroundTask
from starlette.responses import Response

_ROBOTS_META = b'<meta name="robots" content="noindex, nofollow">'


def _html_already_has_robots_meta(body: bytes) -> bool:
    lowered = body.lower()
    return b'name="robots"' in lowered or b"name='robots'" in lowered


def inject_robots_meta(body: bytes) -> bytes:
    """Insert the robots meta tag into a full HTML document."""
    if not body or _html_already_has_robots_meta(body):
        return body
    lowered = body.lower()
    head = lowered.find(b"<head")
    if head < 0:
        return body
    close = lowered.find(b">", head)
    if close < 0:
        return body
    insert_at = close + 1
    return body[:insert_at] + _ROBOTS_META + body[insert_at:]


def apply_robots_meta(response: Response) -> Response:
    content_type = response.headers.get("content-type", "")
    if "text/html" not in content_type.lower():
        return response
    body = getattr(response, "body", None)
    if not isinstance(body, (bytes, bytearray)) or not body:
        return response
    updated = inject_robots_meta(bytes(body))
    if updated == body:
        return response
    response.body = updated
    response.headers["content-length"] = str(len(updated))
    return response


class WarehouseJinja2Templates(Jinja2Templates):
    """Keep legacy Warehouse call sites compatible with Starlette 1.x.

    Starlette 1.0 made ``request`` the first required TemplateResponse
    argument. Warehouse historically stores it in the context mapping. This
    adapter is the single migration boundary until templates are modularized.
    """

    def TemplateResponse(  # noqa: N802
        self,
        name: str,
        context: dict[str, Any],
        status_code: int = 200,
        headers: Mapping[str, str] | None = None,
        media_type: str | None = None,
        background: BackgroundTask | None = None,
    ) -> Response:
        request = context.get("request")
        if not isinstance(request, Request):
            raise RuntimeError("Template context must contain a Request instance")
        template_response = super().TemplateResponse
        kwargs = {
            "name": name,
            "context": context,
            "status_code": status_code,
            "headers": headers,
            "media_type": media_type,
            "background": background,
        }
        # Starlette 1.x requires ``request`` as an explicit argument, while
        # older supported releases read it only from the context mapping.
        # Keep this compatibility boundary deterministic for both runtimes.
        if "request" in inspect.signature(template_response).parameters:
            kwargs["request"] = request
        return apply_robots_meta(template_response(**kwargs))
