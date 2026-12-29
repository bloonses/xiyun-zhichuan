FROM python:3.11-slim
RUN apt-get update && apt-get install -y --no-install-recommends ffmpeg libsndfile1 && rm -rf /var/lib/apt/lists/*
WORKDIR /srv/backend
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
CMD ["sh", "-c", "[ -f /srv/data/demo_takes/errors.wav ] || python scripts/make_demo.py; exec uvicorn app.main:app --host 0.0.0.0 --port 8000"]
