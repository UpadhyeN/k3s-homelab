import sqlite3
import statistics
import time
from datetime import datetime, timezone

import plotext as plt
from rich.console import Console, Group
from rich.live import Live
from rich.panel import Panel
from rich.table import Table
from rich.text import Text

import storage


def history_chart(samples: list[tuple[float, float]], metric: str, console: Console) -> Text:
    timestamps, values = zip(*samples)
    first = timestamps[0]
    positions = [(timestamp - first) / 60 for timestamp in timestamps]
    last = positions[-1]
    ticks = [last * index / 4 for index in range(5)] if last else [0]
    tick_format = "%m-%d %H:%M" if last >= 1440 else "%H:%M"
    labels = [datetime.fromtimestamp(first + tick * 60, timezone.utc).strftime(tick_format) for tick in ticks]

    plt.clear_figure()
    plt.theme("clear")
    plt.plot_size(max(20, console.width - 4), min(18, max(8, console.height - 12)))
    plt.title(f"{metric.replace('_', ' ').capitalize()} history")
    plt.xlabel("Time (UTC)")
    plt.xticks(ticks, labels)
    plt.plot(positions, values, marker="dot", color="cyan")
    return Text.from_ansi(plt.build().rstrip("\n"))


def render(
    connection: sqlite3.Connection, source: str, metric: str, hours: int, console: Console
) -> Panel:
    last_attempt = storage.status(connection, source)
    samples = storage.history(connection, source, metric, time.time() - hours * 3600)
    details = Text(f"{source}  |  Last {hours}h  |  {metric.replace('_', ' ')}\n")
    if last_attempt is None:
        details.append("Waiting for the first measurement", style="yellow")
    else:
        timestamp, error = last_attempt
        checked_at = datetime.fromtimestamp(timestamp, timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
        details.append(f"Last check {checked_at}  ")
        if error:
            details.append(f"FAILED — {error}", style="red")
        else:
            details.append("OK", style="green")

    if not samples:
        return Panel(Group(details, Text("No measurements in this time range.")), title="Model monitor")

    values = [value for _, value in samples]
    summary = Table(expand=True, box=None, show_edge=False)
    for name in ("Latest", "Average", "Minimum", "Maximum", "Samples"):
        summary.add_column(name, justify="right")
    summary.add_row(
        f"{values[-1]:.2f}",
        f"{statistics.mean(values):.2f}",
        f"{min(values):.2f}",
        f"{max(values):.2f}",
        str(len(values)),
    )
    return Panel(
        Group(details, summary, history_chart(samples, metric, console)),
        title="Model monitor",
        subtitle="Refreshes every 5 seconds | Ctrl+C to close",
    )


def show(connection: sqlite3.Connection, source: str, metric: str, hours: int, once: bool) -> None:
    console = Console()
    if once or not console.is_terminal:
        console.print(render(connection, source, metric, hours, console))
        return

    with Live(console=console, screen=True, auto_refresh=False) as live:
        while True:
            live.update(render(connection, source, metric, hours, console), refresh=True)
            time.sleep(5)
