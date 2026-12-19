# Ollama monitor

The monitor forwards native Ollama inference requests, records measurements in
SQLite and exposes Prometheus metrics. It also provides an optional periodic
benchmark and a terminal dashboard for historical measurements.

| File | Responsibility |
| --- | --- |
| `main.py` | Command-line entry point |
| `proxy.py` | Ollama request forwarding and HTTP endpoints |
| `metrics.py` | Prometheus metrics |
| `storage.py` | SQLite measurement storage |
| `dashboard.py` | Terminal dashboard |
| `collectors/ollama.py` | Periodic benchmark and throughput calculation |

## Run

The [local Ollama stack](../../deploy/local-ollama/README.md) builds the monitor
image and starts it with Ollama, LiteLLM, Prometheus and Grafana. Follow that
guide for configuration and dashboard commands.

From the repository root, build the monitor image independently with:

```sh
docker build -t ollama-monitor:local code/ollama_monitor/
```
