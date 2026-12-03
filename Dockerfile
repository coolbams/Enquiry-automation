# ---------- Stage 1: Build the React frontend ----------
FROM node:22-alpine AS frontend-builder

WORKDIR /frontend

# Copy lockfile first so Docker caches `npm ci` when dependencies haven't changed
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci

# Copy the rest of frontend/ and compile to /frontend/dist
COPY frontend/ ./
RUN npm run build


# ---------- Stage 2: Python FastAPI runtime ----------
FROM ghcr.io/astral-sh/uv:python3.14-bookworm-slim

WORKDIR /app

# Copy dependency files first to cache Python package installs
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev --no-install-project

# Copy your backend code + README (needed by uv_build) and install the project
COPY README.md ./
COPY src/ ./src/
RUN uv sync --frozen --no-dev

# Copy only the compiled static site from Stage 1
COPY --from=frontend-builder /frontend/dist ./frontend/dist

# Let FastAPI know where the built frontend lives and run on Fly's default port
ENV FRONTEND_DIST=/app/frontend/dist
EXPOSE 8080

CMD ["uv", "run", "--no-sync", "uvicorn", "enquiry_automation.main:app", "--host", "0.0.0.0", "--port", "8080"]