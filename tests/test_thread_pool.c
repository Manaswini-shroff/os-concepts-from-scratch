/*
 * test_thread_pool.c - Unit tests for the thread pool implementation
 *
 * Uses a minimal assertion framework (no external dependencies).
 * Each test function returns 0 on success, 1 on failure.
 *
 * Build & run:
 *   gcc -Wall -Wextra -std=c11 -pthread -o test_thread_pool \
 *       tests/test_thread_pool.c src/thread_pool/thread_pool.c \
 *       src/thread_pool/work_queue.c && ./test_thread_pool
 */

#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#ifdef _WIN32
#include <windows.h>
#define atomic_inc(ptr) InterlockedIncrement((volatile long *)(ptr))
#define atomic_load(ptr) (*(volatile long *)(ptr))
#else
#include <unistd.h>
/* Use GCC/Clang built-in atomics for portable atomic operations */
#define atomic_inc(ptr) __sync_add_and_fetch((ptr), 1)
#define atomic_load(ptr) __sync_add_and_fetch((ptr), 0)
#endif

#include "../src/thread_pool/thread_pool.h"

/* ================================================================== */
/*  Minimal test framework                                             */
/* ================================================================== */

static int tests_run    = 0;
static int tests_passed = 0;
static int tests_failed = 0;

#define ASSERT(cond, msg)                                              \
    do {                                                               \
        if (!(cond)) {                                                 \
            printf("  FAIL: %s (line %d): %s\n", __func__, __LINE__, msg); \
            return 1;                                                  \
        }                                                              \
    } while (0)

#define RUN_TEST(fn)                                                    \
    do {                                                               \
        tests_run++;                                                   \
        printf("Running %-50s", #fn "...");                            \
        if (fn() == 0) { tests_passed++; printf("PASS\n"); }          \
        else           { tests_failed++; printf("FAIL\n"); }          \
    } while (0)

/* ================================================================== */
/*  Shared test helpers                                                */
/* ================================================================== */

static volatile long counter = 0;

static void increment_counter(void *arg)
{
    (void)arg;
    atomic_inc(&counter);
}

static void add_to_array(void *arg)
{
    int *slot = (int *)arg;
    *slot = 1;
}

/* ================================================================== */
/*  Test cases                                                         */
/* ================================================================== */

/* Test 1: Create and destroy a pool without submitting any work */
static int test_create_destroy(void)
{
    thread_pool_t *pool = thread_pool_create(4);
    ASSERT(pool != NULL, "thread_pool_create returned NULL");
    thread_pool_destroy(pool);
    return 0;
}

/* Test 2: Submit work and verify all tasks complete */
static int test_submit_and_wait(void)
{
    counter = 0;
    thread_pool_t *pool = thread_pool_create(4);
    ASSERT(pool != NULL, "pool creation failed");

    int num_tasks = 100;
    for (int i = 0; i < num_tasks; i++) {
        int rc = thread_pool_submit(pool, increment_counter, NULL);
        ASSERT(rc == 0, "submit failed");
    }

    thread_pool_wait(pool);
    long final = atomic_load(&counter);
    ASSERT(final == num_tasks,
           "not all tasks completed");

    thread_pool_destroy(pool);
    return 0;
}

/* Test 3: More tasks than threads (verify queuing works) */
static int test_more_tasks_than_threads(void)
{
    counter = 0;
    thread_pool_t *pool = thread_pool_create(2);
    ASSERT(pool != NULL, "pool creation failed");

    int num_tasks = 50;
    for (int i = 0; i < num_tasks; i++) {
        thread_pool_submit(pool, increment_counter, NULL);
    }

    thread_pool_wait(pool);
    long final = atomic_load(&counter);
    ASSERT(final == num_tasks, "not all tasks completed with 2 threads");

    thread_pool_destroy(pool);
    return 0;
}

/* Test 4: thread_pool_pending() returns correct count */
static int test_pending_count(void)
{
    thread_pool_t *pool = thread_pool_create(4);
    ASSERT(pool != NULL, "pool creation failed");

    /* Initially nothing pending */
    size_t p = thread_pool_pending(pool);
    /* Note: might be 0 since workers pick up work quickly */
    ASSERT(p == 0, "initial pending should be 0");

    thread_pool_destroy(pool);
    return 0;
}

/* Test 5: Pool destruction waits for in-flight work */
static int test_destroy_waits(void)
{
    int slots[20];
    memset(slots, 0, sizeof(slots));

    thread_pool_t *pool = thread_pool_create(2);
    ASSERT(pool != NULL, "pool creation failed");

    for (int i = 0; i < 20; i++) {
        thread_pool_submit(pool, add_to_array, &slots[i]);
    }

    /* Destroy should block until all work finishes */
    thread_pool_destroy(pool);

    /* Verify all slots were set */
    for (int i = 0; i < 20; i++) {
        ASSERT(slots[i] == 1, "slot was not set after destroy");
    }

    return 0;
}

/* Test 6: Single thread pool */
static int test_single_thread(void)
{
    counter = 0;
    thread_pool_t *pool = thread_pool_create(1);
    ASSERT(pool != NULL, "single-thread pool creation failed");

    for (int i = 0; i < 30; i++) {
        thread_pool_submit(pool, increment_counter, NULL);
    }

    thread_pool_wait(pool);
    ASSERT(atomic_load(&counter) == 30, "single-thread: not all tasks completed");

    thread_pool_destroy(pool);
    return 0;
}

/* Test 7: NULL pool operations should not crash */
static int test_null_safety(void)
{
    thread_pool_destroy(NULL);       /* should not crash */
    thread_pool_wait(NULL);          /* should not crash */
    size_t p = thread_pool_pending(NULL);
    ASSERT(p == 0, "pending on NULL pool should be 0");

    thread_pool_t *pool = thread_pool_create(2);
    int rc = thread_pool_submit(pool, NULL, NULL);
    ASSERT(rc == -1, "submit with NULL func should fail");
    thread_pool_destroy(pool);

    return 0;
}

/* ================================================================== */
/*  Main                                                               */
/* ================================================================== */

int main(void)
{
    printf("\n=== Thread Pool Tests ===\n\n");

    RUN_TEST(test_create_destroy);
    RUN_TEST(test_submit_and_wait);
    RUN_TEST(test_more_tasks_than_threads);
    RUN_TEST(test_pending_count);
    RUN_TEST(test_destroy_waits);
    RUN_TEST(test_single_thread);
    RUN_TEST(test_null_safety);

    printf("\n--- Results: %d/%d passed, %d failed ---\n\n",
           tests_passed, tests_run, tests_failed);

    return tests_failed > 0 ? 1 : 0;
}
