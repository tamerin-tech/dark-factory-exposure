# Stage 4 Exposure API and dashboard

From this directory, build and start the service with Docker.

```sh
docker build -t exposure-stage4 . && docker run -d --name exposure-stage4 -p 127.0.0.1:8080:8080 exposure-stage4
```

The service listens on the container's `PORT`, which defaults to `8080`. `GET /health` returns
200 when the database is ready. `docker restart exposure-stage4` preserves the database in the
container's `/data` directory. Mount a named volume at `/data` to retain it across container
replacement.

To select the starting planner, pass `-e EXPOSURE_POLICY=baseline` to `docker run`. The default
is `optimized`.

Load the demonstration fleet into the running service. The sample resets its state and prints the
dashboard URL and a generated demo ops token. Paste the token into the dashboard to open the fleet.
Use the history controls to select the day to read and the day when the information was known.

```sh
docker exec exposure-stage4 python sample_data.py
```

Run the unit tests after building the image.

```sh
docker run --rm exposure-stage4 python -m unittest discover -v
```

## Code map

- `app.py` serves the dashboard and coordinates API authorization, validation and retries.
- `validation.py` validates request fields and ranges using the order in `versioning.py`.
- `store.py` manages SQLite state, including advisory revisions, risk acceptances and imports from Stages 1 through 3.
- `historical.py` reads effective deployment and exposure state and stores daily risk buckets.
- `timeline.py` tracks accepted order, repairs intervals after a late scan and records risk acceptances.
- `provenance.py` finds installed top-level packages that reach each exposure.
- `planner.py` and `dependency_solver.py` choose upgrades from a consistent snapshot, enforce requirements and count shared maintenance slots.
- `dashboard.html`, `dashboard.css` and `dashboard.js` implement the operations page.
- `sample_data.py` populates a running service using its HTTP API.
