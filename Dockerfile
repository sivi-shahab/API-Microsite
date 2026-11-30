# Microsite OCR Service: tiket → DMS-Cardsys → OCR API.
FROM python:3.10-slim

# Proxy
ENV http_proxy=http://10.190.21.24:3128
ENV https_proxy=http://10.190.21.24:3128
ENV no_proxy=localhost,127.0.0.1,.bankmega.com
ENV HTTP_PROXY=http://10.190.21.24:3128
ENV HTTPS_PROXY=http://10.190.21.24:3128
ENV NO_PROXY=localhost,127.0.0.1,.bankmega.com

# Environment default
ENV PYTHONDONTWRITEBYTECODE=1 
ENV PYTHONUNBUFFERED=1 
ENV PIP_NO_CACHE_DIR=1 
ENV PIP_DISABLE_PIP_VERSION_CHECK=1
ENV PATH="/pythonlibs/.venv-api-microsite/bin:$PATH"

# Install required package
RUN apt-get update && apt-get install -y --no-install-recommends \
    curl \
    ca-certificates \
    && rm -rf /var/lib/apt/lists/*

# Create non-root user
RUN useradd -m -u 101 appuser

# Create virtual environment
RUN mkdir -p /pythonlibs
RUN python -m venv /pythonlibs/.venv-api-microsite
RUN chown -R appuser:appuser /pythonlibs

# Work directory
WORKDIR /app

# Prepare permission
RUN chown -R appuser:appuser /app

COPY --chown=appuser:appuser requirements.txt .
RUN pip install -r requirements.txt

COPY --chown=appuser:appuser microsite_ocr/ microsite_ocr/

# RUN useradd --system --uid 10001 --no-create-home app

# Non-root user
USER app

# Cleanup Proxy
ENV http_proxy=
ENV https_proxy=
ENV no_proxy=localhost,127.0.0.1,.bankmega.com
ENV HTTP_PROXY=
ENV HTTPS_PROXY=
ENV NO_PROXY=localhost,127.0.0.1,.bankmega.com

ENV HOST=0.0.0.0 
ENV PORT=8090

EXPOSE 8090

HEALTHCHECK --interval=30s --timeout=10s --start-period=10s --retries=3 \
    CMD python -c "import json,os,urllib.request; r=urllib.request.urlopen(f'http://127.0.0.1:{os.environ[\"PORT\"]}/health', timeout=8); exit(0 if json.load(r)['status']=='ok' else 1)"

CMD ["python", "-m", "microsite_ocr.service"]
