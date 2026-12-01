# Stage 1: build the dashboard. Only dist/ leaves this stage.
FROM node:22-bookworm-slim AS web
WORKDIR /build
COPY frontend/package*.json ./
RUN npm ci --no-audit --no-fund
COPY frontend/ ./
RUN npm run build

# Stage 2: the runtime image with the API and the built dashboard.
FROM python:3.12-slim
COPY --from=ghcr.io/astral-sh/uv:0.8.13 /uv /bin/uv
ENV PYTHONUNBUFFERED=1 UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy UV_PYTHON_DOWNLOADS=never
WORKDIR /app/backend
# Dependencies first: this layer is cached until pyproject.toml or uv.lock change.
COPY backend/pyproject.toml backend/uv.lock ./
RUN uv sync --locked --no-dev
COPY backend/endurance ./endurance
COPY backend/migrations ./migrations
COPY backend/dbt ./dbt
COPY --from=web /build/dist /app/frontend/dist
ENV PATH="/app/backend/.venv/bin:$PATH"
USER 65532:65532
EXPOSE 8000
CMD ["uvicorn", "endurance.main:app", "--host", "0.0.0.0", "--port", "8000"]
