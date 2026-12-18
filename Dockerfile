# syntax=docker/dockerfile:1
FROM python:3.12-slim AS builder
WORKDIR /build
ENV PIP_NO_CACHE_DIR=1 PIP_DISABLE_PIP_VERSION_CHECK=1
COPY app/requirements.txt .
RUN pip install --prefix=/install -r requirements.txt

FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
RUN useradd --system --uid 10001 --no-create-home appuser
WORKDIR /srv
COPY --from=builder /install /usr/local
COPY app/ ./app/
USER 10001
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=3s --start-period=5s --retries=3 \
  CMD python -c "import urllib.request as u; u.urlopen('http://127.0.0.1:8000/health', timeout=2)"
# Security headers flagged by the ZAP scan, plus no caching of API responses.
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", \
  "--header", "X-Content-Type-Options:nosniff", \
  "--header", "Cross-Origin-Resource-Policy:same-origin", \
  "--header", "Cache-Control:no-store"]
