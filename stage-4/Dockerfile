FROM python:3.12.12-slim-bookworm@sha256:593bd06efe90efa80dc4eee3948be7c0fde4134606dd40d8dd8dbcade98e669c

WORKDIR /service
RUN mkdir -m 0700 /service/state && chown 10001:10001 /service/state
COPY contract.py dependencies.py exposure.py history.py planner.py server.py storage.py temporal.py versions.py ./
COPY dashboard.html dashboard.css dashboard.js ./

USER 10001:10001
ENV PORT=8080
ENTRYPOINT ["python", "-B", "server.py"]
