# Stage 1 Exposure API

From this directory, build and start the service with Docker.

```sh
docker build -t exposure-stage1 . && docker run -d --name exposure-stage1 -p 127.0.0.1:8080:8080 exposure-stage1
```

The service listens on the container's `PORT`, which defaults to `8080`. `GET /health` returns
200 when the database is ready. `docker restart exposure-stage1` preserves the database in the
container's `/data` directory. Mount a named volume at `/data` to retain it across container
replacement.

To select the starting planner, pass `-e EXPOSURE_POLICY=baseline` to `docker run`. The default
is `optimized`.

Load a demonstration deployment, two releases and one exposure. The sample resets the service
and saves the randomly generated bearer tokens in an owner-readable file in the container.

```sh
docker exec exposure-stage1 python sample_data.py
```

To use the local sample tokens, copy `/data/sample-access.json` out of the container and select
the role for the API request. Keep that file private.

Run the unit tests after building the image.

```sh
docker run --rm exposure-stage1 python -m unittest discover -v
```

## Code map

- `app.py` routes HTTP requests and coordinates authorization, validation and idempotency.
- `validation.py` validates request fields and compares numeric versions and ranges.
- `store.py` manages SQLite state, exposure transitions, summary and portable state transfer.
- `planner.py` chooses upgrades from a consistent snapshot.
- `sample_data.py` populates a running service using its HTTP API.
