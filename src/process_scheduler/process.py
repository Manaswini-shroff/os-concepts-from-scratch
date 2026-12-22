"""
process.py - Process data structure with Process Control Block (PCB)

In a real OS the PCB lives in kernel memory and stores everything the kernel
needs to manage a process: register save area, memory-map pointers, open-file
table, scheduling metadata, etc.  This simulation captures the scheduling-
relevant subset.

Key fields:
    arrival_time   - when the process enters the ready queue
    burst_time     - total CPU time required
    remaining_time - CPU time still needed (for preemptive schedulers)
    priority       - lower number = higher priority (matches Unix convention)
    state          - finite-state-machine position (NEW -> READY -> RUNNING ...)
"""

from dataclasses import dataclass, field
from enum import Enum
from typing import Optional
import copy


class ProcessState(Enum):
    """Five-state process model used by most textbook OS descriptions."""
    NEW = "NEW"
    READY = "READY"
    RUNNING = "RUNNING"
    WAITING = "WAITING"
    TERMINATED = "TERMINATED"


@dataclass
class Process:
    """Simulated Process Control Block (PCB)."""
    pid: int
    name: str
    arrival_time: int
    burst_time: int
    priority: int = 0                           # Lower = higher priority
    remaining_time: int = -1                     # Set to burst_time in __post_init__
    state: ProcessState = ProcessState.NEW
    start_time: Optional[int] = None             # First time the process runs
    completion_time: Optional[int] = None
    waiting_time: int = 0
    response_time: Optional[int] = None          # start_time - arrival_time
    queue_level: int = 0                         # For MLFQ scheduler

    def __post_init__(self):
        if self.remaining_time == -1:
            self.remaining_time = self.burst_time

    @property
    def turnaround_time(self) -> Optional[int]:
        """Turnaround = completion - arrival (total time in system)."""
        if self.completion_time is not None:
            return self.completion_time - self.arrival_time
        return None

    def __repr__(self) -> str:
        return (f"Process(pid={self.pid}, name='{self.name}', "
                f"arrival={self.arrival_time}, burst={self.burst_time}, "
                f"priority={self.priority}, remaining={self.remaining_time}, "
                f"state={self.state.value})")


def create_process_set() -> list:
    """Return a standard set of processes for benchmarking schedulers."""
    return [
        Process(pid=1, name="P1", arrival_time=0, burst_time=8, priority=3),
        Process(pid=2, name="P2", arrival_time=1, burst_time=4, priority=1),
        Process(pid=3, name="P3", arrival_time=2, burst_time=9, priority=4),
        Process(pid=4, name="P4", arrival_time=3, burst_time=5, priority=2),
        Process(pid=5, name="P5", arrival_time=4, burst_time=2, priority=5),
        Process(pid=6, name="P6", arrival_time=6, burst_time=6, priority=1),
        Process(pid=7, name="P7", arrival_time=8, burst_time=3, priority=3),
        Process(pid=8, name="P8", arrival_time=9, burst_time=7, priority=2),
    ]


def deep_copy_processes(processes: list) -> list:
    """Deep-copy a process list so each scheduler gets its own state."""
    return copy.deepcopy(processes)
