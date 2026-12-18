# Stage 3 Exposure API and dashboard

From this directory, build and start the service with Docker.

```sh
docker build -t exposure-stage3 . && docker run -d --name exposure-stage3 -p 127.0.0.1:8080:8080 exposure-stage3
```

The service listens on the container's `PORT`, which defaults to `8080`. `GET /health` returns
200 when the database is ready. `docker restart exposure-stage3` preserves the database in the
container's `/data` directory. Mount a named volume at `/data` to retain it across container
replacement.

To select the starting planner, pass `-e EXPOSURE_POLICY=baseline` to `docker run`. The default
is `optimized`.

Load the demonstration fleet into the running service. The sample resets its state and prints the
dashboard URL and a generated demo ops token. Paste the token into the dashboard to open the fleet.

```sh
docker exec exposure-stage3 python sample_data.py
```

Run the unit tests after building the image.

```sh
docker run --rm exposure-stage3 python -m unittest discover -v
```

## Code map

- `app.py` serves the dashboard and coordinates API authorization, validation and retries.
- `validation.py` validates request fields and ranges using the order in `versioning.py`.
- `store.py` manages SQLite state, including requirements and imports from Stages 1 and 2.
- `historical.py` reads deployment changes and exposure intervals and stores daily risk buckets.
- `provenance.py` finds installed top-level packages that reach each exposure.
- `planner.py` chooses upgrades from a consistent snapshot and counts shared maintenance slots.
- `dashboard.html`, `dashboard.css` and `dashboard.js` implement the operations page.
- `sample_data.py` populates a running service using its HTTP API.
