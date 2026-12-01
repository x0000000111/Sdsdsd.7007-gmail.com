"""Loopback dashboard asset wrapper for the SAADA development WSGI server.

Only a fixed allowlist of static assets is served. All other requests are
passed unchanged to the authenticated SAADA API application.
"""
from pathlib import Path
from http import HTTPStatus
import mimetypes
import os
import stat

_ASSET_ROOT = Path(__file__).resolve().parents[2] / "web"
_ASSETS = {
    "/": "index.html",
    "/index.html": "index.html",
    "/styles.css": "styles.css",
    "/app.js": "app.js",
}
_SECURITY_HEADERS = (
    ("X-Content-Type-Options", "nosniff"),
    ("X-Frame-Options", "DENY"),
    ("Cross-Origin-Resource-Policy", "same-origin"),
    ("Referrer-Policy", "no-referrer"),
    ("Content-Security-Policy", "default-src 'self'; script-src 'self'; style-src 'self'; connect-src 'self'; img-src 'self' data:; base-uri 'none'; frame-ancestors 'none'; form-action 'self'"),
    ("Permissions-Policy", "camera=(), microphone=(), geolocation=()"),
)


def _read_asset(name):
    """Read a fixed child using no-follow directory/file descriptors."""
    if not hasattr(os, "O_NOFOLLOW") or not hasattr(os, "O_DIRECTORY"):
        raise OSError("safe_static_open_unavailable")
    root_fd = os.open(_ASSET_ROOT, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        asset_fd = os.open(name, os.O_RDONLY | os.O_NOFOLLOW, dir_fd=root_fd)
        try:
            if not stat.S_ISREG(os.fstat(asset_fd).st_mode):
                raise OSError("dashboard_asset_not_regular")
            with os.fdopen(asset_fd, "rb") as stream:
                asset_fd = -1
                return stream.read()
        finally:
            if asset_fd >= 0:
                os.close(asset_fd)
    finally:
        os.close(root_fd)


class LocalDashboard:
    """Serve the local UI without widening the API's route surface."""

    def __init__(self, application):
        self.application = application

    def __call__(self, environ, start_response):
        method = environ.get("REQUEST_METHOD", "GET").upper()
        path = environ.get("PATH_INFO", "/")
        asset_name = _ASSETS.get(path)
        if asset_name is None:
            return self.application(environ, start_response)
        if method not in {"GET", "HEAD"}:
            body = b"Method not allowed"
            headers = [
                ("Content-Type", "text/plain; charset=utf-8"),
                ("Content-Length", str(len(body))),
                ("Allow", "GET, HEAD"),
                *_SECURITY_HEADERS,
            ]
            start_response("405 Method Not Allowed", headers)
            return [b"" if method == "HEAD" else body]

        try:
            content = _read_asset(asset_name)
        except OSError:
            body = b"Dashboard asset unavailable"
            headers = [
                ("Content-Type", "text/plain; charset=utf-8"),
                ("Content-Length", str(len(body))),
                *_SECURITY_HEADERS,
            ]
            start_response("404 Not Found", headers)
            return [b"" if method == "HEAD" else body]

        content_type = mimetypes.guess_type(asset_name)[0] or "application/octet-stream"
        if content_type.startswith("text/") or content_type in {"application/javascript"}:
            content_type += "; charset=utf-8"
        headers = [
            ("Content-Type", content_type),
            ("Content-Length", str(len(content))),
            ("Cache-Control", "no-store"),
            *_SECURITY_HEADERS,
        ]
        start_response("200 OK", headers)
        return [b"" if method == "HEAD" else content]
