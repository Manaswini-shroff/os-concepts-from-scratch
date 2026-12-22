/*
 * memory_block.h - Memory Block Metadata Structures
 *
 * Every allocated or free region in the simulated heap is prefixed by a
 * mem_block_t header.  The headers form a doubly-linked list so that the
 * allocator can:
 *   - Traverse forward for allocation searches (first-fit / best-fit / worst-fit).
 *   - Traverse backward for coalescing adjacent free blocks in O(1).
 *
 * A magic number (0xDEADBEEF) is stored in every header; on free() the
 * allocator verifies the magic to detect heap corruption or double-free bugs.
 *
 * Layout in memory:
 *
 *   [ mem_block_t header ][ user payload ... ][ mem_block_t header ][ ... ]
 *   ^                     ^
 *   |                     +-- pointer returned to user (header + 1)
 *   +-- start of block
 */

#ifndef MEMORY_BLOCK_H
#define MEMORY_BLOCK_H

#include <stddef.h>

typedef struct mem_block {
    size_t            size;    /* Payload size (bytes, excluding this header)   */
    int               is_free; /* 1 = free, 0 = allocated                      */
    struct mem_block  *next;   /* Next block in address order                   */
    struct mem_block  *prev;   /* Previous block (enables O(1) coalescing)      */
    unsigned int      magic;   /* 0xDEADBEEF - corruption sentinel             */
} mem_block_t;

#define BLOCK_HEADER_SIZE  sizeof(mem_block_t)
#define MAGIC_NUMBER       0xDEADBEEF
#define HEAP_SIZE          (1024 * 1024)   /* 1 MB simulated heap */

#endif /* MEMORY_BLOCK_H */
