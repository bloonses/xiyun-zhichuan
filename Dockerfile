FROM node:22-slim AS web
WORKDIR /app
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci
COPY frontend/ .
RUN npm run build

FROM python:3.11-slim
RUN apt-get update && apt-get install -y --no-install-recommends ffmpeg libsndfile1 && rm -rf /var/lib/apt/lists/*
RUN useradd -m -u 1000 user
WORKDIR /srv/backend
COPY backend/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY backend/ .
COPY knowledge/ /srv/knowledge/
COPY data/ /srv/data/
COPY --from=web /app/dist /srv/web
ENV DATA_DIR=/srv/data KNOWLEDGE_DIR=/srv/knowledge WEB_ROOT=/srv/web
RUN chown -R user:user /srv/data
USER user
EXPOSE 7860
CMD ["sh", "-c", "[ -f /srv/data/demo_takes/errors.wav ] || python scripts/make_demo.py; exec uvicorn app.hf_app:app --host 0.0.0.0 --port ${PORT:-7860}"]
