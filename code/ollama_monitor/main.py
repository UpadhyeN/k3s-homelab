import argparse
import logging
import os
import time
from contextlib import closing

from collectors import ollama
import storage


def collect(connection) -> None:
    url = os.environ.get("OLLAMA_URL", "http://ollama:11434")
    model = os.environ.get("OLLAMA_MODEL", "qwen3:4b")
    interval = int(os.environ.get("MONITOR_INTERVAL_SECONDS", "600"))
    timeout = int(os.environ.get("MONITOR_TIMEOUT_SECONDS", "180"))
    if interval <= 0 or timeout <= 0:
        raise ValueError("Collection interval and timeout must be positive")

    source = f"ollama/{model}"
    logging.info("Collecting %s every %s seconds", source, interval)
    while True:
        started = time.monotonic()
        try:
            measurements = ollama.collect(url, model, timeout)
        except (OSError, ValueError) as error:
            storage.record_collection(connection, source, time.time(), {}, str(error))
            logging.warning("Benchmark failed for %s: %s", source, error)
        else:
            storage.record_collection(connection, source, time.time(), measurements)
            logging.info("%s: %s", source, measurements)

        time.sleep(max(0, interval - (time.monotonic() - started)))


def positive_int(text: str) -> int:
    value = int(text)
    if value <= 0:
        raise argparse.ArgumentTypeError("must be positive")
    return value


def main() -> None:
    parser = argparse.ArgumentParser(description="Local Ollama metric monitor")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("proxy", help="Forward Ollama requests and expose metrics")
    commands.add_parser("collect", help="Run periodic benchmarks")
    dashboard_parser = commands.add_parser("dashboard", help="View stored measurements")
    dashboard_parser.add_argument("--metric", default="tokens_per_second")
    dashboard_parser.add_argument("--source", default=f"ollama-live/{os.environ.get('OLLAMA_MODEL', 'qwen3:4b')}")
    dashboard_parser.add_argument("--hours", type=positive_int, default=24)
    dashboard_parser.add_argument("--once", action="store_true", help="Print one snapshot and exit")
    args = parser.parse_args()

    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    db_path = os.environ.get("MONITOR_DB_PATH", "/data/metrics.sqlite3")
    try:
        if args.command == "proxy":
            from proxy import run

            run(os.environ.get("OLLAMA_URL", "http://ollama:11434"), db_path,
                os.environ.get("OLLAMA_MODEL", "qwen3:4b"))
            return
        with closing(storage.open_database(db_path)) as connection:
            if args.command == "collect":
                collect(connection)
            else:
                from dashboard import show

                show(connection, args.source, args.metric, args.hours, args.once)
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
