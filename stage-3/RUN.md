# Run Exposure Stage 3

From this directory, build and start the service with Docker.

```sh
docker build -t exposure-stage-3 . && docker run -d --name exposure-stage-3 -p 8080:8080 -e PORT=8080 exposure-stage-3
```

Check readiness with `curl -f http://localhost:8080/health`. The service binds all
interfaces on the port given by `PORT`.

Open `/dashboard` on the same origin and submit the operations token to view the fleet.

`docker restart exposure-stage-3` retains the service state. To keep state after
removing the container, add `-v exposure-stage-3-data:/service/state` to the run
command. The test export and import endpoints transfer state between instances.
To continue from Stage 2, submit its export document to the Stage 3 import endpoint.
Historical reads with `as_of` begin at the imported service’s last accepted day.
