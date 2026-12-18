FROM python:3.11-slim

WORKDIR /app
COPY backend/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY backend/ .
COPY fixtures ./fixtures
COPY migrations ./migrations

ENV PYTHONPATH=/app
CMD ["sh", "-c", "alembic -c migrations/alembic.ini upgrade head && python -m cloudleak.cli.seed_demo --workspace demo --full && uvicorn cloudleak.main:app --host 0.0.0.0 --port ${PORT:-8000}"]
