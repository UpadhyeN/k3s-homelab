# Home lab

## what
The goal is to simulate edge devices using k3d. Keep everything lightweight, secure and possible open source baremetal.

![Main_idea](./images/main_idea.png)

## Run the hello world API locally

### Using the dev container

1. Start Docker and open this repository in VS Code with the Dev Containers extension installed.
2. Run **Dev Containers: Rebuild and Reopen in Container** from the Command Palette. Rebuild an existing container to install Go.
3. In the container terminal, check Go and start the API from the repository root:

   ```sh
   go version
   cd code
   go run .
   ```

The dev container includes Go 1.27.4 and forwards API port 8080 to your machine.

### Using Go on your machine

Install Go 1.22 or newer and make sure `go` is on your PATH. From the repository root:

```sh
cd code
go run .
```

### Call the API and run tests

With the service running, open `http://localhost:8080/` in your browser or run this in another terminal:

```sh
curl http://localhost:8080/
```

The response is `hello world` (HTTP 200, plain text, without a trailing newline). Stop the server with Ctrl+C. Port 8080 must be available; if VS Code selects a different forwarded host port, use the address shown in its **Ports** panel.

Run the tests from `code/`:

```sh
go test ./...
```

See [the API README](code/README.md) for the full endpoint behavior and [the handoff](code/HANDOFF.md) for the implementation and agent summaries.
