# Local Ollama monitoring

The Compose stack builds the custom monitor from [code/ollama_monitor](../../code/ollama_monitor/README.md).

Start the stack from this directory with `docker compose up -d --build`.

Applications use the authenticated LiteLLM endpoint at `http://localhost:4000` with model `local-llm`. LiteLLM forwards inference requests through the monitor to Ollama.

## Dashboard

Open [Grafana](http://localhost:3000/d/local-ollama/local-ollama) and sign in as `admin`. The initial password is `admin` unless `GRAFANA_ADMIN_PASSWORD` was set in `.env` before the first startup. Grafana prompts you to change the default password on first login.

The provisioned dashboard contains tokens per second, native Ollama response latency, generated tokens, and request counts by outcome. Prometheus scrapes the monitor and LiteLLM every five seconds. Its web UI is available at [localhost:9090](http://localhost:9090).

Measurements come from completed inference requests. The latest-value charts hold their most recent measurement during idle periods. Counters track all completed requests and generated tokens, including activity between scrapes.

Prometheus, Grafana, and the terminal dashboard's SQLite history use named Docker volumes.

## Terminal dashboard

```bash
docker compose exec monitor python main.py dashboard
```

Use `--metric response_latency_seconds` or `--metric generated_tokens` to select a different chart. Use `--source ollama/qwen3:4b` to see historical periodic benchmark measurements. The default dashboard shows real traffic.

The optional benchmark runs only when explicitly started with `docker compose exec monitor python main.py collect`. It sends a bounded request every ten minutes until stopped with Ctrl+C.
