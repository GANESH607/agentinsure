FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PYTHONPATH=/app/backend:/app/backend/core

WORKDIR /app

COPY requirements.txt /app/requirements.txt

RUN pip install --no-cache-dir --index-url https://download.pytorch.org/whl/cpu torch \
    && pip install --no-cache-dir -r /app/requirements.txt

COPY alembic.ini /app/alembic.ini

COPY backend /app/backend

RUN useradd --create-home --uid 10001 appuser

USER appuser

EXPOSE 8000 8001