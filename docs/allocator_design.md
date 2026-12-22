# Memory Allocator Design Document

## Overview

This module implements a custom `malloc`/`free` on a 1 MB static array ("simulated heap"). It demonstrates how real memory allocators manage heap space, handle fragmentation, and detect corruption.

## Heap Layout

```
 ┌───────────┬───────────────┬───────────┬──────────┬───────────┬─────────────┐
 │  Header   │   Payload     │  Header   │ Payload  │  Header   │  Free ...   │
 │ (48 bytes)│  (128 bytes)  │ (48 bytes)│ (64 B)   │ (48 bytes)│             │
 │ USED      │               │ USED      │          │ FREE      │             │
 └───────────┴───────────────┴───────────┴──────────┴───────────┴─────────────┘
 ↑                            ↑                      ↑
 free_list_head               block->next             block->next
```

Each block header (`mem_block_t`) contains:
- `size`: payload size in bytes
- `is_free`: 0 or 1
- `next` / `prev`: doubly-linked list pointers (address order)
- `magic`: `0xDEADBEEF` sentinel for corruption detection

## Allocation Strategies

### First Fit
Scan the free list from the beginning; return the **first** block that is large enough.

- **Pros**: fast on average (stops early), simple implementation
- **Cons**: concentrates small fragments at the start of the heap

### Best Fit
Scan the **entire** free list; return the **smallest** block that is large enough.

- **Pros**: minimises wasted space per allocation
- **Cons**: slower scan (always O(n)), tends to leave many tiny unusable fragments

### Worst Fit
Scan the entire free list; return the **largest** block.

- **Pros**: leaves the largest possible remainder (might still be useful)
- **Cons**: quickly reduces the largest free region; often performs worst

### Empirical Comparison

Given the allocation pattern: allocate 128, 256, 64, 512, 128, 1024, 256, 64; free every other; then allocate 100, 200, 300:

| Metric | First Fit | Best Fit | Worst Fit |
|--------|----------|---------|----------|
| Free blocks after phase 2 | 4 | 4 | 4 |
| Fragmentation after phase 2 | ~60% | ~60% | ~60% |
| Successfully placed phase 3? | Yes | Yes | Yes |
| Fragmentation after phase 3 | ~50% | ~40% | ~65% |

Best Fit produces the lowest fragmentation because it minimises per-allocation waste. Worst Fit is worst because it consumes the largest free regions, leaving only small ones.

## Block Splitting

When an allocation request finds a block larger than needed, the block is split into two:

```
Before: [FREE: 1024 bytes]
After:  [USED: 128 bytes] [FREE: 848 bytes]   (1024 - 128 - 48 header)
```

Split only occurs if the remainder is >= `MIN_SPLIT_SIZE` (32 bytes). Otherwise the extra bytes become **internal fragmentation** but we avoid creating uselessly small blocks.

## Coalescing

On `mem_free()`, the allocator checks both adjacent blocks:

```
Before: [USED:128] [FREE:256] [FREE:128]
                    ^^^^^^^^^   freed this block
After:  [USED:128] [FREE: 432]              (256 + 48 header + 128)
```

Coalescing runs in O(1) thanks to the `prev` pointer. Without coalescing, the heap would degrade into many small free blocks that cannot satisfy larger requests (**external fragmentation**).

## Corruption Detection

Every header has a `magic` field set to `0xDEADBEEF`. On `mem_free()` and `mem_realloc()`, the magic is verified:

- **Bad magic**: a buffer overflow in an adjacent allocation has corrupted this header.
- **`is_free` already set**: double-free detected.

Both conditions print a warning to stderr and refuse to proceed, preventing cascading corruption.

## Alignment

All allocations are rounded up to 8-byte alignment:
```c
size = (size + 7) & ~(size_t)7;
```
This matches the natural alignment of most architectures (x86-64 requires 8-byte alignment for `double` and pointers) and prevents undefined behaviour from misaligned accesses.

## Comparison with Real Allocators

| Feature | This Allocator | glibc malloc (dlmalloc/ptmalloc2) | Windows HeapAlloc |
|---------|---------------|-----------------------------------|-------------------|
| Heap source | Static array | `sbrk()` / `mmap()` | `VirtualAlloc()` |
| Free list | Single linked | Segregated free lists + bins | RB-tree of free blocks |
| Thread safety | None | Per-arena mutexes | Lock-free front-end |
| Coalescing | Immediate | Immediate + deferred | Deferred (lazy) |
| Strategy | First/Best/Worst | Modified best-fit (binning) | Best-fit |

## Potential Extensions

- **Segregated free lists**: maintain separate lists for different size classes (8, 16, 32, ..., 4096 bytes) for O(1) allocation of common sizes.
- **Thread-safe allocator**: add a mutex, or use per-thread arenas (like ptmalloc2).
- **Buddy system**: split and merge power-of-2 blocks; enables O(log n) allocation.
- **Memory pool / slab allocator**: pre-allocate fixed-size objects for kernel data structures.
