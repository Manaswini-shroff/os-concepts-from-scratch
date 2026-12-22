"""
scheduler.py - CPU Scheduling Algorithm Implementations

Implements six classic scheduling algorithms as classes inheriting from
BaseScheduler.  Each scheduler simulates a clock tick-by-tick and records
which process runs at each time unit.

Algorithms:
    FCFS   - First Come First Served (non-preemptive)
    SJF    - Shortest Job First (non-preemptive)
    SRTF   - Shortest Remaining Time First (preemptive SJF)
    RR     - Round Robin (preemptive, configurable quantum)
    Priority - Priority-based (configurable preemptive/non-preemptive)
    MLFQ   - Multi-Level Feedback Queue (3 queues, aging)
"""

from abc import ABC, abstractmethod
from collections import deque
from dataclasses import dataclass, field
from typing import List, Tuple

from .process import Process, ProcessState, deep_copy_processes


@dataclass
class SchedulingResult:
    """Result of running a scheduling algorithm on a set of processes."""
    algorithm_name: str
    execution_order: List[Tuple[int, int, int]] = field(default_factory=list)
    # Each tuple: (pid, start_time, end_time)
    completed_processes: List[Process] = field(default_factory=list)
    total_time: int = 0


class BaseScheduler(ABC):
    """Abstract base class for all schedulers."""

    @abstractmethod
    def schedule(self, processes: List[Process]) -> SchedulingResult:
        """Run the scheduling algorithm and return results."""
        pass

    @abstractmethod
    def get_name(self) -> str:
        """Return human-readable algorithm name."""
        pass


# ====================================================================
#  FCFS - First Come First Served
# ====================================================================

class FCFSScheduler(BaseScheduler):
    """
    Non-preemptive: processes run to completion in arrival order.
    Simple but can cause the convoy effect (short jobs stuck behind long ones).
    """

    def get_name(self) -> str:
        return "FCFS (First Come First Served)"

    def schedule(self, processes: List[Process]) -> SchedulingResult:
        procs = deep_copy_processes(processes)
        procs.sort(key=lambda p: (p.arrival_time, p.pid))
        result = SchedulingResult(algorithm_name=self.get_name())
        time = 0

        for proc in procs:
            if time < proc.arrival_time:
                time = proc.arrival_time  # CPU idle until process arrives

            proc.start_time = time
            proc.response_time = time - proc.arrival_time
            proc.state = ProcessState.RUNNING

            end_time = time + proc.burst_time
            result.execution_order.append((proc.pid, time, end_time))

            proc.completion_time = end_time
            proc.waiting_time = proc.start_time - proc.arrival_time
            proc.remaining_time = 0
            proc.state = ProcessState.TERMINATED
            time = end_time

        result.completed_processes = procs
        result.total_time = time
        return result


# ====================================================================
#  SJF - Shortest Job First (non-preemptive)
# ====================================================================

class SJFScheduler(BaseScheduler):
    """
    Non-preemptive: among arrived processes, pick the one with shortest
    burst time.  Optimal for minimising average waiting time when all jobs
    are known in advance, but causes starvation for long jobs.
    """

    def get_name(self) -> str:
        return "SJF (Shortest Job First)"

    def schedule(self, processes: List[Process]) -> SchedulingResult:
        procs = deep_copy_processes(processes)
        result = SchedulingResult(algorithm_name=self.get_name())
        time = 0
        completed = []
        remaining = list(procs)

        while remaining:
            # Available = arrived and not yet completed
            available = [p for p in remaining if p.arrival_time <= time]
            if not available:
                time = min(p.arrival_time for p in remaining)
                continue

            # Pick shortest burst (tie-break by arrival, then pid)
            available.sort(key=lambda p: (p.burst_time, p.arrival_time, p.pid))
            proc = available[0]
            remaining.remove(proc)

            proc.start_time = time
            proc.response_time = time - proc.arrival_time
            proc.state = ProcessState.RUNNING

            end_time = time + proc.burst_time
            result.execution_order.append((proc.pid, time, end_time))

            proc.completion_time = end_time
            proc.waiting_time = proc.start_time - proc.arrival_time
            proc.remaining_time = 0
            proc.state = ProcessState.TERMINATED
            completed.append(proc)
            time = end_time

        result.completed_processes = completed
        result.total_time = time
        return result


# ====================================================================
#  SRTF - Shortest Remaining Time First (preemptive SJF)
# ====================================================================

