# Hello world API

Requires Go 1.22 or newer. Uses only the Go standard library.

The repository's dev container includes Go 1.27.4, the VS Code Go extension, and port forwarding for 8080. Open the repository in VS Code and run **Dev Containers: Rebuild and Reopen in Container** to pick up these settings. Alternatively, use Go installed on your machine. See the [repository README](../README.md#run-the-hello-world-api-locally) for setup instructions.

From the repository root, start the service:

```sh
cd code
go run .
```

In another terminal:

```sh
curl http://localhost:8080/
```

`GET /` returns `hello world` as plain text with status 200 and no trailing newline. Query parameters do not change the response. Other methods on `/` return 405 with `Allow: GET`; unknown paths return 404.

You can also open `http://localhost:8080/` in a browser. Stop the server with Ctrl+C. Port 8080 must be available; in a dev container, check VS Code's **Ports** panel if it assigns a different forwarded host port.

Run the tests from `code/`:

```sh
go test ./...
```

The three `*-agent-summary.md` files record the requirements, testing, and coding agents' work. The agreed API contract is in `communication/requirements.md`.
