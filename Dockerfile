FROM python:3.11-slim

WORKDIR /app

RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY config ./config
COPY src ./src
COPY app.py .
COPY run_pipeline.sh .
COPY .env.example ./.env.example

RUN chmod +x /app/run_pipeline.sh

ENV PYTHONPATH=/app

RUN mkdir -p /app/data

CMD ["./run_pipeline.sh"]