class SRTFScheduler(BaseScheduler):
    """
    Preemptive variant of SJF.  At every tick, the process with the
    shortest *remaining* time runs.  Provides the theoretical minimum
    average waiting time but high context-switch overhead.
    """

    def get_name(self) -> str:
        return "SRTF (Shortest Remaining Time First)"

    def schedule(self, processes: List[Process]) -> SchedulingResult:
        procs = deep_copy_processes(processes)
        result = SchedulingResult(algorithm_name=self.get_name())
        time = 0
        completed = []
        remaining = list(procs)
        current_pid = -1
        segment_start = 0

        total_burst = sum(p.burst_time for p in procs)
        max_time = max(p.arrival_time for p in procs) + total_burst

        while len(completed) < len(procs) and time <= max_time:
            available = [p for p in remaining if p.arrival_time <= time]
            if not available:
                # Flush current segment
                if current_pid != -1:
                    result.execution_order.append((current_pid, segment_start, time))
                    current_pid = -1
                time += 1
                continue

            available.sort(key=lambda p: (p.remaining_time, p.arrival_time, p.pid))
            proc = available[0]

            if proc.pid != current_pid:
                if current_pid != -1:
                    result.execution_order.append((current_pid, segment_start, time))
                current_pid = proc.pid
                segment_start = time

            if proc.start_time is None:
                proc.start_time = time
                proc.response_time = time - proc.arrival_time

            proc.state = ProcessState.RUNNING
            proc.remaining_time -= 1
            time += 1

            if proc.remaining_time == 0:
                proc.completion_time = time
                proc.state = ProcessState.TERMINATED
                proc.waiting_time = proc.completion_time - proc.arrival_time - proc.burst_time
                completed.append(proc)
                remaining.remove(proc)
                result.execution_order.append((current_pid, segment_start, time))
                current_pid = -1

        if current_pid != -1:
            result.execution_order.append((current_pid, segment_start, time))

        result.completed_processes = completed
        result.total_time = time
        return result


# ====================================================================
#  Round Robin
# ====================================================================

class RoundRobinScheduler(BaseScheduler):
    """
    Preemptive: each process gets a fixed time quantum.  If it doesn't
    finish, it is moved to the back of the ready queue.  Good for
    interactive/time-sharing systems where responsiveness matters.
    """

    def __init__(self, quantum: int = 3):
        self.quantum = quantum

    def get_name(self) -> str:
        return f"Round Robin (q={self.quantum})"

    def schedule(self, processes: List[Process]) -> SchedulingResult:
        procs = deep_copy_processes(processes)
        procs.sort(key=lambda p: (p.arrival_time, p.pid))
        result = SchedulingResult(algorithm_name=self.get_name())
        time = 0
        queue: deque = deque()
        completed = []
        remaining = list(procs)
        idx = 0  # next process to admit

        # Admit processes arriving at time 0
        while idx < len(remaining) and remaining[idx].arrival_time <= time:
            queue.append(remaining[idx])
            idx += 1

        while queue or idx < len(remaining):
            if not queue:
                time = remaining[idx].arrival_time
                while idx < len(remaining) and remaining[idx].arrival_time <= time:
                    queue.append(remaining[idx])
                    idx += 1

            proc = queue.popleft()

            if proc.start_time is None:
                proc.start_time = time
                proc.response_time = time - proc.arrival_time

            proc.state = ProcessState.RUNNING
            run_time = min(self.quantum, proc.remaining_time)
            start = time
            time += run_time
            proc.remaining_time -= run_time

            result.execution_order.append((proc.pid, start, time))

            # Admit processes that arrived during this quantum
            while idx < len(remaining) and remaining[idx].arrival_time <= time:
                queue.append(remaining[idx])
                idx += 1

            if proc.remaining_time == 0:
                proc.completion_time = time
                proc.state = ProcessState.TERMINATED
                proc.waiting_time = proc.completion_time - proc.arrival_time - proc.burst_time
                completed.append(proc)
            else:
                proc.state = ProcessState.READY
                queue.append(proc)

        result.completed_processes = completed
        result.total_time = time
        return result


# ====================================================================
#  Priority Scheduler
# ====================================================================

