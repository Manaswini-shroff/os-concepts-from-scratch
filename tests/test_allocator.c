/*
 * test_allocator.c - Unit tests for the custom memory allocator
 *
 * Build & run:
 *   gcc -Wall -Wextra -std=c11 -o test_allocator \
 *       tests/test_allocator.c src/memory_allocator/allocator.c && ./test_allocator
 */

#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "../src/memory_allocator/allocator.h"
#include "../src/memory_allocator/memory_block.h"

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
/*  Test cases                                                         */
/* ================================================================== */

/* Test 1: Basic alloc and free */
static int test_basic_alloc_free(void)
{
    mem_init(STRATEGY_FIRST_FIT);

    void *p = mem_alloc(128);
    ASSERT(p != NULL, "mem_alloc(128) returned NULL");

    /* Write to the memory to verify it is usable */
    memset(p, 0xAA, 128);

    mem_free(p);

    mem_stats_t st = mem_get_stats();
    ASSERT(st.num_allocations == 0, "should have 0 allocations after free");

    mem_destroy();
    return 0;
}

/* Test 2: Multiple allocations */
static int test_multiple_allocs(void)
{
    mem_init(STRATEGY_FIRST_FIT);

    void *a = mem_alloc(100);
    void *b = mem_alloc(200);
    void *c = mem_alloc(300);

    ASSERT(a != NULL && b != NULL && c != NULL, "allocations should succeed");
    ASSERT(a != b && b != c && a != c, "pointers should differ");

    mem_stats_t st = mem_get_stats();
    ASSERT(st.num_allocations == 3, "should have 3 allocations");

    mem_free(a);
    mem_free(b);
    mem_free(c);

    st = mem_get_stats();
    ASSERT(st.num_allocations == 0, "all freed");

    mem_destroy();
    return 0;
}

/* Test 3: Exhaust heap and expect NULL */
static int test_heap_exhaustion(void)
{
    mem_init(STRATEGY_FIRST_FIT);

    /* Keep allocating until we get NULL */
    int count = 0;
    void *ptrs[2048];
    while (count < 2048) {
        void *p = mem_alloc(1024);
        if (!p) break;
        ptrs[count++] = p;
    }

    ASSERT(count > 0, "should allocate at least one block");

    /* Next allocation should fail */
    void *extra = mem_alloc(HEAP_SIZE);
    ASSERT(extra == NULL, "allocation beyond heap should return NULL");

    /* Free everything */
    for (int i = 0; i < count; i++) {
        mem_free(ptrs[i]);
    }

    mem_destroy();
    return 0;
}

/* Test 4: Coalescing - free adjacent blocks and re-allocate */
static int test_coalescing(void)
{
    mem_init(STRATEGY_FIRST_FIT);

    void *a = mem_alloc(256);
    void *b = mem_alloc(256);
    void *c = mem_alloc(256);

    ASSERT(a && b && c, "initial allocs");

    /* Free b and c (adjacent) - should coalesce into one block */
    mem_free(b);
    mem_free(c);

    /* Now allocate something larger than 256 but <= 512+headers */
    void *d = mem_alloc(500);
    ASSERT(d != NULL, "coalesced block should satisfy 500-byte alloc");

    mem_free(a);
    mem_free(d);

    mem_destroy();
    return 0;
}

/* Test 5: Fragmentation after random alloc/free */
static int test_fragmentation(void)
{
    mem_init(STRATEGY_FIRST_FIT);

    void *ptrs[10];
    for (int i = 0; i < 10; i++) {
        ptrs[i] = mem_alloc(1000);
        ASSERT(ptrs[i] != NULL, "initial alloc batch");
    }

    /* Free every other block to create holes */
    for (int i = 0; i < 10; i += 2) {
        mem_free(ptrs[i]);
    }

    mem_stats_t st = mem_get_stats();
    ASSERT(st.num_free_blocks > 1, "should have multiple free blocks (fragmentation)");
    ASSERT(st.fragmentation_ratio > 0.0, "fragmentation should be > 0");

    /* Clean up */
    for (int i = 1; i < 10; i += 2) {
        mem_free(ptrs[i]);
    }

    mem_destroy();
    return 0;
}

