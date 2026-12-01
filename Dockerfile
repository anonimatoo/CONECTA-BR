# syntax=docker/dockerfile:1
ARG WEB_STAGE=frontend
FROM node:24-alpine AS frontend
RUN --mount=type=bind,source=frontend,target=/source --mount=type=tmpfs,target=/frontend --mount=type=tmpfs,target=/tmp --mount=type=secret,id=build_ca \
    if [ -f /run/secrets/build_ca ]; then export NODE_EXTRA_CA_CERTS=/run/secrets/build_ca; fi; \
    cp -r /source/. /frontend/ && cd /frontend && npm ci --no-audit --no-fund --cache /tmp/npm && \
    npm run build && mv dist /web
FROM scratch AS prebuilt
COPY frontend/dist/ /web/
FROM ${WEB_STAGE} AS web
FROM python:3.12-alpine
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 STATIC_PATH=/app/web HOME=/tmp
WORKDIR /app
RUN --mount=type=bind,source=backend/requirements.txt,target=/tmp/requirements.txt --mount=type=secret,id=build_ca \
    if [ -f /run/secrets/build_ca ]; then export PIP_CERT=/run/secrets/build_ca; fi; \
    pip install --no-cache-dir -r /tmp/requirements.txt
COPY --chmod=644 backend/app.py backend/groups.py backend/stripe_admin.py backend/attachments.py backend/manage_owner.py backend/migrate_db.py backend/alembic.ini ./
COPY --chmod=755 backend/migrations ./migrations
COPY --from=web --chmod=755 /web ./web
USER 10001:10001
CMD ["uvicorn","app:app","--host","0.0.0.0","--port","3000","--no-access-log","--no-proxy-headers"]
