# Exposure Stage 1

From this folder, build and start the service with Docker.

```sh
docker build -t exposure:stage-1 . && docker run --name exposure-stage-1 --cpus 2 --memory 3g -p 8080:8080 -v exposure-stage-1-data:/data exposure:stage-1
```

Read `http://localhost:8080/health` to check readiness. Set `PORT` and the container side of
the published port mapping to use another port. Add `-e EXPOSURE_POLICY=baseline` to
`docker run` to use the specification's starting policy. The default is `candidate`.

SQLite keeps committed state in `/data/exposure.sqlite3`. The named volume preserves state
when the container is replaced. `/_test/reset` initializes the test service. The opaque
documents from `GET /_test/export` include test credentials and should be handled as state
backups. Submit the document unchanged to `POST /_test/import`.

Run all unit tests after building the image.

```sh
docker run --rm exposure:stage-1 python -m unittest discover -s tests -v
```

`server.py` serves HTTP. `validation.py` validates request shapes and values. `core.py`
handles caller permissions, retry precedence, deployments, exposures and risk. `storage.py`
commits state and retry responses together and handles snapshots. `policy.py` selects the
upgrades for one daily plan.
