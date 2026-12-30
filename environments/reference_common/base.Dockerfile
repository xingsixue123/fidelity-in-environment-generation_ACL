# Base image of the six app references.
# Build, from environments/:  docker build -t reference-base -f reference_common/base.Dockerfile .
FROM python:3.12-slim
RUN apt-get update && apt-get install -y --no-install-recommends git && rm -rf /var/lib/apt/lists/* \
 && pip install --no-cache-dir uv==0.5.11
ENV PYTHONHASHSEED=0 TZ=UTC PYTHONDONTWRITEBYTECODE=1
WORKDIR /reference
