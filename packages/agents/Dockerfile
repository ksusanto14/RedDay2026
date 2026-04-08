FROM python:3.13-slim

WORKDIR /app

RUN apt-get update && \
    apt-get install -y --no-install-recommends gcc libpq-dev && \
    rm -rf /var/lib/apt/lists/*

COPY packages/agents/requirements.txt packages/agents/requirements.txt
COPY packages/db/requirements.txt packages/db/requirements.txt
COPY packages/shared/requirements.txt packages/shared/requirements.txt

RUN pip install --no-cache-dir \
    -r packages/agents/requirements.txt \
    -r packages/db/requirements.txt \
    -r packages/shared/requirements.txt

COPY . .

# Celery worker (Sprint 2+ will have real tasks; stub for now)
CMD ["python", "-m", "celery", "-A", "packages.agents.worker", "worker", "--loglevel=info"]
