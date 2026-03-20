FROM python:3.11-slim

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY agent.py .
COPY api.py .

ENV PYTHONUNBUFFERED=1
ENV PORT=8001

CMD ["sh", "-c", "uvicorn api:app --host 0.0.0.0 --port ${PORT}"]
