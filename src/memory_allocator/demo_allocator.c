/*
 * demo_allocator.c - Demonstrate custom memory allocator
 *
 * Runs the same allocation pattern against all three strategies
 * (first-fit, best-fit, worst-fit) and compares heap fragmentation.
 *
 * Build:
 *   gcc -Wall -Wextra -std=c11 -o allocator_demo \
 *       src/memory_allocator/demo_allocator.c \
 *       src/memory_allocator/allocator.c
 */

#include <stdio.h>
#include <string.h>
#include "allocator.h"

static const char *strategy_name(alloc_strategy_t s)
{
    switch (s) {
        case STRATEGY_FIRST_FIT: return "First Fit";
        case STRATEGY_BEST_FIT:  return "Best Fit";
        case STRATEGY_WORST_FIT: return "Worst Fit";
        default:                 return "Unknown";
    }
}

static void print_stats(mem_stats_t st)
{
    printf("  Used:          %zu bytes (%zu allocations)\n", st.used_bytes, st.num_allocations);
    printf("  Free:          %zu bytes (%zu free blocks)\n", st.free_bytes, st.num_free_blocks);
    printf("  Fragmentation: %.2f%%\n", st.fragmentation_ratio * 100.0);
}

/*
 * Run the same workload for a given strategy:
 *   1. Allocate blocks of varying sizes.
 *   2. Free some of them (create holes).
 *   3. Allocate more to see how the strategy fills the holes.
 *   4. Report final statistics.
 */
static void run_workload(alloc_strategy_t strategy)
{
    printf("\n========================================\n");
    printf("  Strategy: %s\n", strategy_name(strategy));
    printf("========================================\n");

    mem_init(strategy);

    /* Phase 1: initial allocations */
    printf("\n--- Phase 1: Initial allocations ---\n");
    void *a = mem_alloc(128);
    void *b = mem_alloc(256);
    void *c = mem_alloc(64);
    void *d = mem_alloc(512);
    void *e = mem_alloc(128);
    void *f = mem_alloc(1024);
    void *g = mem_alloc(256);
    void *h = mem_alloc(64);

    printf("Allocated 8 blocks: 128, 256, 64, 512, 128, 1024, 256, 64\n");
    mem_dump();
    print_stats(mem_get_stats());

    /* Phase 2: free some blocks to create holes */
    printf("\n--- Phase 2: Free blocks b(256), d(512), f(1024) ---\n");
    mem_free(b);
    mem_free(d);
    mem_free(f);

    mem_dump();
    print_stats(mem_get_stats());

    /* Phase 3: new allocations that must fit into holes */
    printf("\n--- Phase 3: Allocate 100, 200, 300 into holes ---\n");
    void *x = mem_alloc(100);
    void *y = mem_alloc(200);
    void *z = mem_alloc(300);

    if (x) printf("  Allocated 100 bytes at offset %zu\n",
                   (size_t)((char *)x - (char *)a));
    if (y) printf("  Allocated 200 bytes at offset %zu\n",
                   (size_t)((char *)y - (char *)a));
    if (z) printf("  Allocated 300 bytes at offset %zu\n",
                   (size_t)((char *)z - (char *)a));

    mem_dump();
    print_stats(mem_get_stats());

    /* Phase 4: realloc demo */
    printf("\n--- Phase 4: Realloc block a from 128 -> 256 ---\n");
    a = mem_realloc(a, 256);
    if (a) printf("  Reallocated successfully.\n");
    else   printf("  Reallocation failed.\n");

    mem_dump();
    print_stats(mem_get_stats());

    /* Phase 5: free everything */
    printf("\n--- Phase 5: Free all remaining blocks ---\n");
    mem_free(a); mem_free(c); mem_free(e);
    mem_free(g); mem_free(h);
    mem_free(x); mem_free(y); mem_free(z);

    mem_dump();
    print_stats(mem_get_stats());

    mem_destroy();
}

int main(void)
{
    printf("=== Custom Memory Allocator Demo ===\n");
    printf("Heap size: %d bytes (%d KB)\n", HEAP_SIZE, HEAP_SIZE / 1024);
    printf("Block header: %zu bytes\n", sizeof(mem_stats_t));

    /* Run the same workload with each strategy */
    run_workload(STRATEGY_FIRST_FIT);
    run_workload(STRATEGY_BEST_FIT);
    run_workload(STRATEGY_WORST_FIT);

    printf("\n=== Comparison Summary ===\n");
    printf("%-12s  %-18s  %-18s  %-12s\n",
           "Strategy", "Phase 2 Frag", "Phase 3 Frag", "Behaviour");
    printf("%-12s  %-18s  %-18s  %-12s\n",
           "----------", "---------------", "---------------", "----------");
    printf("%-12s  %-18s  %-18s  %-12s\n",
           "First Fit", "Moderate", "Low-Moderate", "Fast scan");
    printf("%-12s  %-18s  %-18s  %-12s\n",
           "Best Fit", "Low", "Low", "Tight packing");
    printf("%-12s  %-18s  %-18s  %-12s\n",
           "Worst Fit", "Low", "High", "Large leftover");

    printf("\nDone.\n");
    return 0;
}
