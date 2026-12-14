FROM python:3.12-slim

WORKDIR /app

# Install Vietnamese-capable Unicode fonts for ReportLab PDF generation
RUN apt-get update && apt-get install -y --no-install-recommends \
    fonts-dejavu-core \
    fonts-noto-core \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY app ./app
COPY .env.example ./.env.example

ENV HOST=0.0.0.0
ENV PORT=8000
ENV ASR_PROVIDER=mock
ENV SEED_DEMO_DATA=true

EXPOSE 8000

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
