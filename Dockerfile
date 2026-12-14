FROM python:3.12-slim-bookworm AS deps
ENV PIP_DISABLE_PIP_VERSION_CHECK=1 PIP_NO_CACHE_DIR=1
WORKDIR /app
COPY requirements.txt setup_model.py ./
RUN python -m venv /opt/venv && /opt/venv/bin/pip install -r requirements.txt && /opt/venv/bin/pip check
RUN python setup_model.py

FROM python:3.12-slim-bookworm AS backend
ENV PATH="/opt/venv/bin:$PATH" PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
RUN apt-get update && apt-get install -y --no-install-recommends libgomp1 ca-certificates && rm -rf /var/lib/apt/lists/* && useradd -m -u 10001 voxdesk
WORKDIR /app
COPY --from=deps /opt/venv /opt/venv
COPY --from=deps /app/models ./models
COPY *.py index.html call.js livekit.js LIVEKIT-LICENSE ./
COPY backend ./backend
COPY migrations ./migrations
COPY policies ./policies
RUN chown voxdesk /app
USER voxdesk
EXPOSE 8766
HEALTHCHECK --interval=15s --timeout=5s --start-period=30s --retries=4 CMD python -c "from urllib.request import urlopen;urlopen('http://127.0.0.1:8766/health',timeout=3)"
CMD ["uvicorn","backend.main:create_app","--factory","--host","0.0.0.0","--port","8766","--workers","1","--no-proxy-headers"]

FROM node:24-bookworm-slim AS web
WORKDIR /web
ENV NEXT_TELEMETRY_DISABLED=1 VOXDESK_CONTAINER=1
COPY frontend/package*.json ./
RUN npm ci --no-audit --no-fund
COPY frontend/ ./
RUN npm run build

FROM backend AS cloud
COPY --from=web /usr/local/bin/node /usr/local/bin/node
COPY --from=web /web/.next/standalone /web
COPY --from=web /web/.next/static /web/.next/static
COPY cloud.sh /app/cloud.sh
ENV OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
EXPOSE 10000
HEALTHCHECK --interval=15s --timeout=6s --start-period=45s CMD python -c "import os,urllib.request as u;u.urlopen(u.Request('http://127.0.0.1:'+os.getenv('PORT','10000')+'/api/mode',headers={'Host':os.environ['RENDER_EXTERNAL_HOSTNAME']}),timeout=4)"
CMD ["bash","/app/cloud.sh"]