class PriorityScheduler(BaseScheduler):
    """
    Priority-based scheduling.  Lower priority number = higher priority.
    Supports both preemptive and non-preemptive modes.
    Risk: starvation of low-priority processes.
    """

    def __init__(self, preemptive: bool = True):
        self.preemptive = preemptive

    def get_name(self) -> str:
        mode = "Preemptive" if self.preemptive else "Non-Preemptive"
        return f"Priority ({mode})"

    def schedule(self, processes: List[Process]) -> SchedulingResult:
        procs = deep_copy_processes(processes)
        result = SchedulingResult(algorithm_name=self.get_name())

        if self.preemptive:
            return self._preemptive(procs, result)
        else:
            return self._non_preemptive(procs, result)

    def _non_preemptive(self, procs, result):
        time = 0
        completed = []
        remaining = list(procs)

        while remaining:
            available = [p for p in remaining if p.arrival_time <= time]
            if not available:
                time = min(p.arrival_time for p in remaining)
                continue

            available.sort(key=lambda p: (p.priority, p.arrival_time, p.pid))
            proc = available[0]
            remaining.remove(proc)

            proc.start_time = time
            proc.response_time = time - proc.arrival_time
            proc.state = ProcessState.RUNNING

            end_time = time + proc.burst_time
            result.execution_order.append((proc.pid, time, end_time))

            proc.completion_time = end_time
            proc.waiting_time = proc.start_time - proc.arrival_time
            proc.remaining_time = 0
            proc.state = ProcessState.TERMINATED
            completed.append(proc)
            time = end_time

        result.completed_processes = completed
        result.total_time = time
        return result

    def _preemptive(self, procs, result):
        time = 0
        completed = []
        remaining = list(procs)
        current_pid = -1
        segment_start = 0
        total_burst = sum(p.burst_time for p in procs)
        max_time = max(p.arrival_time for p in procs) + total_burst

        while len(completed) < len(procs) and time <= max_time:
            available = [p for p in remaining if p.arrival_time <= time]
            if not available:
                if current_pid != -1:
                    result.execution_order.append((current_pid, segment_start, time))
                    current_pid = -1
                time += 1
                continue

            available.sort(key=lambda p: (p.priority, p.arrival_time, p.pid))
            proc = available[0]

            if proc.pid != current_pid:
                if current_pid != -1:
                    result.execution_order.append((current_pid, segment_start, time))
                current_pid = proc.pid
                segment_start = time

            if proc.start_time is None:
                proc.start_time = time
                proc.response_time = time - proc.arrival_time

            proc.state = ProcessState.RUNNING
            proc.remaining_time -= 1
            time += 1

            if proc.remaining_time == 0:
                proc.completion_time = time
                proc.state = ProcessState.TERMINATED
                proc.waiting_time = proc.completion_time - proc.arrival_time - proc.burst_time
                completed.append(proc)
                remaining.remove(proc)
                result.execution_order.append((current_pid, segment_start, time))
                current_pid = -1

        if current_pid != -1:
            result.execution_order.append((current_pid, segment_start, time))

        result.completed_processes = completed
        result.total_time = time
        return result


# ====================================================================
#  MLFQ - Multi-Level Feedback Queue
# ====================================================================

class MLFQScheduler(BaseScheduler):
    """
    Three-level feedback queue:
        Queue 0: highest priority, quantum = 2 (interactive)
        Queue 1: medium priority,  quantum = 4
        Queue 2: lowest priority,  FCFS (batch)

    Rules:
        - New processes enter Queue 0.
        - If a process uses its entire quantum, it is demoted.
        - If a process voluntarily yields (completes), it stays.
        - Periodically boost all processes to Queue 0 (prevents starvation).
    """

    def __init__(self, quanta: tuple = (2, 4, 8), boost_interval: int = 20):
        self.quanta = quanta
        self.boost_interval = boost_interval

    def get_name(self) -> str:
        return f"MLFQ (q={self.quanta}, boost={self.boost_interval})"

    def schedule(self, processes: List[Process]) -> SchedulingResult:
        procs = deep_copy_processes(processes)
        procs.sort(key=lambda p: (p.arrival_time, p.pid))
        result = SchedulingResult(algorithm_name=self.get_name())

        queues = [deque() for _ in range(len(self.quanta))]
        time = 0
        completed = []
        remaining = list(procs)
        idx = 0

        # Admit processes arriving at time 0
        while idx < len(remaining) and remaining[idx].arrival_time <= time:
            remaining[idx].queue_level = 0
            queues[0].append(remaining[idx])
            idx += 1

        total_burst = sum(p.burst_time for p in procs)
        max_time = max(p.arrival_time for p in procs) + total_burst

        while len(completed) < len(procs) and time <= max_time:
            # Priority boost
            if time > 0 and time % self.boost_interval == 0:
                for level in range(1, len(queues)):
                    while queues[level]:
                        p = queues[level].popleft()
                        p.queue_level = 0
                        queues[0].append(p)

            # Find highest-priority non-empty queue
            active_queue = None
            for level, q in enumerate(queues):
                if q:
                    active_queue = level
                    break

            if active_queue is None:
                # No process ready; advance time
                if idx < len(remaining):
                    time = remaining[idx].arrival_time
                    while idx < len(remaining) and remaining[idx].arrival_time <= time:
                        remaining[idx].queue_level = 0
                        queues[0].append(remaining[idx])
                        idx += 1
                    continue
                else:
                    break

            proc = queues[active_queue].popleft()
            quantum = self.quanta[min(active_queue, len(self.quanta) - 1)]

            if proc.start_time is None:
                proc.start_time = time
                proc.response_time = time - proc.arrival_time

            proc.state = ProcessState.RUNNING
            run_time = min(quantum, proc.remaining_time)
            start = time
            time += run_time
            proc.remaining_time -= run_time

            result.execution_order.append((proc.pid, start, time))

            # Admit processes that arrived during this quantum
            while idx < len(remaining) and remaining[idx].arrival_time <= time:
                remaining[idx].queue_level = 0
                queues[0].append(remaining[idx])
                idx += 1

            if proc.remaining_time == 0:
                proc.completion_time = time
                proc.state = ProcessState.TERMINATED
                proc.waiting_time = proc.completion_time - proc.arrival_time - proc.burst_time
                completed.append(proc)
            else:
                # Used full quantum -> demote
                new_level = min(proc.queue_level + 1, len(queues) - 1)
                proc.queue_level = new_level
                proc.state = ProcessState.READY
                queues[new_level].append(proc)

        result.completed_processes = completed
        result.total_time = time
        return result
