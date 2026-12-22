"""
metrics.py - Scheduling Metrics Calculator

Computes standard performance metrics from a SchedulingResult:

    Average Turnaround Time  - mean time from arrival to completion
    Average Waiting Time     - mean time spent in the ready queue
    Average Response Time    - mean time from arrival to first CPU burst
    CPU Utilisation           - % of total time the CPU was executing
    Throughput               - processes completed per time unit
"""

from dataclasses import dataclass
from typing import List, Optional

from .scheduler import SchedulingResult


@dataclass
class MetricsReport:
    """Container for computed scheduling metrics."""
    algorithm_name: str
    avg_turnaround_time: float
    avg_waiting_time: float
    avg_response_time: float
    cpu_utilisation: float          # percentage 0-100
    throughput: float               # processes per time unit
    total_time: int
    num_processes: int


class SchedulerMetrics:
    """Calculate and compare scheduling algorithm performance."""

    @staticmethod
    def calculate(result: SchedulingResult) -> MetricsReport:
        """Derive a MetricsReport from a completed SchedulingResult."""
        procs = result.completed_processes
        n = len(procs)
        if n == 0:
            return MetricsReport(
                algorithm_name=result.algorithm_name,
                avg_turnaround_time=0,
                avg_waiting_time=0,
                avg_response_time=0,
                cpu_utilisation=0,
                throughput=0,
                total_time=0,
                num_processes=0,
            )

        total_turnaround = sum(
            p.turnaround_time for p in procs if p.turnaround_time is not None
        )
        total_waiting = sum(p.waiting_time for p in procs)
        total_response = sum(
            p.response_time for p in procs if p.response_time is not None
        )

        # CPU busy time = sum of burst times
        total_burst = sum(p.burst_time for p in procs)
        total_time = result.total_time if result.total_time > 0 else 1

        return MetricsReport(
            algorithm_name=result.algorithm_name,
            avg_turnaround_time=total_turnaround / n,
            avg_waiting_time=total_waiting / n,
            avg_response_time=total_response / n,
            cpu_utilisation=(total_burst / total_time) * 100,
            throughput=n / total_time,
            total_time=total_time,
            num_processes=n,
        )

    @staticmethod
    def compare(reports: List[MetricsReport]) -> str:
        """Return a formatted comparison table of multiple metrics reports."""
        if not reports:
            return "No reports to compare."

        header = (
            f"{'Algorithm':<40} {'Avg TAT':>8} {'Avg WT':>8} "
            f"{'Avg RT':>8} {'CPU %':>7} {'Thruput':>8}"
        )
        sep = "-" * len(header)
        lines = [sep, header, sep]

        for r in reports:
            lines.append(
                f"{r.algorithm_name:<40} {r.avg_turnaround_time:>8.2f} "
                f"{r.avg_waiting_time:>8.2f} {r.avg_response_time:>8.2f} "
                f"{r.cpu_utilisation:>6.1f}% {r.throughput:>8.4f}"
            )
        lines.append(sep)

        # Highlight best in each category
        best_tat = min(reports, key=lambda r: r.avg_turnaround_time)
        best_wt = min(reports, key=lambda r: r.avg_waiting_time)
        best_rt = min(reports, key=lambda r: r.avg_response_time)
        best_cpu = max(reports, key=lambda r: r.cpu_utilisation)
        best_tp = max(reports, key=lambda r: r.throughput)

        lines.append("")
        lines.append("Best performers:")
        lines.append(f"  Lowest Avg Turnaround: {best_tat.algorithm_name} ({best_tat.avg_turnaround_time:.2f})")
        lines.append(f"  Lowest Avg Waiting:    {best_wt.algorithm_name} ({best_wt.avg_waiting_time:.2f})")
        lines.append(f"  Lowest Avg Response:   {best_rt.algorithm_name} ({best_rt.avg_response_time:.2f})")
        lines.append(f"  Highest CPU Util:      {best_cpu.algorithm_name} ({best_cpu.cpu_utilisation:.1f}%)")
        lines.append(f"  Highest Throughput:    {best_tp.algorithm_name} ({best_tp.throughput:.4f})")

        return "\n".join(lines)
