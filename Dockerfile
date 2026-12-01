FROM node:24-bookworm-slim AS frontend
WORKDIR /frontend
COPY frontend/package*.json ./
RUN --mount=type=secret,id=build_ca if [ -f /run/secrets/build_ca ]; then export NODE_EXTRA_CA_CERTS=/run/secrets/build_ca; fi; npm ci
COPY frontend/ .
RUN npm run build

FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 STATIC_PATH=/app/web
WORKDIR /app
COPY backend/requirements.txt .
RUN --mount=type=secret,id=build_ca if [ -f /run/secrets/build_ca ]; then export PIP_CERT=/run/secrets/build_ca; fi; pip install --no-cache-dir -r requirements.txt
COPY backend/app.py .
COPY --from=frontend /frontend/dist ./web
RUN useradd -u 10001 conecta && chown -R conecta /app
USER conecta
CMD ["uvicorn","app:app","--host","0.0.0.0","--port","3000","--no-access-log","--no-proxy-headers"]
