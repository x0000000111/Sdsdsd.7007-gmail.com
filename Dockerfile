# Cloud Run container foundation.
# Pin the base image to an approved digest before production release.
FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PORT=8080

WORKDIR /app

RUN groupadd --system --gid 10001 saada \
    && useradd --system --uid 10001 --gid saada --home-dir /nonexistent \
       --shell /usr/sbin/nologin saada

COPY pyproject.toml ./
COPY src ./src
COPY requirements-runtime.txt requirements-identity.txt ./

RUN pip install --no-cache-dir --upgrade pip \
    && pip install --no-cache-dir -r requirements-runtime.txt -r requirements-identity.txt \
    && pip install --no-cache-dir --no-deps .

USER 10001:10001

EXPOSE 8080

# SAADA startup remains fail-closed unless project, data directory and
# externally supplied audit HMAC secret are configured by the platform.
CMD ["sh", "-c", "exec gunicorn --workers 2 --threads 4 --timeout 30 --graceful-timeout 20 --bind 0.0.0.0:${PORT:-8080} saada.wsgi:application"]
