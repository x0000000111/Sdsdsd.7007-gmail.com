"""Development-only local server entry point; use a hardened gateway in production."""

import os
from wsgiref.simple_server import make_server

from .api import create_app
from .web import LocalDashboard


def main():
    host = os.environ.get("SAADA_HOST", "127.0.0.1")
    if host != "127.0.0.1":
        raise SystemExit("SAADA_HOST must remain 127.0.0.1 for the development server")
    port_text = os.environ.get("SAADA_PORT", "8080")
    try:
        port = int(port_text)
    except ValueError as exc:
        raise SystemExit("SAADA_PORT must be an integer") from exc
    if not 1 <= port <= 65535:
        raise SystemExit("SAADA_PORT must be between 1 and 65535")
    api = create_app()
    app = LocalDashboard(api)
    print(f"SAADA development API listening on http://{host}:{port}")
    print("This server is not intended for production or direct public exposure.")
    with make_server(host, port, app) as server:
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
        finally:
            api.repository.close()


if __name__ == "__main__":
    main()
