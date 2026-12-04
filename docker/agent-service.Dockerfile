FROM python:3.11-slim AS base

WORKDIR /app

# Install dependencies first for layer caching
COPY agents/pyproject.toml .
RUN pip install --no-cache-dir -e "." 2>/dev/null || \
    pip install --no-cache-dir httpx pydantic pydantic-settings filelock rich fastapi "uvicorn[standard]" openpyxl

# Copy agent source code
COPY agents/ .

EXPOSE 8000

CMD ["python", "-m", "uvicorn", "api.main:app", "--host", "0.0.0.0", "--port", "8000"]
