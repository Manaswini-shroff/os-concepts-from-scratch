"""
visualizer.py - Terminal Visualization of CPU Scheduling

Uses the `rich` library to render:
    - Colour-coded Gantt charts showing which process runs at each tick
    - Per-process metrics in a summary table
    - Side-by-side algorithm comparison

Falls back to plain-text output when rich is not installed.
"""

from typing import List, Optional

from .scheduler import SchedulingResult
from .metrics import SchedulerMetrics, MetricsReport

# Graceful degradation if rich is not installed
try:
    from rich.console import Console
    from rich.table import Table
    from rich.text import Text
    from rich.panel import Panel
    HAS_RICH = True
except ImportError:
    HAS_RICH = False

# Colour palette for up to 12 processes
COLOURS = [
    "bright_red", "bright_green", "bright_blue", "bright_yellow",
    "bright_magenta", "bright_cyan", "red", "green",
    "blue", "yellow", "magenta", "cyan",
]


def _pid_colour(pid: int) -> str:
    return COLOURS[(pid - 1) % len(COLOURS)]


class SchedulerVisualizer:
    """Render scheduling results in the terminal."""

    def __init__(self):
        self.console = Console() if HAS_RICH else None

    # ----------------------------------------------------------------
    #  Gantt chart
    # ----------------------------------------------------------------

    def gantt_chart(self, result: SchedulingResult) -> None:
        """Display a horizontal Gantt chart for a scheduling result."""
        if HAS_RICH:
            self._gantt_rich(result)
        else:
            self._gantt_plain(result)

    def _gantt_rich(self, result: SchedulingResult) -> None:
        console = self.console
        console.print()
        console.print(Panel(f"[bold]{result.algorithm_name}[/bold]", expand=False))

        if not result.execution_order:
            console.print("  (no execution data)")
            return

        # Build a row of coloured blocks
        bar = Text()
        for pid, start, end in result.execution_order:
            label = f" P{pid} "
            width = max(end - start, 1)
            segment = label.center(width * 2)
            bar.append(segment, style=f"bold white on {_pid_colour(pid)}")

        console.print("  ", bar)

        # Time ruler
        total = result.total_time
        ruler = Text()
        for t in range(total + 1):
            ruler.append(f"{t:<2}")
        console.print("  ", ruler, style="dim")
        console.print()

    def _gantt_plain(self, result: SchedulingResult) -> None:
        print(f"\n--- {result.algorithm_name} ---")
        if not result.execution_order:
            print("  (no execution data)")
            return

        bar = ""
        for pid, start, end in result.execution_order:
            width = max(end - start, 1)
            segment = f"P{pid}".center(width * 2)
            bar += f"[{segment}]"
        print(f"  {bar}")

        total = result.total_time
        ruler = "".join(f"{t:<2}" for t in range(total + 1))
        print(f"  {ruler}")
        print()

    # ----------------------------------------------------------------
    #  Summary table
    # ----------------------------------------------------------------

    def summary_table(self, result: SchedulingResult) -> None:
        """Display per-process metrics in a table."""
        if HAS_RICH:
            self._summary_rich(result)
        else:
            self._summary_plain(result)

    def _summary_rich(self, result: SchedulingResult) -> None:
        table = Table(title=f"Process Metrics - {result.algorithm_name}")
        table.add_column("PID", justify="center")
        table.add_column("Name", justify="center")
        table.add_column("Arrival", justify="right")
        table.add_column("Burst", justify="right")
        table.add_column("Start", justify="right")
        table.add_column("Finish", justify="right")
        table.add_column("Turnaround", justify="right")
        table.add_column("Waiting", justify="right")
        table.add_column("Response", justify="right")

        for p in sorted(result.completed_processes, key=lambda x: x.pid):
            table.add_row(
                str(p.pid), p.name,
                str(p.arrival_time), str(p.burst_time),
                str(p.start_time), str(p.completion_time),
                str(p.turnaround_time), str(p.waiting_time),
                str(p.response_time),
                style=_pid_colour(p.pid),
            )

        self.console.print(table)

    def _summary_plain(self, result: SchedulingResult) -> None:
        print(f"\nProcess Metrics - {result.algorithm_name}")
        header = (
            f"{'PID':>4} {'Name':>5} {'Arr':>4} {'Burst':>6} "
            f"{'Start':>6} {'Finish':>7} {'TAT':>4} {'Wait':>5} {'Resp':>5}"
        )
        print(header)
        print("-" * len(header))
        for p in sorted(result.completed_processes, key=lambda x: x.pid):
            print(
                f"{p.pid:>4} {p.name:>5} {p.arrival_time:>4} {p.burst_time:>6} "
                f"{p.start_time:>6} {p.completion_time:>7} "
                f"{p.turnaround_time:>4} {p.waiting_time:>5} {p.response_time:>5}"
            )

    # ----------------------------------------------------------------
    #  Comparison table
    # ----------------------------------------------------------------

    def comparison_table(self, reports: List[MetricsReport]) -> None:
        """Side-by-side algorithm comparison."""
        if HAS_RICH:
            self._comparison_rich(reports)
        else:
            print(SchedulerMetrics.compare(reports))

    def _comparison_rich(self, reports: List[MetricsReport]) -> None:
        table = Table(title="Algorithm Comparison")
        table.add_column("Algorithm", min_width=30)
        table.add_column("Avg TAT", justify="right")
        table.add_column("Avg Wait", justify="right")
        table.add_column("Avg Resp", justify="right")
        table.add_column("CPU Util", justify="right")
        table.add_column("Throughput", justify="right")

        for r in reports:
            table.add_row(
                r.algorithm_name,
                f"{r.avg_turnaround_time:.2f}",
                f"{r.avg_waiting_time:.2f}",
                f"{r.avg_response_time:.2f}",
                f"{r.cpu_utilisation:.1f}%",
                f"{r.throughput:.4f}",
            )

        self.console.print(table)

        # Highlight best
        best_wt = min(reports, key=lambda r: r.avg_waiting_time)
        self.console.print(
            f"\n  [bold green]Best avg waiting time:[/bold green] "
            f"{best_wt.algorithm_name} ({best_wt.avg_waiting_time:.2f})"
        )