/* Test 6: Best-fit picks smallest suitable block */
static int test_best_fit_strategy(void)
{
    mem_init(STRATEGY_BEST_FIT);

    /* Allocate three blocks */
    void *a = mem_alloc(100);
    void *b = mem_alloc(500);
    void *c = mem_alloc(200);
    void *d = mem_alloc(100);

    ASSERT(a && b && c && d, "initial allocs");

    /* Free blocks a (100) and c (200) to create two holes */
    mem_free(a);
    mem_free(c);

    /* Allocate 90 bytes: best-fit should use the 100-byte hole, not the 200-byte one */
    void *e = mem_alloc(90);
    ASSERT(e != NULL, "best-fit alloc should succeed");

    /* The 200-byte hole should still be available */
    void *f = mem_alloc(190);
    ASSERT(f != NULL, "200-byte hole should still be usable");

    mem_free(b);
    mem_free(d);
    mem_free(e);
    mem_free(f);

    mem_destroy();
    return 0;
}

/* Test 7: Worst-fit picks largest block */
static int test_worst_fit_strategy(void)
{
    mem_init(STRATEGY_WORST_FIT);

    void *a = mem_alloc(100);
    void *b = mem_alloc(500);
    void *c = mem_alloc(200);

    ASSERT(a && b && c, "initial allocs");

    mem_free(a);
    mem_free(c);

    /* Worst-fit should choose the larger hole (200 for a ~100 byte request) */
    void *d = mem_alloc(50);
    ASSERT(d != NULL, "worst-fit alloc should succeed");

    mem_free(b);
    mem_free(d);

    mem_destroy();
    return 0;
}

/* Test 8: Realloc basic functionality */
static int test_realloc(void)
{
    mem_init(STRATEGY_FIRST_FIT);

    void *p = mem_alloc(64);
    ASSERT(p != NULL, "initial alloc");
    memset(p, 0x42, 64);

    /* Grow the allocation */
    void *q = mem_realloc(p, 256);
    ASSERT(q != NULL, "realloc should succeed");

    /* First 64 bytes should still contain 0x42 */
    unsigned char *data = (unsigned char *)q;
    int ok = 1;
    for (int i = 0; i < 64; i++) {
        if (data[i] != 0x42) { ok = 0; break; }
    }
    ASSERT(ok, "realloc should preserve original data");

    mem_free(q);
    mem_destroy();
    return 0;
}

/* Test 9: Zero-size alloc returns NULL */
static int test_zero_alloc(void)
{
    mem_init(STRATEGY_FIRST_FIT);
    void *p = mem_alloc(0);
    ASSERT(p == NULL, "mem_alloc(0) should return NULL");
    mem_destroy();
    return 0;
}

/* Test 10: Double-free detection (should not crash) */
static int test_double_free(void)
{
    mem_init(STRATEGY_FIRST_FIT);
    void *p = mem_alloc(128);
    ASSERT(p != NULL, "alloc");
    mem_free(p);
    /* Second free should print warning but not crash */
    mem_free(p);
    mem_destroy();
    return 0;
}

/* ================================================================== */
/*  Main                                                               */
/* ================================================================== */

int main(void)
{
    printf("\n=== Memory Allocator Tests ===\n\n");

    RUN_TEST(test_basic_alloc_free);
    RUN_TEST(test_multiple_allocs);
    RUN_TEST(test_heap_exhaustion);
    RUN_TEST(test_coalescing);
    RUN_TEST(test_fragmentation);
    RUN_TEST(test_best_fit_strategy);
    RUN_TEST(test_worst_fit_strategy);
    RUN_TEST(test_realloc);
    RUN_TEST(test_zero_alloc);
    RUN_TEST(test_double_free);

    printf("\n--- Results: %d/%d passed, %d failed ---\n\n",
           tests_passed, tests_run, tests_failed);

    return tests_failed > 0 ? 1 : 0;
}
