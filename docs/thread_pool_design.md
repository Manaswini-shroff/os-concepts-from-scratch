# Thread Pool Design Document

## Overview

A thread pool is a concurrency pattern that pre-creates a fixed number of worker threads. Instead of spawning a new thread for each task (expensive due to kernel-mode context switching and stack allocation), tasks are submitted to a shared queue and executed by idle workers.

## Architecture

```
  ┌────────────────────────────────────────────────────┐
  │                   Thread Pool                       │
  │                                                    │
  │  ┌──────────┐    ┌────────────────────────────┐    │
  │  │ Mutex    │    │ Work Queue (linked list)    │    │
  │  │          │    │  [task] -> [task] -> [task]  │    │
  │  └──────────┘    └────────────────────────────┘    │
  │                                                    │
  │  ┌──────────┐    ┌──────────┐                      │
  │  │work_cond │    │done_cond │                      │
  │  │(new work)│    │(all done)│                      │
  │  └──────────┘    └──────────┘                      │
  │                                                    │
  │  Workers:  [T1] [T2] [T3] [T4]                     │
  │            ↑    ↑    ↑    ↑                        │
  │            └────┴────┴────┘                        │
  │            (loop: lock → wait → pop → unlock       │
  │             → execute → lock → update counter)     │
  └────────────────────────────────────────────────────┘
```

## Synchronisation Primitives

### Mutex
Protects the shared work queue, the `active_tasks` counter, and the `shutdown` flag. Every access to these shared variables is wrapped in `lock`/`unlock` to prevent data races.

### Condition Variable: `work_cond`
Workers call `cond_wait(work_cond, mutex)` when the queue is empty. This atomically releases the mutex and suspends the thread, avoiding busy-waiting (which would waste CPU cycles). When `thread_pool_submit()` pushes a task, it calls `cond_signal(work_cond)` to wake exactly one worker.

### Condition Variable: `done_cond`
Used by `thread_pool_wait()`. After completing a task, each worker checks if `active_tasks == 0 && queue_is_empty`. If so, it broadcasts `done_cond`, waking the calling thread.

## Worker Thread Lifecycle

```
worker_entry:
    loop:
        lock(mutex)
        while queue_empty AND NOT shutdown:
            cond_wait(work_cond, mutex)
        if shutdown AND queue_empty:
            unlock(mutex)
            return
        item = queue_pop()
        active_tasks++
        unlock(mutex)

        item.func(item.arg)       ← runs outside critical section
        free(item)

        lock(mutex)
        active_tasks--
        if active_tasks == 0 AND queue_empty:
            cond_broadcast(done_cond)
        unlock(mutex)
```

**Key design decision**: the task executes *outside* the critical section. If we held the mutex during execution, only one task could run at a time, defeating the purpose of the pool.

## Shutdown Protocol

1. `thread_pool_destroy()` acquires the mutex and sets `shutdown = 1`.
2. It broadcasts `work_cond` so *all* sleeping workers wake up.
3. Workers see `shutdown == 1`, finish any in-flight work, and return.
4. The destroying thread calls `join()` on every worker, blocking until all have exited.
5. The queue is drained, mutexes/condvars are destroyed, and memory is freed.

This ensures no work is lost and no resources leak.

## Platform Abstraction

The implementation uses `#ifdef _WIN32` to select between:

| Concept | POSIX | Windows |
|---------|-------|---------|
| Thread | `pthread_create` / `pthread_join` | `CreateThread` / `WaitForSingleObject` |
| Mutex | `pthread_mutex_t` | `CRITICAL_SECTION` |
| Condition Variable | `pthread_cond_t` | `CONDITION_VARIABLE` (Vista+) |

Thin static inline wrappers (`pool_mutex_lock`, `pool_cond_wait`, etc.) hide the platform differences so the core logic is written once.

## Performance Considerations

- **Queue contention**: with many submitters and workers, the single mutex becomes a bottleneck. Production pools use lock-free queues or per-worker queues with work stealing.
- **Cache locality**: the linked-list queue scatters nodes across the heap. An array-based circular buffer would be more cache-friendly.
- **Thread count tuning**: too few threads under-utilises CPU cores; too many causes excessive context switching. A common heuristic is `num_threads = num_cores` for CPU-bound work, or `2 * num_cores` for I/O-bound work.

## Potential Extensions

- **Work stealing**: each worker has its own deque; idle workers steal from busy workers' tails.
- **Priority queue**: tasks have priorities; high-priority work is dequeued first.
- **Bounded queue**: reject or block submitters when the queue exceeds a watermark (back-pressure).
- **Thread-local storage**: per-worker context (e.g., database connections).
