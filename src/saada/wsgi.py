"""Gunicorn WSGI entry point. Import intentionally fails without secure config."""
from .runtime import build_application

application = build_application()
