# Hyperstead als Cloud-Instanz (ein Container je Kunde, Abo-Dienst). Lokal auf Pi/Laptop wird weiter install.sh benutzt.
# Bauen:  docker build -t hyperstead:latest .
# Start:  siehe deploy/cloud/docker-compose.yml und docs/cloud-modus.md
FROM python:3.12-slim-bookworm

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 \
    PCL_CLOUD=1 HOST=0.0.0.0 PORT=8787 TRUST_PROXY=1 \
    PCL_DB=/data/data.db PCL_WORKSPACE=/data/workspace PCL_TOKENS_DIR=/data/tokens PCL_SESSION_FILE=/data/.session_secret \
    HOME=/tmp

# Medien/PDF/OCR-Werkzeuge der Agenten (ohne Compiler, ohne Blender, ohne Browser: klein halten)
RUN apt-get update && apt-get install -y --no-install-recommends \
        ffmpeg poppler-utils tesseract-ocr tesseract-ocr-deu tesseract-ocr-eng fonts-dejavu-core ca-certificates \
    && rm -rf /var/lib/apt/lists/*

# Vorlaeufig zum Testen (Wunsch ABI 2026-12-12, seit 2026-12-13 nur Claude): Claude-CLI mit ins Image, nur mit
#   docker build --build-arg HS_AI_CLI=1 -t hyperstead:latest .   (wirkt nur zusammen mit PCL_CLOUD_CLI=1 in der .env)
ARG HS_AI_CLI=0
RUN if [ "$HS_AI_CLI" = "1" ]; then \
        apt-get update && apt-get install -y --no-install-recommends nodejs npm \
        && npm install -g --no-fund --no-audit @anthropic-ai/claude-code \
        && npm cache clean --force && rm -rf /var/lib/apt/lists/*; \
    fi

WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
RUN rm -rf .env tokens data.db* workspace .session_secret tests macros/*.json \
    && useradd --uid 10001 --create-home --shell /usr/sbin/nologin hyperstead \
    && mkdir -p /data && chown hyperstead:hyperstead /data

USER hyperstead
VOLUME /data
EXPOSE 8787
HEALTHCHECK --interval=30s --timeout=5s --start-period=20s --retries=3 \
    CMD python -c "import urllib.request,sys; sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:8787/static/logo/hyperstead-32.png',timeout=4).status==200 else 1)"
CMD ["python", "app.py"]
