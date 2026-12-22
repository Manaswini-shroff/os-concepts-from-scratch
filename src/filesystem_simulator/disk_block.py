"""
disk_block.py - Disk Block Allocation Manager

Simulates a block device where the disk is divided into fixed-size blocks
(default 4 KB each).  Tracks free/used blocks with a bitmap and supports
three allocation strategies:

    Contiguous  - allocate N consecutive blocks (fast sequential read,
                  but causes external fragmentation; used by older FS)
    Linked      - each block stores a pointer to the next block
                  (no external fragmentation, but poor random access)
    Indexed     - one index block stores pointers to all data blocks
                  (good random access, slight space overhead; used by ext2)

OS concepts: block I/O, free-space management, internal vs. external
fragmentation, bitmap allocation.
"""

from dataclasses import dataclass
from typing import List, Optional


BLOCK_SIZE = 4096  # 4 KB


@dataclass
class DiskStats:
    """Snapshot of disk utilisation."""
    total_blocks: int
    used_blocks: int
    free_blocks: int
    block_size: int
    fragmentation: float  # ratio of non-contiguous free regions


class DiskBlockManager:
    """Simulated disk with block-level allocation."""

    def __init__(self, num_blocks: int = 256):
        self.num_blocks = num_blocks
        self.block_size = BLOCK_SIZE
        # Each slot: None (free) or bytes/bytearray (used)
        self.blocks: List[Optional[bytearray]] = [None] * num_blocks
        # Bitmap: 0 = free, 1 = used
        self.bitmap: List[int] = [0] * num_blocks

    # ----------------------------------------------------------------
    #  Single-block operations
    # ----------------------------------------------------------------

    def allocate_block(self) -> int:
        """Allocate a single free block. Returns block index or raises."""
        for i, used in enumerate(self.bitmap):
            if not used:
                self.bitmap[i] = 1
                self.blocks[i] = bytearray(self.block_size)
                return i
        raise OSError("Disk full: no free blocks")

    def free_block(self, index: int) -> None:
        """Free a previously allocated block."""
        if index < 0 or index >= self.num_blocks:
            raise IndexError(f"Block index {index} out of range")
        self.bitmap[index] = 0
        self.blocks[index] = None

    def read_block(self, index: int) -> bytes:
        """Read the contents of a block."""
        if index < 0 or index >= self.num_blocks:
            raise IndexError(f"Block index {index} out of range")
        if self.blocks[index] is None:
            raise OSError(f"Block {index} is not allocated")
        return bytes(self.blocks[index])

    def write_block(self, index: int, data: bytes) -> None:
        """Write data to an allocated block (truncated/padded to block size)."""
        if index < 0 or index >= self.num_blocks:
            raise IndexError(f"Block index {index} out of range")
        if self.blocks[index] is None:
            self.bitmap[index] = 1
            self.blocks[index] = bytearray(self.block_size)
        buf = self.blocks[index]
        length = min(len(data), self.block_size)
        buf[:length] = data[:length]
        # Zero-fill remainder
        if length < self.block_size:
            buf[length:] = b'\x00' * (self.block_size - length)

    # ----------------------------------------------------------------
    #  Multi-block allocation strategies
    # ----------------------------------------------------------------

    def allocate_contiguous(self, num_needed: int) -> List[int]:
        """Find and allocate `num_needed` contiguous free blocks."""
        start = -1
        count = 0
        for i, used in enumerate(self.bitmap):
            if not used:
                if start == -1:
                    start = i
                count += 1
                if count == num_needed:
                    indices = list(range(start, start + num_needed))
                    for idx in indices:
                        self.bitmap[idx] = 1
                        self.blocks[idx] = bytearray(self.block_size)
                    return indices
            else:
                start = -1
                count = 0
        raise OSError(
            f"Cannot allocate {num_needed} contiguous blocks "
            f"(fragmentation or disk full)"
        )

    def allocate_linked(self, num_needed: int) -> List[int]:
        """Allocate `num_needed` blocks (need not be contiguous).
        Returns list of block indices in linked order."""
        indices = []
        for i, used in enumerate(self.bitmap):
            if not used:
                self.bitmap[i] = 1
                self.blocks[i] = bytearray(self.block_size)
                indices.append(i)
                if len(indices) == num_needed:
                    return indices
        # Roll back partial allocation
        for idx in indices:
            self.free_block(idx)
        raise OSError(f"Disk full: need {num_needed} blocks, found {len(indices)}")

    def allocate_indexed(self, num_needed: int) -> tuple:
        """Allocate an index block + `num_needed` data blocks.
        Returns (index_block, [data_block_indices])."""
        # +1 for the index block itself
        total = num_needed + 1
        indices = []
        for i, used in enumerate(self.bitmap):
            if not used:
                self.bitmap[i] = 1
                self.blocks[i] = bytearray(self.block_size)
                indices.append(i)
                if len(indices) == total:
                    index_block = indices[0]
                    data_blocks = indices[1:]
                    return index_block, data_blocks
        for idx in indices:
            self.free_block(idx)
        raise OSError(f"Disk full: need {total} blocks, found {len(indices)}")

    # ----------------------------------------------------------------
    #  Statistics
    # ----------------------------------------------------------------

    def get_stats(self) -> DiskStats:
        used = sum(self.bitmap)
        free = self.num_blocks - used
        # Fragmentation: count number of free regions
        regions = 0
        in_free = False
        for bit in self.bitmap:
            if bit == 0 and not in_free:
                regions += 1
                in_free = True
            elif bit == 1:
                in_free = False
        frag = 0.0
        if regions > 1:
            frag = 1.0 - (1.0 / regions)
        return DiskStats(
            total_blocks=self.num_blocks,
            used_blocks=used,
            free_blocks=free,
            block_size=self.block_size,
            fragmentation=frag,
        )

    def bitmap_string(self) -> str:
        """Return a visual representation of the bitmap."""
        return "".join("#" if b else "." for b in self.bitmap)
