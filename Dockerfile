# INTENTIONAL Sprint 2 regression: old full OS image, old Python patch level.
FROM python:3.11.0-bullseye

ARG APP_VERSION=bootstrap
ARG VCS_REF=unknown
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    APP_VERSION=${APP_VERSION} \
    APP_COMMIT=${VCS_REF}
LABEL org.opencontainers.image.title="devsecops-target" \
      org.opencontainers.image.version="${APP_VERSION}" \
      org.opencontainers.image.revision="${VCS_REF}"

WORKDIR /app
COPY requirements.txt ./
# Older PyYAML needs the legacy build toolchain; disable build isolation so it
# cannot pick an incompatible Cython 3. The full base image includes a compiler.
RUN pip install --no-cache-dir pip==23.3.2 setuptools==65.5.0 wheel==0.41.3 Cython==0.29.37 \
    && pip install --no-cache-dir --no-build-isolation -r requirements.txt
COPY app.py lab_secrets.py ./
# INTENTIONAL: application and package installation run as root.
USER root
EXPOSE 8000
HEALTHCHECK --interval=10s --timeout=3s --start-period=10s --retries=6 \
    CMD ["python", "-c", "import json,urllib.request; r=urllib.request.urlopen('http://127.0.0.1:8000/api/status',timeout=2); assert json.load(r)['status']=='ok'"]
CMD ["gunicorn", "--bind", "0.0.0.0:8000", "--workers", "2", "--threads", "2", "--timeout", "30", "--access-logfile", "-", "--error-logfile", "-", "app:app"]

