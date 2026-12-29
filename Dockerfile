# Multi-stage Linux x86_64 image for Bình Tân AI Cloud VM
# Includes: MongoDB 7.0 (embedded fallback or external BVBT_MONGO_URL),
# Lean 4.37.1, MiniLM ONNX, Gemini Decision client, Rattle verifier, and FastAPI app.

FROM python:3.12-slim-bookworm AS tools

RUN apt-get update && apt-get install -y --no-install-recommends \
        ca-certificates curl zstd tar binutils \
    && rm -rf /var/lib/apt/lists/*

# 1. MongoDB 7.0.14 mongod binary only
RUN set -eux; \
    mkdir -p /opt/mongodb/bin; \
    curl -fsSL "https://fastdl.mongodb.org/linux/mongodb-linux-x86_64-debian12-7.0.14.tgz" -o /tmp/mongo.tgz; \
    tar -xzf /tmp/mongo.tgz --strip-components=2 -C /opt/mongodb/bin "mongodb-linux-x86_64-debian12-7.0.14/bin/mongod"; \
    chmod +x /opt/mongodb/bin/mongod; \
    rm -f /tmp/mongo.tgz

# 2. Lean 4.37.1 minimal runtime (lean binary + lib/lean + required shared libs only)
RUN set -eux; \
    mkdir -p /tmp/lean /opt/lean/bin /opt/lean/lib; \
    curl -fsSL "https://github.com/leanprover/lean4/releases/download/v4.37.1/lean-4.37.1-linux.tar.zst" -o /tmp/lean.tar.zst; \
    tar --zstd -xf /tmp/lean.tar.zst --strip-components=1 -C /tmp/lean; \
    cp -a /tmp/lean/bin/lean /opt/lean/bin/lean; \
    cp -a /tmp/lean/bin/*.so* /opt/lean/bin/ 2>/dev/null || true; \
    cp -a /tmp/lean/lib/lean /opt/lean/lib/lean; \
    if [ -d /tmp/lean/lib/glibc ]; then cp -a /tmp/lean/lib/glibc /opt/lean/lib/glibc; fi; \
    cp -a /tmp/lean/lib/*.so* /opt/lean/lib/ 2>/dev/null || true; \
    rm -rf /tmp/lean /tmp/lean.tar.zst

# 3. MiniLM multilingual ONNX model + tokenizer (pinned commit + SHA-256 verified)
RUN set -eux; \
    mkdir -p /opt/models; \
    BASE="https://huggingface.co/sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2/resolve/e8f8c211226b894fcb81acc59f3b34ba3efd5f42"; \
    curl -fsSL "$BASE/onnx/model_quint8_avx2.onnx" -o /opt/models/model.onnx; \
    curl -fsSL "$BASE/tokenizer.json" -o /opt/models/tokenizer.json; \
    echo "98a01d88b7de996cdea58c32ca71208c09968d143798814b2ea09d3439dc334f  /opt/models/model.onnx" | sha256sum -c -; \
    echo "2c3387be76557bd40970cec13153b3bbf80407865484b209e655e5e4729076b8  /opt/models/tokenizer.json" | sha256sum -c -


FROM python:3.12-slim-bookworm AS runtime

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    BINHTAN_DATA=/data \
    BVBT_CLOUD=1 \
    BVBT_TRUST_PROXY=1 \
    BVBT_ALLOWED_HOSTS=* \
    BVBT_LEAN_BIN=/opt/lean/bin/lean \
    BVBT_MONGOD_BIN=/opt/mongodb/bin/mongod \
    BVBT_MONGO_CACHE_GB=0.25 \
    PORT=10000

RUN apt-get update && apt-get install -y --no-install-recommends \
        ca-certificates curl libcurl4 libssl3 liblzma5 libgomp1 libglib2.0-0 libgl1 \
    && rm -rf /var/lib/apt/lists/*

COPY --from=tools /opt/mongodb /opt/mongodb
COPY --from=tools /opt/lean /opt/lean

WORKDIR /app

COPY requirements-linux.txt /app/requirements-linux.txt
RUN pip install --no-cache-dir --upgrade pip && \
    pip install --no-cache-dir -r /app/requirements-linux.txt

COPY *.py /app/
COPY lean /app/lean
COPY static /app/static
COPY models/LICENSE.txt models/NOTICE.txt /app/models/
COPY --from=tools /opt/models/model.onnx /opt/models/tokenizer.json /app/models/

# Build-time MongoDB and Lean 4 verification gate
RUN /opt/mongodb/bin/mongod --version >/dev/null && \
    /opt/lean/bin/lean -DwarningAsError=true /app/lean/Policy.lean > /tmp/lean.out && \
    grep -Fx "BTAI_REPLY block repair pass pass" /tmp/lean.out && \
    rm -f /tmp/lean.out

RUN useradd --create-home --shell /bin/bash btai && \
    mkdir -p /data && \
    chown -R btai:btai /data /app

USER btai
EXPOSE 10000

HEALTHCHECK --interval=30s --timeout=10s --start-period=45s --retries=3 \
    CMD curl -fsS "http://127.0.0.1:${PORT}/healthz" || exit 1

CMD ["python", "-X", "utf8", "cloud_server.py"]
