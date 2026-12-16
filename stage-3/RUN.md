# Exposure Stage 3

From this folder, build and start the service with Docker.

```sh
docker build -t exposure:stage-3 . && docker run --name exposure-stage-3 --cpus 2 --memory 3g -p 8080:8080 -v exposure-stage-3-data:/data exposure:stage-3
```

Read `http://localhost:8080/health` to check readiness. Set `PORT` and the container side of
the published port mapping to use another port. Add `-e EXPOSURE_POLICY=baseline` to
`docker run` to use the specification's starting policy. The default is `candidate`.

In a second terminal, load the sample fleet into the running service. This replaces the
service's current state.

```sh
docker exec exposure-stage-3 python /app/sample.py
```

Copy the protected access file out of the container.

```sh
docker cp exposure-stage-3:/tmp/exposure-sample-access ./exposure-sample-access
```

Open `http://localhost:8080/dashboard`, enter the ops token from the file, and select
**Open dashboard**. When the published port and `PORT` differ, pass `--host-port` with
the published port to `sample.py` so it prints the address to open.

SQLite keeps committed state in `/data/exposure.sqlite3`. The named volume preserves state
when the container is replaced. `/_test/reset` initializes the test service. The opaque
documents from `GET /_test/export` include test credentials and should be handled as state
backups. Submit the document unchanged to `POST /_test/import`. Stage 1 and Stage 2
exports are also accepted. Releases in those exports require nothing. The service puts
Stage 1 packages in `plain` and retains the original bytes of completed replies.
Stage 1 imports reconstruct earlier fleet history from accepted requests. After a Stage 2
import, historical reads start at the imported day.

Run all unit tests after building the image.

```sh
docker run --rm exposure:stage-3 python -m unittest discover -s tests -v
```

`server.py` serves the HTTP API and dashboard assets. `validation.py` checks request
shapes, and `versions.py` defines version equality and ordering. `core.py` handles access,
retries, dependency provenance, exposures, risk, yanks, and freezes. `history.py` reads
sealed day-end states and retrieves historical deployments from the retry ledger.
`storage.py` commits state and responses together and handles snapshots. `policy.py`
selects the day's upgrades, and `dependency_plan.py` checks and searches for simultaneous
upgrade bundles. The dashboard reads the API, and `sample.py` loads examples.
