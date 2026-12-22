/*
 * thread_pool.c - Thread Pool Implementation
 *
 * Platform-portable thread pool using:
 *   - Windows: CreateThread, CRITICAL_SECTION, CONDITION_VARIABLE
 *   - POSIX:   pthread_create, pthread_mutex, pthread_cond
 *
 * Architecture
 * ============
 *   Submitter thread(s)             Worker threads
 *         |                           |   |   |
 *         |-- submit(func,arg) -->  [ work queue (FIFO) ]
 *         |                           |   |   |
 *         |                         pick & execute func(arg)
 *
 * Synchronisation
 * ===============
 *   - A mutex protects the work queue, shutdown flag, and active_tasks counter.
 *   - work_cond is signalled when new work is enqueued (wakes one worker).
 *   - done_cond is signalled when active_tasks drops to 0 AND the queue is
 *     empty, allowing thread_pool_wait() to return.
 *
 * Shutdown protocol
 * =================
 *   1. Set pool->shutdown = 1.
 *   2. Broadcast work_cond so ALL sleeping workers wake up and see the flag.
 *   3. Join every worker thread.
 *   4. Drain and free the queue, then free the pool struct.
 */

#include <stdlib.h>
#include <stdio.h>
#include "thread_pool.h"
#include "work_queue.h"

/* ================================================================== */
/*  Platform abstraction layer                                         */
/* ================================================================== */

#ifdef _WIN32
/* ---- Windows ---------------------------------------------------- */
#include <windows.h>

typedef HANDLE              pool_thread_t;
typedef CRITICAL_SECTION    pool_mutex_t;
typedef CONDITION_VARIABLE  pool_cond_t;

static void pool_mutex_init(pool_mutex_t *m)    { InitializeCriticalSection(m); }
static void pool_mutex_lock(pool_mutex_t *m)    { EnterCriticalSection(m); }
static void pool_mutex_unlock(pool_mutex_t *m)  { LeaveCriticalSection(m); }
static void pool_mutex_destroy(pool_mutex_t *m) { DeleteCriticalSection(m); }

static void pool_cond_init(pool_cond_t *c)                      { InitializeConditionVariable(c); }
static void pool_cond_wait(pool_cond_t *c, pool_mutex_t *m)     { SleepConditionVariableCS(c, m, INFINITE); }
static void pool_cond_signal(pool_cond_t *c)                    { WakeConditionVariable(c); }
static void pool_cond_broadcast(pool_cond_t *c)                 { WakeAllConditionVariable(c); }
static void pool_cond_destroy(pool_cond_t *c)                   { (void)c; /* no-op on Windows */ }

static unsigned long __stdcall worker_entry(void *arg);

static int pool_thread_create(pool_thread_t *t, void *arg)
{
    *t = CreateThread(NULL, 0, worker_entry, arg, 0, NULL);
    return (*t != NULL) ? 0 : -1;
}
static void pool_thread_join(pool_thread_t t)
{
    WaitForSingleObject(t, INFINITE);
    CloseHandle(t);
}

#else
/* ---- POSIX ------------------------------------------------------ */
#include <pthread.h>

typedef pthread_t           pool_thread_t;
typedef pthread_mutex_t     pool_mutex_t;
typedef pthread_cond_t      pool_cond_t;

static void pool_mutex_init(pool_mutex_t *m)    { pthread_mutex_init(m, NULL); }
static void pool_mutex_lock(pool_mutex_t *m)    { pthread_mutex_lock(m); }
static void pool_mutex_unlock(pool_mutex_t *m)  { pthread_mutex_unlock(m); }
static void pool_mutex_destroy(pool_mutex_t *m) { pthread_mutex_destroy(m); }

static void pool_cond_init(pool_cond_t *c)                      { pthread_cond_init(c, NULL); }
static void pool_cond_wait(pool_cond_t *c, pool_mutex_t *m)     { pthread_cond_wait(c, m); }
static void pool_cond_signal(pool_cond_t *c)                    { pthread_cond_signal(c); }
static void pool_cond_broadcast(pool_cond_t *c)                 { pthread_cond_broadcast(c); }
static void pool_cond_destroy(pool_cond_t *c)                   { pthread_cond_destroy(c); }

static void *worker_entry(void *arg);

static int pool_thread_create(pool_thread_t *t, void *arg)
{
    return pthread_create(t, NULL, worker_entry, arg);
}
static void pool_thread_join(pool_thread_t t)
{
    pthread_join(t, NULL);
}

#endif /* _WIN32 */

/* ================================================================== */
/*  Thread pool internal structure                                     */
/* ================================================================== */

struct thread_pool {
    pool_thread_t  *threads;        /* Array of worker thread handles       */
    size_t          num_threads;    /* Number of worker threads             */
    work_queue_t    queue;          /* FIFO work queue                      */
    pool_mutex_t    mutex;          /* Protects queue + counters + flag     */
    pool_cond_t     work_cond;      /* "new work available" signal          */
    pool_cond_t     done_cond;      /* "all work finished" signal           */
    size_t          active_tasks;   /* Tasks currently being executed       */
    int             shutdown;       /* 1 = pool is shutting down            */
};

