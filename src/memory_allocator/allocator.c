/*
 * allocator.c - Custom Memory Allocator Implementation
 *
 * Uses a static char array as a simulated heap.  Every region (free or
 * allocated) is preceded by a mem_block_t header.  The headers form a
 * doubly-linked list in address order.
 *
 * Allocation strategies:
 *   FIRST_FIT  - linear scan, pick first suitable block
 *   BEST_FIT   - full scan, pick smallest suitable block
 *   WORST_FIT  - full scan, pick largest block
 *
 * Free performs immediate coalescing with both the previous and next
 * neighbours if they are free, reducing external fragmentation.
 */

#include <stdio.h>
#include <string.h>
#include "allocator.h"
#include "memory_block.h"

/* ------------------------------------------------------------------ */
/*  Simulated heap (static storage, 1 MB)                              */
/* ------------------------------------------------------------------ */
static char             heap[HEAP_SIZE];
static mem_block_t     *free_list_head = NULL;  /* head of block list        */
static alloc_strategy_t current_strategy;
static int              initialised = 0;

/* Minimum split threshold: only split if remainder >= this many bytes */
#define MIN_SPLIT_SIZE  32

/* ------------------------------------------------------------------ */
/*  Helpers                                                            */
/* ------------------------------------------------------------------ */

/* Return a pointer to the user payload that follows the header */
static inline void *block_to_ptr(mem_block_t *blk)
{
    return (void *)((char *)blk + BLOCK_HEADER_SIZE);
}

/* Return the header that precedes a user pointer */
static inline mem_block_t *ptr_to_block(void *ptr)
{
    return (mem_block_t *)((char *)ptr - BLOCK_HEADER_SIZE);
}

/* ------------------------------------------------------------------ */
/*  Initialise the allocator                                           */
/* ------------------------------------------------------------------ */
void mem_init(alloc_strategy_t strategy)
{
    current_strategy = strategy;

    /* Place a single free block covering the entire heap */
    free_list_head = (mem_block_t *)heap;
    free_list_head->size    = HEAP_SIZE - BLOCK_HEADER_SIZE;
    free_list_head->is_free = 1;
    free_list_head->next    = NULL;
    free_list_head->prev    = NULL;
    free_list_head->magic   = MAGIC_NUMBER;

    initialised = 1;
}

/* ------------------------------------------------------------------ */
/*  Strategy-specific block selection                                  */
/* ------------------------------------------------------------------ */

static mem_block_t *find_first_fit(size_t size)
{
    for (mem_block_t *b = free_list_head; b; b = b->next) {
        if (b->is_free && b->size >= size) return b;
    }
    return NULL;
}

static mem_block_t *find_best_fit(size_t size)
{
    mem_block_t *best = NULL;
    for (mem_block_t *b = free_list_head; b; b = b->next) {
        if (b->is_free && b->size >= size) {
            if (!best || b->size < best->size) {
                best = b;
            }
        }
    }
    return best;
}

static mem_block_t *find_worst_fit(size_t size)
{
    mem_block_t *worst = NULL;
    for (mem_block_t *b = free_list_head; b; b = b->next) {
        if (b->is_free && b->size >= size) {
            if (!worst || b->size > worst->size) {
                worst = b;
            }
        }
    }
    return worst;
}

static mem_block_t *find_block(size_t size)
{
    switch (current_strategy) {
        case STRATEGY_FIRST_FIT: return find_first_fit(size);
        case STRATEGY_BEST_FIT:  return find_best_fit(size);
        case STRATEGY_WORST_FIT: return find_worst_fit(size);
        default:                 return find_first_fit(size);
    }
}

/* ------------------------------------------------------------------ */
/*  Split a block if remaining space is large enough                   */
/* ------------------------------------------------------------------ */
static void split_block(mem_block_t *blk, size_t size)
{
    size_t remaining = blk->size - size - BLOCK_HEADER_SIZE;
    if (remaining < MIN_SPLIT_SIZE) return;  /* not worth splitting */

    /* Create a new free block after the allocated region */
    mem_block_t *new_blk = (mem_block_t *)((char *)blk + BLOCK_HEADER_SIZE + size);
    new_blk->size    = remaining;
    new_blk->is_free = 1;
    new_blk->magic   = MAGIC_NUMBER;
    new_blk->next    = blk->next;
    new_blk->prev    = blk;

    if (blk->next) {
        blk->next->prev = new_blk;
    }
    blk->next = new_blk;
    blk->size = size;
}

/* ------------------------------------------------------------------ */
/*  Coalesce adjacent free blocks                                      */
/* ------------------------------------------------------------------ */
static void coalesce(mem_block_t *blk)
{
    /* Merge with next block if free */
    if (blk->next && blk->next->is_free) {
        blk->size += BLOCK_HEADER_SIZE + blk->next->size;
        mem_block_t *after = blk->next->next;
        blk->next = after;
        if (after) after->prev = blk;
    }

    /* Merge with previous block if free */
    if (blk->prev && blk->prev->is_free) {
        blk->prev->size += BLOCK_HEADER_SIZE + blk->size;
        blk->prev->next  = blk->next;
        if (blk->next) blk->next->prev = blk->prev;
        /* blk is now absorbed; no further reference needed */
    }
}

