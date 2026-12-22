"""
demo_scheduler.py - Compare all scheduling algorithms on the same workload

Creates a set of 8 processes with varying arrival and burst times, runs every
scheduling algorithm, and displays Gantt charts and a comparison summary.

Usage:
    python -m src.process_scheduler.demo_scheduler
"""

import sys
import os

# Allow running from project root
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))

from src.process_scheduler.process import create_process_set
from src.process_scheduler.scheduler import (
    FCFSScheduler,
    SJFScheduler,
    SRTFScheduler,
    RoundRobinScheduler,
    PriorityScheduler,
    MLFQScheduler,
)
from src.process_scheduler.metrics import SchedulerMetrics
from src.process_scheduler.visualizer import SchedulerVisualizer


def main():
    processes = create_process_set()

    print("=" * 60)
    print("    CPU Scheduling Algorithm Comparison Demo")
    print("=" * 60)
    print("\nProcess set:")
    print(f"  {'PID':<5} {'Name':<6} {'Arrival':<8} {'Burst':<6} {'Priority':<8}")
    print(f"  {'-'*5} {'-'*6} {'-'*8} {'-'*6} {'-'*8}")
    for p in processes:
        print(f"  {p.pid:<5} {p.name:<6} {p.arrival_time:<8} "
              f"{p.burst_time:<6} {p.priority:<8}")

    # Instantiate all schedulers
    schedulers = [
        FCFSScheduler(),
        SJFScheduler(),
        SRTFScheduler(),
        RoundRobinScheduler(quantum=3),
        PriorityScheduler(preemptive=True),
        MLFQScheduler(quanta=(2, 4, 8), boost_interval=20),
    ]

    viz = SchedulerVisualizer()
    reports = []

    for sched in schedulers:
        result = sched.schedule(processes)
        report = SchedulerMetrics.calculate(result)
        reports.append(report)

        viz.gantt_chart(result)
        viz.summary_table(result)

    # Final comparison
    print("\n" + "=" * 60)
    print("    Summary Comparison")
    print("=" * 60)
    viz.comparison_table(reports)

    # Plain-text fallback comparison
    print("\n" + SchedulerMetrics.compare(reports))


if __name__ == "__main__":
    main()
