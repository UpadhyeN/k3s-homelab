# Hello world examples

## Python agent with local Ollama

Requires Python 3.10 or newer and a running Ollama server. The example uses
`qwen3:4b`, which is already installed in your `ollama` Docker container.
It exposes a Python `say_hello` function to the model, executes the requested
tool call, and sends the result back for the final reply.

From the repository root, create and activate a virtual environment and install
the Python library:

```sh
cd code
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
```

On Ubuntu, if environment creation reports that `ensurepip` is missing, install
the venv package matching your Python version (for example,
`sudo apt install python3.14-venv` for Python 3.14), then retry.

Check Ollama and run the agent from `code/`:

```sh
docker ps
docker exec ollama ollama list
python hello_agent.py
python hello_agent.py Nachiket
```

Example output for `python hello_agent.py` (the final wording can vary):

```text
Tool result: Hello, world!
Hello, world!
```

The default server is `http://127.0.0.1:11434`, matching the published port in
your Docker setup. The Python package is a client; the model runs in the
existing container. No API key is needed.

To use another server or model:

```sh
OLLAMA_HOST=http://127.0.0.1:11434 OLLAMA_MODEL=qwen3:4b python hello_agent.py
```

The selected model must be installed on that server and support tool calling.
If the model is missing, run `docker exec ollama ollama pull qwen3:4b`.
If running Python inside a dev container or a separate WSL environment,
`127.0.0.1` may refer to that environment; set `OLLAMA_HOST` to the reachable
Docker host address. The current Docker port binding only accepts connections
through the Docker host's loopback interface.

Run `deactivate` to leave the virtual environment. The `.venv/` directory is
ignored by Git.

## Go HTTP API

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
