# Exposure Stage 2

From this folder, build and start the service with Docker.

```sh
docker build -t exposure:stage-2 . && docker run --name exposure-stage-2 --cpus 2 --memory 3g -p 8080:8080 -v exposure-stage-2-data:/data exposure:stage-2
```

Read `http://localhost:8080/health` to check readiness. Set `PORT` and the container side of
the published port mapping to use another port. Add `-e EXPOSURE_POLICY=baseline` to
`docker run` to use the specification's starting policy. The default is `candidate`.

In a second terminal, load the sample fleet into the running service. This replaces the
service's current state.

```sh
docker exec exposure-stage-2 python /app/sample.py
```

Copy the protected access file out of the container.

```sh
docker cp exposure-stage-2:/tmp/exposure-sample-access ./exposure-sample-access
```

Open `http://localhost:8080/dashboard`, enter the ops token from the file, and select
**Open dashboard**. When the published port and `PORT` differ, pass `--host-port` with
the published port to `sample.py` so it prints the address to open.

SQLite keeps committed state in `/data/exposure.sqlite3`. The named volume preserves state
when the container is replaced. `/_test/reset` initializes the test service. The opaque
documents from `GET /_test/export` include test credentials and should be handled as state
backups. Submit the document unchanged to `POST /_test/import`. Stage 1 exports are also
accepted. The service puts their packages in `plain` and replays completed responses
with their original bytes.

Run all unit tests after building the image.

```sh
docker run --rm exposure:stage-2 python -m unittest discover -s tests -v
```

`server.py` serves the HTTP API and dashboard assets. `validation.py` checks request
shapes, and `versions.py` defines version equality and ordering. `core.py` handles access,
retries, exposures, risk, yanks, and freezes. `storage.py` commits state and responses
together and handles snapshots. `policy.py` selects the day's upgrades. The dashboard
reads the API, and `sample.py` loads example records through the API.
