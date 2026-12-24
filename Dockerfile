# Same pinned Python image and Debian Git exception as the official starter kit.
FROM python:3.11.18-slim-trixie@sha256:7032841967d07aa3353905945dc186901c89b6b319c61425f4439f677a4a8a34 AS base
RUN apt-get update && apt-get install -y --no-install-recommends git && rm -rf /var/lib/apt/lists/*
WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1
COPY requirements-parser.txt ./
RUN python -m pip install --no-cache-dir -r requirements-parser.txt
ENTRYPOINT ["python", "/app/main.py"]

FROM base AS gpu
RUN apt-get update && apt-get install -y --no-install-recommends libgomp1=14.2.0-19 && rm -rf /var/lib/apt/lists/*
COPY requirements-gpu.txt ./
RUN python -m pip install --no-cache-dir -r requirements-gpu.txt
COPY src/inference/ ./src/inference/
COPY tools/fetch_model.py ./tools/fetch_model.py
ARG MODEL_SIZE=1.5
ENV ASYSMENT_MODEL=/app/model.gguf
RUN python -m tools.fetch_model "$MODEL_SIZE" "$ASYSMENT_MODEL"
COPY main.py ./
COPY src/ ./src/

FROM base AS runtime
COPY main.py ./
COPY src/ ./src/
FROM runtime AS default
