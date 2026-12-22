"""
file_operations.py - File Create / Read / Write / Delete

This module sits between the high-level FileSystem API and the low-level
DiskBlockManager.  It converts byte streams into block-sized chunks, manages
inode block pointers, and updates inode metadata (size, timestamps).

Operations:
    create_file(path, content) -> inode_number
    read_file(inode)           -> content (str)
    write_file(inode, content) - overwrite
    append_file(inode, content)
    delete_file(inode)         - free blocks, free inode
"""

import math
from typing import Optional

from .inode import Inode, InodeTable
from .disk_block import DiskBlockManager, BLOCK_SIZE


class FileOperations:
    """Mid-level file I/O on top of block storage and inodes."""

    def __init__(self, disk: DiskBlockManager, inode_table: InodeTable):
        self.disk = disk
        self.inode_table = inode_table

    # ----------------------------------------------------------------
    #  Helpers
    # ----------------------------------------------------------------

    @staticmethod
    def _blocks_needed(size: int) -> int:
        """How many blocks are required for `size` bytes."""
        if size == 0:
            return 0
        return math.ceil(size / BLOCK_SIZE)

    def _write_data_to_blocks(self, data: bytes, blocks: list) -> None:
        """Distribute `data` across the given block indices."""
        offset = 0
        for blk in blocks:
            chunk = data[offset:offset + BLOCK_SIZE]
            self.disk.write_block(blk, chunk)
            offset += BLOCK_SIZE

    def _read_data_from_blocks(self, blocks: list, size: int) -> bytes:
        """Read `size` bytes back from the given block indices."""
        data = b""
        remaining = size
        for blk in blocks:
            raw = self.disk.read_block(blk)
            take = min(BLOCK_SIZE, remaining)
            data += raw[:take]
            remaining -= take
            if remaining <= 0:
                break
        return data

    # ----------------------------------------------------------------
    #  Public API
    # ----------------------------------------------------------------

    def create_file(self, content: str = "") -> Inode:
        """
        Allocate an inode for a new regular file, write content to disk
        blocks, and return the inode.
        """
        inode = self.inode_table.allocate("file")
        if content:
            self._do_write(inode, content.encode("utf-8"))
        return inode

    def read_file(self, inode: Inode) -> str:
        """Read the full contents of a file and return as string."""
        if inode.file_type != "file":
            raise IsADirectoryError(f"Inode {inode.inode_number} is a directory")
        if inode.size == 0:
            return ""
        data = self._read_data_from_blocks(inode.block_pointers, inode.size)
        return data.decode("utf-8", errors="replace")

    def write_file(self, inode: Inode, content: str) -> None:
        """Overwrite the file's contents."""
        if inode.file_type != "file":
            raise IsADirectoryError(f"Inode {inode.inode_number} is a directory")
        # Free existing blocks
        for blk in inode.block_pointers:
            self.disk.free_block(blk)
        inode.block_pointers = []
        inode.size = 0
        self._do_write(inode, content.encode("utf-8"))

    def append_file(self, inode: Inode, content: str) -> None:
        """Append content to an existing file."""
        if inode.file_type != "file":
            raise IsADirectoryError(f"Inode {inode.inode_number} is a directory")
        existing = b""
        if inode.size > 0:
            existing = self._read_data_from_blocks(inode.block_pointers, inode.size)
        # Free old blocks and rewrite everything (simple approach)
        for blk in inode.block_pointers:
            self.disk.free_block(blk)
        inode.block_pointers = []
        inode.size = 0
        new_data = existing + content.encode("utf-8")
        self._do_write(inode, new_data)

    def delete_file(self, inode: Inode) -> None:
        """Free all blocks and release the inode."""
        for blk in inode.block_pointers:
            self.disk.free_block(blk)
        self.inode_table.free(inode.inode_number)

    # ----------------------------------------------------------------
    #  Internal
    # ----------------------------------------------------------------

    def _do_write(self, inode: Inode, data: bytes) -> None:
        """Write raw bytes to disk, updating inode metadata."""
        num_blocks = self._blocks_needed(len(data))
        if num_blocks == 0:
            return
        blocks = self.disk.allocate_linked(num_blocks)
        self._write_data_to_blocks(data, blocks)
        inode.block_pointers = blocks
        inode.size = len(data)
        inode.touch()
