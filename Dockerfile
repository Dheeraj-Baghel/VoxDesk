FROM python:3.12-slim-bookworm AS deps
ENV PIP_DISABLE_PIP_VERSION_CHECK=1 PIP_NO_CACHE_DIR=1
WORKDIR /app
COPY requirements.txt setup_model.py ./
RUN python -m venv /opt/venv && /opt/venv/bin/pip install -r requirements.txt && /opt/venv/bin/pip check
RUN python setup_model.py

FROM python:3.12-slim-bookworm
ENV PATH="/opt/venv/bin:$PATH" PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
RUN apt-get update && apt-get install -y --no-install-recommends libgomp1 ca-certificates && rm -rf /var/lib/apt/lists/* && useradd -m -u 10001 voxdesk
WORKDIR /app
COPY --from=deps /opt/venv /opt/venv
COPY --from=deps /app/models ./models
COPY . .
RUN chown voxdesk /app
USER voxdesk
EXPOSE 8766
HEALTHCHECK --interval=15s --timeout=5s --start-period=30s --retries=4 CMD python -c "from urllib.request import urlopen;urlopen('http://127.0.0.1:8766/health',timeout=3)"
CMD ["uvicorn","backend.main:create_app","--factory","--host","0.0.0.0","--port","8766","--workers","1","--no-proxy-headers"]
