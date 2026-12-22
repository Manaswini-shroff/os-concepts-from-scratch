"""
inode.py - Inode Data Structure

An inode (index node) is the fundamental on-disk metadata structure used by
Unix-like file systems (ext2/3/4, UFS, XFS, etc.).  Each file or directory
has exactly one inode that stores:

    - File type and permissions
    - Owner information
    - Timestamps (created, modified)
    - Size in bytes
    - Pointers to the data blocks on disk

In this simulation the inode table is an in-memory dictionary mapping
inode_number -> Inode.  Real file systems store inodes in a fixed region
of the disk partition.
"""

from dataclasses import dataclass, field
from datetime import datetime
from typing import List


@dataclass
class Inode:
    """Simulated inode metadata record."""
    inode_number: int
    file_type: str                              # 'file' or 'directory'
    size: int = 0
    block_pointers: List[int] = field(default_factory=list)   # direct block indices
    created_at: str = ""
    modified_at: str = ""
    permissions: str = "rwxr-xr-x"
    owner: str = "user"
    link_count: int = 1

    def __post_init__(self):
        now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        if not self.created_at:
            self.created_at = now
        if not self.modified_at:
            self.modified_at = now

    def touch(self):
        """Update the modification timestamp."""
        self.modified_at = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    def __repr__(self):
        kind = "d" if self.file_type == "directory" else "-"
        return (f"Inode(#{self.inode_number}, {kind}{self.permissions}, "
                f"size={self.size}, blocks={self.block_pointers})")


class InodeTable:
    """In-memory inode table with allocation tracking."""

    def __init__(self, max_inodes: int = 256):
        self.max_inodes = max_inodes
        self.table: dict = {}           # inode_number -> Inode
        self._next_ino = 0

    def allocate(self, file_type: str) -> Inode:
        """Allocate a new inode and return it, or raise if table is full."""
        if len(self.table) >= self.max_inodes:
            raise OSError("Inode table full: no free inodes")
        ino = self._next_ino
        self._next_ino += 1
        inode = Inode(inode_number=ino, file_type=file_type)
        self.table[ino] = inode
        return inode

    def get(self, ino: int) -> Inode:
        """Look up an inode by number."""
        if ino not in self.table:
            raise FileNotFoundError(f"Inode {ino} not found")
        return self.table[ino]

    def free(self, ino: int) -> None:
        """Release an inode."""
        if ino in self.table:
            del self.table[ino]

    @property
    def used(self) -> int:
        return len(self.table)

    @property
    def free_count(self) -> int:
        return self.max_inodes - self.used
