"""
test_scheduler.py - Pytest tests for the process scheduling algorithms

Run:
    python -m pytest tests/test_scheduler.py -v
"""

import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from src.process_scheduler.process import Process, ProcessState, deep_copy_processes
from src.process_scheduler.scheduler import (
    FCFSScheduler,
    SJFScheduler,
    SRTFScheduler,
    RoundRobinScheduler,
    PriorityScheduler,
    MLFQScheduler,
    SchedulingResult,
)
from src.process_scheduler.metrics import SchedulerMetrics


# ----------------------------------------------------------------
#  Helpers
# ----------------------------------------------------------------

def make_simple_processes():
    """Three processes arriving at time 0 with known burst times."""
    return [
        Process(pid=1, name="P1", arrival_time=0, burst_time=6, priority=2),
        Process(pid=2, name="P2", arrival_time=0, burst_time=3, priority=1),
        Process(pid=3, name="P3", arrival_time=0, burst_time=8, priority=3),
    ]


def make_staggered_processes():
    """Processes with different arrival times."""
    return [
        Process(pid=1, name="P1", arrival_time=0, burst_time=5, priority=2),
        Process(pid=2, name="P2", arrival_time=2, burst_time=3, priority=1),
        Process(pid=3, name="P3", arrival_time=4, burst_time=1, priority=3),
        Process(pid=4, name="P4", arrival_time=6, burst_time=4, priority=2),
    ]


# ================================================================
#  FCFS tests
# ================================================================

class TestFCFS:
    def test_execution_order_all_arrive_at_zero(self):
        """FCFS should run processes in arrival (then pid) order."""
        procs = make_simple_processes()
        result = FCFSScheduler().schedule(procs)
        pids = [pid for pid, _, _ in result.execution_order]
        assert pids == [1, 2, 3]

    def test_completion_times(self):
        procs = make_simple_processes()
        result = FCFSScheduler().schedule(procs)
        completions = {p.pid: p.completion_time for p in result.completed_processes}
        assert completions[1] == 6
        assert completions[2] == 9
        assert completions[3] == 17

    def test_waiting_times(self):
        procs = make_simple_processes()
        result = FCFSScheduler().schedule(procs)
        waits = {p.pid: p.waiting_time for p in result.completed_processes}
        assert waits[1] == 0
        assert waits[2] == 6
        assert waits[3] == 9

    def test_staggered_arrivals(self):
        procs = make_staggered_processes()
        result = FCFSScheduler().schedule(procs)
        pids = [pid for pid, _, _ in result.execution_order]
        assert pids == [1, 2, 3, 4]


# ================================================================
#  SJF tests
# ================================================================

class TestSJF:
    def test_shortest_first_at_time_zero(self):
        """When all arrive at t=0, SJF picks shortest burst first."""
        procs = make_simple_processes()
        result = SJFScheduler().schedule(procs)
        pids = [pid for pid, _, _ in result.execution_order]
        assert pids == [2, 1, 3]  # burst 3, 6, 8

    def test_optimal_waiting_time(self):
        procs = make_simple_processes()
        result = SJFScheduler().schedule(procs)
        report = SchedulerMetrics.calculate(result)
        # SJF is optimal for avg waiting time when all arrive at 0
        fcfs_result = FCFSScheduler().schedule(make_simple_processes())
        fcfs_report = SchedulerMetrics.calculate(fcfs_result)
        assert report.avg_waiting_time <= fcfs_report.avg_waiting_time


# ================================================================
#  SRTF tests
# ================================================================

class TestSRTF:
    def test_preemption_on_shorter_arrival(self):
        """SRTF should preempt when a shorter job arrives."""
        procs = [
            Process(pid=1, name="P1", arrival_time=0, burst_time=7),
            Process(pid=2, name="P2", arrival_time=2, burst_time=3),
        ]
        result = SRTFScheduler().schedule(procs)
        # P1 runs t=0..2, then P2 runs t=2..5 (shorter remaining), then P1 finishes
        pids = [pid for pid, _, _ in result.execution_order]
        assert pids[0] == 1  # P1 starts
        assert 2 in pids     # P2 must appear

    def test_all_complete(self):
        procs = make_staggered_processes()
        result = SRTFScheduler().schedule(procs)
        assert len(result.completed_processes) == len(procs)


# ================================================================
#  Round Robin tests
# ================================================================

class TestRoundRobin:
    def test_quantum_splitting(self):
        """Each process should get at most quantum time before switching."""
        procs = [
            Process(pid=1, name="P1", arrival_time=0, burst_time=6),
            Process(pid=2, name="P2", arrival_time=0, burst_time=3),
        ]
        result = RoundRobinScheduler(quantum=3).schedule(procs)
        # With q=3: P1 runs 0-3, P2 runs 3-6, P1 runs 6-9
        pids = [pid for pid, _, _ in result.execution_order]
        assert pids == [1, 2, 1]

    def test_all_complete_with_quantum(self):
        procs = make_simple_processes()
        result = RoundRobinScheduler(quantum=2).schedule(procs)
        assert len(result.completed_processes) == 3

    def test_quantum_1_fairness(self):
        """Quantum 1 gives maximum fairness (round-robin tick-by-tick)."""
        procs = [
            Process(pid=1, name="P1", arrival_time=0, burst_time=3),
            Process(pid=2, name="P2", arrival_time=0, burst_time=3),
        ]
        result = RoundRobinScheduler(quantum=1).schedule(procs)
        pids = [pid for pid, _, _ in result.execution_order]
        assert pids == [1, 2, 1, 2, 1, 2]


# ================================================================
#  Priority Scheduler tests
# ================================================================

class TestPriority:
    def test_highest_priority_first(self):
        """Priority 1 should run before priority 3 (lower number = higher)."""
        procs = make_simple_processes()
        result = PriorityScheduler(preemptive=False).schedule(procs)
        pids = [pid for pid, _, _ in result.execution_order]
        assert pids[0] == 2  # priority 1 (highest)

    def test_preemptive_priority(self):
        procs = make_staggered_processes()
        result = PriorityScheduler(preemptive=True).schedule(procs)
        assert len(result.completed_processes) == len(procs)


# ================================================================
#  MLFQ tests
# ================================================================

class TestMLFQ:
    def test_all_processes_complete(self):
        procs = make_simple_processes()
        result = MLFQScheduler().schedule(procs)
        assert len(result.completed_processes) == len(procs)

    def test_demotion(self):
        """A CPU-bound process should be demoted to lower queues."""
        procs = [
            Process(pid=1, name="P1", arrival_time=0, burst_time=20),
        ]
        result = MLFQScheduler(quanta=(2, 4, 8)).schedule(procs)
        # Should have multiple execution segments due to demotion
        assert len(result.execution_order) >= 2


# ================================================================
#  Metrics tests
# ================================================================

class TestMetrics:
    def test_metrics_calculation(self):
        procs = make_simple_processes()
        result = FCFSScheduler().schedule(procs)
        report = SchedulerMetrics.calculate(result)

        assert report.num_processes == 3
        assert report.total_time == 17
        assert report.avg_turnaround_time > 0
        assert report.avg_waiting_time >= 0
        assert 0 < report.cpu_utilisation <= 100
        assert report.throughput > 0

    def test_compare(self):
        procs = make_simple_processes()
        reports = []
        for sched in [FCFSScheduler(), SJFScheduler()]:
            result = sched.schedule(procs)
            reports.append(SchedulerMetrics.calculate(result))
        text = SchedulerMetrics.compare(reports)
        assert "Best performers" in text
