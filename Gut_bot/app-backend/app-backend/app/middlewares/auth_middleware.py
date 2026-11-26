import re
from uuid import UUID

from fastapi import Request
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import JSONResponse, Response

from app.utils.jwt import verify_token, decode_token_claims


UUID_PATTERN = r"[0-9a-fA-F-]{36}"

GUEST_ROUTES = [
    ("POST", rf"^/api/v1/session$"),
    ("GET", rf"^/api/v1/session$"),
    ("GET", rf"^/api/v1/session/{UUID_PATTERN}$"),
    ("PUT", rf"^/api/v1/session/{UUID_PATTERN}/updateInitialContext$"),
    ("PUT", rf"^/api/v1/session/{UUID_PATTERN}/updateContext$"),
    ("DELETE", rf"^/api/v1/session/{UUID_PATTERN}$"),
    ("POST", rf"^/api/v1/session/{UUID_PATTERN}/conversation$"),
    ("GET", rf"^/api/v1/session/{UUID_PATTERN}/conversation$"),
    ("GET", rf"^/api/v1/session/{UUID_PATTERN}/conversation/{UUID_PATTERN}$"),
    ("PUT", rf"^/api/v1/session/{UUID_PATTERN}/conversation/{UUID_PATTERN}/feedback$"),
    ("DELETE", rf"^/api/v1/session/{UUID_PATTERN}/conversation/{UUID_PATTERN}$"),
]


class AuthMiddleware(BaseHTTPMiddleware):

    def __init__(self, app, excluded_paths: list):
        super().__init__(app)
        self.excluded_paths = excluded_paths

    async def dispatch(self, request: Request, call_next):

        if request.method == "OPTIONS":
            return Response(status_code=200)

        path = request.url.path.rstrip("/") or "/"

        excluded = {
            item.rstrip("/") or "/"
            for item in self.excluded_paths
        }

        if path in excluded:
            return await call_next(request)

        authorization = request.headers.get("Authorization", "")
        parts = authorization.split()

        if len(parts) != 2 or parts[0].lower() != "bearer":
            return JSONResponse(
                status_code=401,
                content={"error": "Missing or invalid Authorization header"}
            )

        token = parts[1]
        claims = decode_token_claims(token)

        if not claims:
            return JSONResponse(
                status_code=401,
                content={"error": "Invalid or expired token"}
            )

        if claims.get("role") == "guest":

            username = claims.get("sub")
            user_id = claims.get("id")

            if not username or not user_id:
                return JSONResponse(
                    status_code=401,
                    content={"error": "Invalid guest token payload"}
                )

            try:
                user_id = str(UUID(user_id))
            except (ValueError, TypeError, AttributeError):
                return JSONResponse(
                    status_code=401,
                    content={"error": "Invalid guest identity"}
                )

            if username != f"guest:{user_id}":
                return JSONResponse(
                    status_code=401,
                    content={"error": "Invalid guest identity"}
                )

            allowed = any(
                request.method == method and re.fullmatch(pattern, path)
                for method, pattern in GUEST_ROUTES
            )

            if not allowed:
                return JSONResponse(
                    status_code=403,
                    content={"error": "Guest access is not permitted for this endpoint"}
                )

        else:
            verified_user = verify_token(token)

            if not verified_user:
                return JSONResponse(
                    status_code=401,
                    content={"error": "Invalid or expired token"}
                )

            username, user_id = verified_user

            if not username or not user_id:
                return JSONResponse(
                    status_code=401,
                    content={"error": "Invalid token payload"}
                )

            try:
                user_id = str(UUID(user_id))
            except (ValueError, TypeError, AttributeError):
                return JSONResponse(
                    status_code=401,
                    content={"error": "Invalid user identity"}
                )

        request.state.user_id = user_id
        request.state.username = username

        # Preserve compatibility with existing controllers.
        request.scope["headers"] = [
            (key, value)
            for key, value in request.scope["headers"]
            if key.lower() != b"user_id"
        ] + [(b"user_id", user_id.encode("ascii"))]

        return await call_next(request)