/* ================================================================== */
/*  Worker thread function                                             */
/* ================================================================== */
/*
 * Each worker loops forever:
 *   1. Lock the mutex.
 *   2. While the queue is empty AND we are not shutting down, wait on
 *      work_cond (releases the mutex while sleeping).
 *   3. If shutdown flag is set and queue is empty, exit the loop.
 *   4. Pop a work item, increment active_tasks, unlock the mutex.
 *   5. Execute the work item.
 *   6. Lock the mutex, decrement active_tasks, signal done_cond if
 *      both active_tasks == 0 and the queue is empty.
 */

#ifdef _WIN32
static unsigned long __stdcall worker_entry(void *arg)
#else
static void *worker_entry(void *arg)
#endif
{
    thread_pool_t *pool = (thread_pool_t *)arg;

    for (;;) {
        pool_mutex_lock(&pool->mutex);

        /* ---- wait for work or shutdown ---- */
        while (work_queue_is_empty(&pool->queue) && !pool->shutdown) {
            pool_cond_wait(&pool->work_cond, &pool->mutex);
        }

        /* If shutting down and no more work, exit */
        if (pool->shutdown && work_queue_is_empty(&pool->queue)) {
            pool_mutex_unlock(&pool->mutex);
            break;
        }

        /* ---- dequeue a task ---- */
        work_item_t *item = work_queue_pop(&pool->queue);
        pool->active_tasks++;
        pool_mutex_unlock(&pool->mutex);

        /* ---- execute outside the critical section ---- */
        if (item) {
            item->func(item->arg);
            free(item);
        }

        /* ---- bookkeeping ---- */
        pool_mutex_lock(&pool->mutex);
        pool->active_tasks--;
        if (pool->active_tasks == 0 && work_queue_is_empty(&pool->queue)) {
            pool_cond_broadcast(&pool->done_cond);
        }
        pool_mutex_unlock(&pool->mutex);
    }

#ifdef _WIN32
    return 0;
#else
    return NULL;
#endif
}

/* ================================================================== */
/*  Public API                                                         */
/* ================================================================== */

thread_pool_t *thread_pool_create(size_t num_threads)
{
    if (num_threads == 0) return NULL;

    thread_pool_t *pool = (thread_pool_t *)calloc(1, sizeof(thread_pool_t));
    if (!pool) return NULL;

    pool->num_threads  = num_threads;
    pool->active_tasks = 0;
    pool->shutdown     = 0;

    work_queue_init(&pool->queue);
    pool_mutex_init(&pool->mutex);
    pool_cond_init(&pool->work_cond);
    pool_cond_init(&pool->done_cond);

    pool->threads = (pool_thread_t *)calloc(num_threads, sizeof(pool_thread_t));
    if (!pool->threads) {
        free(pool);
        return NULL;
    }

    for (size_t i = 0; i < num_threads; i++) {
        if (pool_thread_create(&pool->threads[i], pool) != 0) {
            /* Roll back: shut down threads already created */
            pool->shutdown = 1;
            pool_cond_broadcast(&pool->work_cond);
            for (size_t j = 0; j < i; j++) {
                pool_thread_join(pool->threads[j]);
            }
            free(pool->threads);
            free(pool);
            return NULL;
        }
    }

    return pool;
}

int thread_pool_submit(thread_pool_t *pool, work_func_t func, void *arg)
{
    if (!pool || !func) return -1;

    pool_mutex_lock(&pool->mutex);

    if (pool->shutdown) {
        pool_mutex_unlock(&pool->mutex);
        return -1;   /* reject work after shutdown initiated */
    }

    int rc = work_queue_push(&pool->queue, func, arg);
    if (rc == 0) {
        pool_cond_signal(&pool->work_cond);   /* wake one worker */
    }

    pool_mutex_unlock(&pool->mutex);
    return rc;
}

void thread_pool_wait(thread_pool_t *pool)
{
    if (!pool) return;

    pool_mutex_lock(&pool->mutex);
    while (pool->active_tasks > 0 || !work_queue_is_empty(&pool->queue)) {
        pool_cond_wait(&pool->done_cond, &pool->mutex);
    }
    pool_mutex_unlock(&pool->mutex);
}

size_t thread_pool_pending(thread_pool_t *pool)
{
    if (!pool) return 0;

    pool_mutex_lock(&pool->mutex);
    size_t n = pool->queue.size;
    pool_mutex_unlock(&pool->mutex);
    return n;
}

void thread_pool_destroy(thread_pool_t *pool)
{
    if (!pool) return;

    /* Signal shutdown */
    pool_mutex_lock(&pool->mutex);
    pool->shutdown = 1;
    pool_cond_broadcast(&pool->work_cond);
    pool_mutex_unlock(&pool->mutex);

    /* Join every worker */
    for (size_t i = 0; i < pool->num_threads; i++) {
        pool_thread_join(pool->threads[i]);
    }

    /* Clean up */
    work_queue_destroy(&pool->queue);
    pool_mutex_destroy(&pool->mutex);
    pool_cond_destroy(&pool->work_cond);
    pool_cond_destroy(&pool->done_cond);
    free(pool->threads);
    free(pool);
}
