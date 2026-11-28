FROM python:3.12.10-slim-bookworm AS base
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1
RUN apt-get update && apt-get install -y --no-install-recommends libsndfile1 ca-certificates && rm -rf /var/lib/apt/lists/*
WORKDIR /app
COPY mobile/deploy/requirements.lock /app/requirements.lock
RUN pip install --extra-index-url https://download.pytorch.org/whl/cpu --require-hashes -r requirements.lock
# COPY paths are an allowlist; no root-wide COPY or participant data.
COPY soundguard /app/soundguard
COPY personalization/*.py personalization/default_profile.json /app/personalization/
COPY mobile/__init__.py /app/mobile/__init__.py
COPY mobile/server /app/mobile/server
COPY mobile/replay.py mobile/provision.py /app/mobile/
RUN useradd --uid 10001 --create-home app && mkdir /data /models && chown app:app /data /models
USER 10001:10001
ENV HEARVIS_HOST=0.0.0.0 HEARVIS_DATA=/data HF_HOME=/models/hf HF_MODULES_CACHE=/tmp/hf-modules HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 HEARVIS_ALLOW_GOOGLE=0 OMP_NUM_THREADS=2 NUMBA_CACHE_DIR=/tmp/numba XDG_CACHE_HOME=/tmp/cache
EXPOSE 8766
HEALTHCHECK --interval=30s --timeout=3s --start-period=120s CMD python -c "import json,os,urllib.request; r=urllib.request.Request('http://127.0.0.1:8766/health',headers={'Authorization':'Bearer '+os.environ['HEARVIS_TOKEN']}); assert json.load(urllib.request.urlopen(r,timeout=2))['ready']"
CMD ["python", "-m", "mobile.server"]

FROM base AS dtln
USER root
RUN pip install tensorflow-cpu==2.19.1
USER 10001:10001
ENV HEARVIS_DTLN=1 HEARVIS_DTLN_DIR=/models/dtln
