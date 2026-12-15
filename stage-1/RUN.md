# Run Exposure Stage 1

From this directory, build and start the service with Docker.

```sh
docker build -t exposure-stage-1 . && docker run -d --name exposure-stage-1 -p 8080:8080 -e PORT=8080 exposure-stage-1
```

Check readiness with `curl -f http://localhost:8080/health`. The service binds all
interfaces on the port given by `PORT`.

`docker restart exposure-stage-1` retains the service state. To keep state after
removing the container, add `-v exposure-stage-1-data:/service/state` to the run
command. The test export and import endpoints transfer state between instances.
