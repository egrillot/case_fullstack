FROM python:3.12-slim

# Install uv (fast Python package manager).
COPY --from=ghcr.io/astral-sh/uv:latest /uv /uvx /bin/

WORKDIR /app

# Install dependencies first (cached layer).
COPY pyproject.toml ./
RUN uv sync --no-install-project

# Copy application code.
COPY . .

EXPOSE 8000

# uv run uses the project virtualenv created by `uv sync`.
CMD ["uv", "run", "uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
