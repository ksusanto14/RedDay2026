FROM python:3.13-slim

WORKDIR /app

# Install system deps for asyncpg and psycopg2
RUN apt-get update && \
    apt-get install -y --no-install-recommends gcc libpq-dev && \
    rm -rf /var/lib/apt/lists/*

# Copy requirements first (better layer caching)
COPY apps/api/requirements.txt apps/api/requirements.txt
COPY packages/db/requirements.txt packages/db/requirements.txt
COPY packages/shared/requirements.txt packages/shared/requirements.txt
COPY packages/agents/requirements.txt packages/agents/requirements.txt

RUN pip install --no-cache-dir \
    -r apps/api/requirements.txt \
    -r packages/db/requirements.txt \
    -r packages/shared/requirements.txt

# Copy application code
COPY . .

# Run Alembic migrations on startup, then start uvicorn
CMD ["sh", "-c", "alembic upgrade head && uvicorn apps.api.main:app --host 0.0.0.0 --port 8000 --reload"]
