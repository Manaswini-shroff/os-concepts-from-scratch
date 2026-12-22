/*
 * thread_pool.h - Thread Pool API
 *
 * A thread pool maintains a set of worker threads that wait for tasks to be
 * submitted. When a task is submitted, it is placed on a work queue. An idle
 * worker thread picks up the task and executes it. This amortises the cost of
 * thread creation/destruction and bounds the number of concurrent threads,
 * preventing resource exhaustion.
 *
 * Key OS concepts demonstrated:
 *   - Thread creation and lifecycle management
 *   - Mutual exclusion (mutex) for shared-state protection
 *   - Condition variables for efficient blocking/signaling
 *   - Producer-consumer pattern (submitters produce work, workers consume)
 */

#ifndef THREAD_POOL_H
#define THREAD_POOL_H

#include <stddef.h>

/* Opaque thread pool handle - hides implementation details from callers */
typedef struct thread_pool thread_pool_t;

/* Work function signature: every task is a function pointer + opaque argument */
typedef void (*work_func_t)(void *arg);

/*
 * Create a thread pool with the specified number of worker threads.
 * Each worker thread is immediately started and blocks waiting for work.
 *
 * @param num_threads  Number of worker threads to spawn (must be > 0)
 * @return             Pointer to the pool, or NULL on failure
 */
thread_pool_t *thread_pool_create(size_t num_threads);

/*
 * Submit a unit of work to the thread pool.
 * The work item is enqueued and a waiting worker thread is signalled.
 *
 * @param pool  The thread pool
 * @param func  The function to execute
 * @param arg   Argument passed to func (may be NULL)
 * @return      0 on success, -1 on failure
 */
int thread_pool_submit(thread_pool_t *pool, work_func_t func, void *arg);

/*
 * Block the calling thread until every submitted task has completed.
 * Uses a dedicated condition variable + active_tasks counter so the caller
 * can synchronise on completion without busy-waiting.
 */
void thread_pool_wait(thread_pool_t *pool);

/*
 * Return the number of tasks sitting in the work queue (not yet picked up).
 */
size_t thread_pool_pending(thread_pool_t *pool);

/*
 * Gracefully shut down the thread pool:
 *   1. Set a shutdown flag visible to all workers.
 *   2. Broadcast the condition variable so sleeping workers wake up.
 *   3. Join every worker thread (waits for in-flight work to finish).
 *   4. Free all internal memory.
 */
void thread_pool_destroy(thread_pool_t *pool);

#endif /* THREAD_POOL_H */
