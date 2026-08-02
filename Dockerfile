# NMC Saathi - production container image
FROM python:3.11-slim

WORKDIR /app

# System deps for scikit-learn / pandas wheels build faster with these present
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

# Ensure the model artifacts exist inside the image (trained at build time
# so the container is self-contained and doesn't need to train on boot).
RUN python3 data/generate_dataset.py && python3 model/train_model.py

# Persistent DB should be mounted as a volume at this path in production
ENV GRIEVANCE_DB_PATH=/app/data_store/grievance.db
RUN mkdir -p /app/data_store

EXPOSE 8000

# 2 workers is a reasonable default for a small VM; tune with --workers
CMD ["gunicorn", "--bind", "0.0.0.0:8000", "--workers", "2", "--timeout", "60", "app:app"]
