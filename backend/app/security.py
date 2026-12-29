"""Request-level protections that apply to the whole API."""

from collections.abc import Awaitable, Callable

from fastapi import Request, Response, status
from fastapi.responses import JSONResponse

from app.config import get_settings

_CHANGING_METHODS = frozenset({"POST", "PUT", "PATCH", "DELETE"})


async def require_same_origin(
    request: Request, call_next: Callable[[Request], Awaitable[Response]]
) -> Response:
    """Refuse changing API requests that do not come from the ZIVA app itself.

    Browsers always send Origin on these requests, so another website cannot use the
    CEO's session cookie to act on their behalf (cross-site request forgery).
    """
    if request.method in _CHANGING_METHODS and request.url.path.startswith("/api/"):
        if request.headers.get("origin") not in get_settings().allowed_origin_list:
            return JSONResponse(
                {"detail": "Request refused: unknown origin."},
                status_code=status.HTTP_403_FORBIDDEN,
            )
    return await call_next(request)
