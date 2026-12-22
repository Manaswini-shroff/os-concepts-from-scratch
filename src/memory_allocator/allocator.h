/*
 * allocator.h - Custom Memory Allocator API
 *
 * Provides malloc/free-style allocation on a simulated 1 MB heap using
 * three classic placement strategies:
 *
 *   FIRST_FIT  - Pick the first free block large enough.
 *                Fast (short scan) but can cause external fragmentation
 *                at the beginning of the heap.
 *
 *   BEST_FIT   - Pick the smallest free block that satisfies the request.
 *                Minimises leftover waste per allocation but may leave
 *                many tiny unusable fragments (high external fragmentation).
 *
 *   WORST_FIT  - Pick the largest free block.
 *                Leaves the largest possible remainder, hoping it will
 *                still be useful.  Often performs poorly in practice.
 *
 * Key OS concepts demonstrated:
 *   - Heap management, free-list traversal
 *   - Block splitting and coalescing
 *   - Fragmentation measurement
 */

#ifndef ALLOCATOR_H
#define ALLOCATOR_H

#include <stddef.h>

/* Allocation strategy selector */
typedef enum {
    STRATEGY_FIRST_FIT,
    STRATEGY_BEST_FIT,
    STRATEGY_WORST_FIT
} alloc_strategy_t;

/* Initialise the allocator with the chosen strategy */
void  mem_init(alloc_strategy_t strategy);

/* Allocate `size` bytes; returns pointer to usable region or NULL */
void *mem_alloc(size_t size);

/* Free a previously-allocated pointer */
void  mem_free(void *ptr);

/* Resize an allocation (may move it) */
void *mem_realloc(void *ptr, size_t new_size);

/* Print a visual dump of the heap to stdout */
void  mem_dump(void);

/* Allocator statistics snapshot */
typedef struct {
    size_t total_heap_size;
    size_t used_bytes;
    size_t free_bytes;
    size_t num_allocations;
    size_t num_free_blocks;
    double fragmentation_ratio;   /* 1 - (largest_free / total_free) */
} mem_stats_t;

mem_stats_t mem_get_stats(void);

/* Release all allocator state */
void mem_destroy(void);

#endif /* ALLOCATOR_H */
