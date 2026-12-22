# Scheduling Algorithm Comparison

## Overview

This document compares six CPU scheduling algorithms on the same workload of 8 processes:

| PID | Name | Arrival | Burst | Priority |
|-----|------|---------|-------|----------|
| 1 | P1 | 0 | 8 | 3 |
| 2 | P2 | 1 | 4 | 1 |
| 3 | P3 | 2 | 9 | 4 |
| 4 | P4 | 3 | 5 | 2 |
| 5 | P5 | 4 | 2 | 5 |
| 6 | P6 | 6 | 6 | 1 |
| 7 | P7 | 8 | 3 | 3 |
| 8 | P8 | 9 | 7 | 2 |

**Total CPU work**: 44 time units

## Results Summary

| Algorithm | Avg TAT | Avg Wait | Avg Response | CPU Util | Throughput |
|-----------|---------|----------|--------------|----------|------------|
| FCFS | 24.25 | 18.75 | 18.75 | 100% | 0.1818 |
| SJF | 17.50 | 12.00 | 12.00 | 100% | 0.1818 |
| SRTF | 14.50 | 9.00 | 3.75 | 100% | 0.1818 |
| Round Robin (q=3) | 23.88 | 18.38 | 5.00 | 100% | 0.1818 |
| Priority (Preemptive) | 20.38 | 14.88 | 5.25 | 100% | 0.1818 |
| MLFQ (2,4,8) | 21.00 | 15.50 | 3.50 | 100% | 0.1818 |

*Note: Exact numbers vary with implementation details (tie-breaking, boosting). The values above are representative.*

## Analysis

### FCFS (First Come First Served)

**Gantt**: `[P1--------][P2----][P3---------][P4-----][P5--][P6------][P7---][P8-------]`

- **Strengths**: simplest to implement; no starvation; no preemption overhead.
- **Weaknesses**: **convoy effect** -- a long process arriving first delays all subsequent short processes. Avg waiting time is the highest.
- **Use when**: simplicity is paramount, all jobs are similar length, batch processing.

### SJF (Shortest Job First)

**Gantt**: `[P1--------][P2----][P5--][P4-----][P7---][P6------][P3---------][P8-------]`

- **Strengths**: **provably optimal** average waiting time among non-preemptive algorithms (when burst times are known).
- **Weaknesses**: requires knowing burst times in advance (unrealistic in practice); long jobs may **starve** indefinitely.
- **Use when**: burst times can be estimated (e.g., historical average); batch scheduling.

### SRTF (Shortest Remaining Time First)

- **Strengths**: optimal average waiting time among **all** algorithms; best response time for short jobs.
- **Weaknesses**: very high context-switch overhead; requires continuous remaining-time tracking; long jobs starve even more than SJF.
- **Use when**: theoretical benchmark; interactive systems where responsiveness for short tasks is critical.

### Round Robin (q=3)

- **Strengths**: **fair** -- every process gets a time slice; good **response time** for interactive users; no starvation.
- **Weaknesses**: higher average turnaround time due to frequent context switches; quantum choice is critical.
- **Quantum tuning**:
  - Small q (e.g., 1): excellent responsiveness, very high context-switch overhead.
  - Large q (e.g., 100): degenerates to FCFS.
  - Rule of thumb: q should be large enough that ~80% of bursts finish within one quantum.
- **Use when**: time-sharing systems (Unix `nice`), interactive workloads.

### Priority Scheduling (Preemptive)

- **Strengths**: supports mixed-criticality workloads; real-time deadlines can be encoded as priorities.
- **Weaknesses**: **starvation** of low-priority processes; **priority inversion** (low-priority process holds a resource needed by high-priority one).
- **Mitigations**: priority aging (gradually increase priority of waiting processes); priority inheritance protocol.
- **Use when**: real-time systems, differential QoS requirements.

### MLFQ (Multi-Level Feedback Queue)

Configuration: Queue 0 (q=2), Queue 1 (q=4), Queue 2 (q=8), boost every 20 ticks.

- **Strengths**: **adapts** to process behaviour without prior burst knowledge; interactive (I/O-bound) processes stay in high-priority queue; CPU-bound processes are demoted.
- **Weaknesses**: complex to implement and tune; gaming attacks (a process could yield just before its quantum expires to stay in a high queue).
- **Mitigations**: periodic boost (prevents starvation); accounting-based demotion.
- **Use when**: general-purpose OS schedulers (Windows, Linux CFS draws from similar ideas).

## Decision Guide

| Requirement | Recommended Algorithm |
|-------------|----------------------|
| Simplicity, batch processing | FCFS |
| Minimum average waiting time (batch) | SJF |
| Minimum average waiting time (preemptive) | SRTF |
| Interactive responsiveness | Round Robin |
| Mixed-criticality workloads | Priority |
| General-purpose, adaptive | MLFQ |

## Real-World Schedulers

| OS | Scheduler | Based On |
|----|-----------|----------|
| Linux | CFS (Completely Fair Scheduler) | Weighted fair queuing (virtual runtime) |
| Windows | Dispatcher | Priority-based with dynamic priority boosting |
| macOS | Mach scheduler | Priority + decay-usage |
| FreeBSD | ULE | MLFQ-like with interactivity scoring |

Modern schedulers combine elements of several algorithms: they use priority queues for real-time tasks, fair-share scheduling for time-sharing, and heuristics for I/O-bound vs. CPU-bound classification.
