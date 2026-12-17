# Stage 1 — build do frontend
FROM node:22 AS frontend

WORKDIR /app/frontend

COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci

COPY frontend/ ./
RUN npm run build

# Stage 2 — runtime: API + arquivos estáticos
FROM python:3.13-slim

RUN apt-get update \
    && apt-get install -y --no-install-recommends ca-certificates fonts-liberation nginx \
    && rm -rf /var/lib/apt/lists/*

ENV POETRY_VIRTUALENVS_CREATE=false \
    POETRY_NO_INTERACTION=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    PYTHONUNBUFFERED=1

RUN pip install --no-cache-dir "poetry==2.4.1"

WORKDIR /app/backend

COPY backend/pyproject.toml backend/poetry.lock ./
COPY README.md ./README.md
RUN poetry install --only main --no-root

COPY backend/main.py backend/config.py backend/models.py backend/auth.py backend/github_app.py ./
COPY backend/load ./load
COPY backend/reports ./reports

COPY --from=frontend /app/frontend/dist /usr/share/nginx/html
COPY nginx.conf /etc/nginx/nginx.conf
COPY entrypoint.sh /entrypoint.sh
RUN chmod +x /entrypoint.sh

EXPOSE 80

ENTRYPOINT ["/entrypoint.sh"]
