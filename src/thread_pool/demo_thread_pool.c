/*
 * demo_thread_pool.c - Demonstrate thread pool usage
 *
 * Creates a pool of 4 worker threads and submits 20 tasks.  Each task
 * performs a small computation (sum of a range) and prints its result
 * along with the executing thread's ID, illustrating true parallelism.
 *
 * Build:
 *   gcc -Wall -Wextra -std=c11 -pthread -o thread_pool_demo \
 *       src/thread_pool/demo_thread_pool.c \
 *       src/thread_pool/thread_pool.c \
 *       src/thread_pool/work_queue.c
 */

#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#ifdef _WIN32
#include <windows.h>
#define get_thread_id() ((unsigned long)GetCurrentThreadId())
#else
#include <pthread.h>
#include <unistd.h>
#include <sys/time.h>
#define get_thread_id() ((unsigned long)pthread_self())
#endif

#include "thread_pool.h"

/* ------------------------------------------------------------------ */
/*  Task argument & work function                                      */
/* ------------------------------------------------------------------ */

typedef struct {
    int task_id;
    int start;
    int end;
} task_arg_t;

/*
 * Compute the sum of integers [start, end) and print the result.
 * The small sleep simulates real work and makes interleaving visible.
 */
static void compute_sum(void *arg)
{
    task_arg_t *ta = (task_arg_t *)arg;
    long long sum = 0;
    for (int i = ta->start; i < ta->end; i++) {
        sum += i;
    }

    printf("  Task %2d | Thread 0x%08lx | sum(%d..%d) = %lld\n",
           ta->task_id, get_thread_id(), ta->start, ta->end - 1, sum);

    free(ta);  /* each task frees its own argument */
}

/* ------------------------------------------------------------------ */
/*  Portable high-resolution timer helpers                             */
/* ------------------------------------------------------------------ */

#ifdef _WIN32
static double get_time_ms(void)
{
    LARGE_INTEGER freq, counter;
    QueryPerformanceFrequency(&freq);
    QueryPerformanceCounter(&counter);
    return (double)counter.QuadPart / (double)freq.QuadPart * 1000.0;
}
#else
static double get_time_ms(void)
{
    struct timeval tv;
    gettimeofday(&tv, NULL);
    return tv.tv_sec * 1000.0 + tv.tv_usec / 1000.0;
}
#endif

/* ------------------------------------------------------------------ */
/*  Main                                                               */
/* ------------------------------------------------------------------ */

int main(void)
{
    const size_t NUM_THREADS = 4;
    const int    NUM_TASKS   = 20;

    printf("=== Thread Pool Demo ===\n");
    printf("Creating pool with %zu worker threads...\n\n", NUM_THREADS);

    thread_pool_t *pool = thread_pool_create(NUM_THREADS);
    if (!pool) {
        fprintf(stderr, "Failed to create thread pool\n");
        return 1;
    }

    double t0 = get_time_ms();

    /* Submit NUM_TASKS tasks, each summing a different range */
    for (int i = 0; i < NUM_TASKS; i++) {
        task_arg_t *arg = (task_arg_t *)malloc(sizeof(task_arg_t));
        if (!arg) {
            fprintf(stderr, "malloc failed for task %d\n", i);
            continue;
        }
        arg->task_id = i;
        arg->start   = i * 10000;
        arg->end     = (i + 1) * 10000;

        if (thread_pool_submit(pool, compute_sum, arg) != 0) {
            fprintf(stderr, "Failed to submit task %d\n", i);
            free(arg);
        }
    }

    printf("All %d tasks submitted. Pending: %zu. Waiting for completion...\n\n",
           NUM_TASKS, thread_pool_pending(pool));

    thread_pool_wait(pool);

    double t1 = get_time_ms();

    printf("\n--- Results ---\n");
    printf("Total tasks:   %d\n", NUM_TASKS);
    printf("Worker threads: %zu\n", NUM_THREADS);
    printf("Wall time:      %.2f ms\n", t1 - t0);

    thread_pool_destroy(pool);
    printf("Pool destroyed. Done.\n");
    return 0;
}
