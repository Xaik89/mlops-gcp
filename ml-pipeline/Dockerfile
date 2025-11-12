# Dockerfile for ML Training Pipeline
# This image contains all your ml-pipeline code for running in Airflow

FROM python:3.10-slim

WORKDIR /app

# Install system dependencies
RUN apt-get update && apt-get install -y \
    gcc \
    g++ \
    && rm -rf /var/lib/apt/lists/*

# Copy requirements and install Python dependencies
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Install additional dependencies for MLFlow with PostgreSQL
RUN pip install --no-cache-dir psycopg2-binary google-cloud-storage

# Copy the entire ml-pipeline code
COPY . /app/ml-pipeline/

# Set environment variables
ENV PYTHONUNBUFFERED=1
ENV PYTHONPATH=/app

# Default command (can be overridden)
CMD ["python", "ml-pipeline/training/train_model.py", "--help"]

