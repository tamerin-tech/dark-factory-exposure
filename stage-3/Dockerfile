FROM python:3.12.12-slim-bookworm@sha256:593bd06efe90efa80dc4eee3948be7c0fde4134606dd40d8dd8dbcade98e669c

WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
RUN install -d -o 65532 -g 65532 -m 0700 /data
RUN python -m pip install --quiet --disable-pip-version-check --no-cache-dir --no-deps zstandard==0.25.0
COPY *.py ./
COPY dashboard.html dashboard.css dashboard.js ./
COPY tests/ ./tests/

USER 65532:65532
EXPOSE 8080
CMD ["python", "server.py"]
