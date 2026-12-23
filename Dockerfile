# GraphRAG Konservasi - Tahap 5
# Satu container untuk Hugging Face Spaces (SDK Docker):
#   Apache Jena Fuseki 2.4.1 (port 3030, internal) + FastAPI/uvicorn (port 7860, publik) + SBERT.
FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    FUSEKI_HOME=/opt/fuseki \
    HF_HOME=/home/user/.cache/huggingface \
    KG_BACKEND=fuseki \
    PORT=7860

# Java untuk Fuseki, curl untuk health check di start.sh.
RUN apt-get update \
 && apt-get install -y --no-install-recommends openjdk-17-jre-headless curl unzip ca-certificates \
 && rm -rf /var/lib/apt/lists/*

# Fuseki 2.4.1 dari arsip resmi Apache, diverifikasi dengan SHA1 yang diterbitkan Apache.
ARG FUSEKI_VERSION=2.4.1
ARG FUSEKI_SHA1=45015ea71a312d92a0b23a454b36aed8ea46e3e2
RUN curl -fsSL -o /tmp/fuseki.zip \
      "https://archive.apache.org/dist/jena/binaries/apache-jena-fuseki-${FUSEKI_VERSION}.zip" \
 && echo "${FUSEKI_SHA1}  /tmp/fuseki.zip" | sha1sum -c - \
 && unzip -q /tmp/fuseki.zip -d /opt \
 && mv /opt/apache-jena-fuseki-${FUSEKI_VERSION} ${FUSEKI_HOME} \
 && rm /tmp/fuseki.zip

# Spaces menjalankan container sebagai UID 1000.
RUN useradd -m -u 1000 user
USER user
ENV PATH=/home/user/.local/bin:$PATH
WORKDIR /home/user/app

# torch versi CPU (jauh lebih kecil dari build CUDA bawaan PyPI), lalu dependensi lain.
COPY --chown=user requirements.txt .
RUN pip install --user torch --index-url https://download.pytorch.org/whl/cpu \
 && pip install --user -r requirements.txt

# Model SBERT diunduh saat build agar request pertama tidak menunggu unduhan.
RUN python -c "from sentence_transformers import SentenceTransformer as S; S('sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2', device='cpu')"

COPY --chown=user . .
RUN chmod +x deploy/start.sh

EXPOSE 7860
CMD ["deploy/start.sh"]
