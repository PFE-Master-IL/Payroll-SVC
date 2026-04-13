FROM python:3.11-slim

# Install system dependencies for PostgreSQL and Kafka
RUN apt-get update && apt-get install -y --no-install-recommends \
    libpq-dev \
    gcc \
    librdkafka-dev \
    && rm -rf /var/lib/apt/lists/*

# Set working directory
WORKDIR /app

# Copy requirements.txt and install Python dependencies
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy application code
COPY app/ ./app/

# Set environment variables
ENV DATABASE_URL=postgresql+asyncpg://postgres:postgres@postgres-payroll:5432/payroll_db
ENV REDIS_HOST=redis-payroll
ENV REDIS_PORT=6379
ENV KAFKA_BOOTSTRAP_SERVERS=shared-kafka:9094
ENV SERVICE_NAME=payroll-service
ENV API_PREFIX=/api/v1

# Command to run the application with C=10 workers
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8083", "--workers", "10"]