/* ------------------------------------------------------------------ */
/*  Allocate memory                                                    */
/* ------------------------------------------------------------------ */
void *mem_alloc(size_t size)
{
    if (!initialised || size == 0) return NULL;

    /* Align to 8 bytes for performance and correctness */
    size = (size + 7) & ~(size_t)7;

    mem_block_t *blk = find_block(size);
    if (!blk) return NULL;  /* out of memory */

    split_block(blk, size);
    blk->is_free = 0;
    blk->magic   = MAGIC_NUMBER;

    return block_to_ptr(blk);
}

/* ------------------------------------------------------------------ */
/*  Free memory                                                        */
/* ------------------------------------------------------------------ */
void mem_free(void *ptr)
{
    if (!ptr) return;

    mem_block_t *blk = ptr_to_block(ptr);

    /* Corruption / double-free detection */
    if (blk->magic != MAGIC_NUMBER) {
        fprintf(stderr, "mem_free: HEAP CORRUPTION detected (bad magic 0x%X)\n",
                blk->magic);
        return;
    }
    if (blk->is_free) {
        fprintf(stderr, "mem_free: DOUBLE FREE detected at %p\n", ptr);
        return;
    }

    blk->is_free = 1;
    coalesce(blk);
}

/* ------------------------------------------------------------------ */
/*  Reallocate memory                                                  */
/* ------------------------------------------------------------------ */
void *mem_realloc(void *ptr, size_t new_size)
{
    if (!ptr) return mem_alloc(new_size);
    if (new_size == 0) { mem_free(ptr); return NULL; }

    new_size = (new_size + 7) & ~(size_t)7;

    mem_block_t *blk = ptr_to_block(ptr);
    if (blk->magic != MAGIC_NUMBER) return NULL;

    /* Case 1: current block is already big enough */
    if (blk->size >= new_size) {
        split_block(blk, new_size);
        return ptr;
    }

    /* Case 2: next block is free and together they are big enough */
    if (blk->next && blk->next->is_free) {
        size_t combined = blk->size + BLOCK_HEADER_SIZE + blk->next->size;
        if (combined >= new_size) {
            /* absorb next block */
            mem_block_t *after = blk->next->next;
            blk->size = combined;
            blk->next = after;
            if (after) after->prev = blk;
            split_block(blk, new_size);
            return ptr;
        }
    }

    /* Case 3: must relocate */
    void *new_ptr = mem_alloc(new_size);
    if (!new_ptr) return NULL;

    memcpy(new_ptr, ptr, blk->size);
    mem_free(ptr);
    return new_ptr;
}

/* ------------------------------------------------------------------ */
/*  Dump the heap state to stdout                                      */
/* ------------------------------------------------------------------ */
void mem_dump(void)
{
    if (!initialised) {
        printf("Allocator not initialised.\n");
        return;
    }

    printf("Heap layout (total %d bytes):\n", HEAP_SIZE);
    printf("  %-8s  %-10s  %-8s\n", "Offset", "Size", "Status");
    printf("  %-8s  %-10s  %-8s\n", "------", "----", "------");

    for (mem_block_t *b = free_list_head; b; b = b->next) {
        size_t offset = (size_t)((char *)b - heap);
        printf("  %-8zu  %-10zu  %s\n",
               offset, b->size,
               b->is_free ? "[FREE]" : "[USED]");
    }
    printf("\n");
}

/* ------------------------------------------------------------------ */
/*  Collect statistics                                                 */
/* ------------------------------------------------------------------ */
mem_stats_t mem_get_stats(void)
{
    mem_stats_t stats = {0};
    stats.total_heap_size = HEAP_SIZE;

    size_t largest_free = 0;
    for (mem_block_t *b = free_list_head; b; b = b->next) {
        if (b->is_free) {
            stats.free_bytes += b->size;
            stats.num_free_blocks++;
            if (b->size > largest_free) largest_free = b->size;
        } else {
            stats.used_bytes += b->size;
            stats.num_allocations++;
        }
    }

    if (stats.free_bytes > 0) {
        stats.fragmentation_ratio = 1.0 - ((double)largest_free / (double)stats.free_bytes);
    } else {
        stats.fragmentation_ratio = 0.0;
    }

    return stats;
}

/* ------------------------------------------------------------------ */
/*  Cleanup                                                            */
/* ------------------------------------------------------------------ */
void mem_destroy(void)
{
    free_list_head = NULL;
    initialised    = 0;
    memset(heap, 0, HEAP_SIZE);
}
