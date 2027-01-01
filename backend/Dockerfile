# syntax=docker/dockerfile:1.7

# =============================================================================
# Stage 1: Dependency Builder
# =============================================================================
FROM python:3.12-slim AS builder

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

WORKDIR /build

RUN python -m venv /opt/venv
ENV PATH="/opt/venv/bin:$PATH"

COPY requirements/base.txt requirements/base.txt
COPY requirements/prod.txt requirements/prod.txt

RUN pip install --upgrade pip && \
    pip install -r requirements/prod.txt

# =============================================================================
# Stage 2: Hardened Production Runtime
# =============================================================================
FROM python:3.12-slim AS runtime

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PATH="/opt/venv/bin:$PATH" \
    PYTHONPATH="/app" \
    DJANGO_SETTINGS_MODULE="config.settings.prod"

RUN groupadd --system --gid 1001 pulseseat && \
    useradd --system --uid 1001 --gid pulseseat --create-home pulseseat

WORKDIR /app

COPY --from=builder /opt/venv /opt/venv
COPY --chown=pulseseat:pulseseat . /app

USER pulseseat

EXPOSE 8000

CMD ["gunicorn", "config.wsgi:application", "--bind", "0.0.0.0:8000", "--workers", "1", "--worker-class", "gthread", "--threads", "8", "--access-logfile", "-"]
