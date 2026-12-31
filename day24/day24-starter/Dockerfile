# Day 24, Challenge A: one image that runs the API (and the dashboard, see docker-compose.yml).
# Build it:  docker build -t rossmann-assistant .

FROM python:3.12-slim AS builder
WORKDIR /app
COPY requirements.txt requirements.lock ./
RUN pip install --no-cache-dir -r requirements.lock
COPY . .
RUN python -m scripts.build_store
RUN python -m scripts.build_sql_db

FROM python:3.12-slim AS runtime
WORKDIR /app
COPY --from=builder /usr/local/lib/python3.12/site-packages /usr/local/lib/python3.12/site-packages
COPY --from=builder /usr/local/bin/uvicorn /usr/local/bin/uvicorn
COPY --from=builder /usr/local/bin/streamlit /usr/local/bin/streamlit
COPY --from=builder /app/data /app/data
COPY app /app/app
COPY src /app/src
COPY rag /app/rag
COPY t2s /app/t2s
COPY gates /app/gates
COPY config /app/config
COPY prompts /app/prompts
COPY eval /app/eval
RUN useradd --create-home --uid 10001 appuser
USER appuser
EXPOSE 8000
CMD ["uvicorn", "app.api:app", "--host", "127.0.0.1", "--port", "8000"]
