FROM python:3.11-slim
WORKDIR /app
COPY requirements.txt .
RUN apt-get update && apt-get install -y build-essential git && \
    pip install --no-cache-dir -r requirements.txt && \
    apt-get remove -y build-essential && apt-get autoremove -y && rm -rf /var/lib/apt/lists/*
COPY tasks.py .
CMD ["celery", "-A", "tasks", "worker", "--loglevel=info", "-Q", "llm_tasks"]
