"""
directory.py - Directory Operations

A directory in a Unix file system is simply a file whose data blocks contain
a list of (name, inode_number) entries.  Special entries '.' (self) and '..'
(parent) allow navigation.

This module models a Directory as a list of entries stored against a
directory inode.  Operations: add_entry, remove_entry, lookup, list_entries.
"""

from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple


@dataclass
class DirectoryEntry:
    """Single entry in a directory listing."""
    name: str
    inode_number: int


class Directory:
    """In-memory directory structure."""

    def __init__(self, inode_number: int, parent_inode: int):
        self.inode_number = inode_number
        self.entries: Dict[str, int] = {}
        # Every directory has '.' and '..'
        self.entries["."] = inode_number
        self.entries[".."] = parent_inode

    def add_entry(self, name: str, inode_number: int) -> None:
        """Add a name -> inode mapping."""
        if name in self.entries:
            raise FileExistsError(f"Entry '{name}' already exists")
        self.entries[name] = inode_number

    def remove_entry(self, name: str) -> int:
        """Remove an entry by name. Returns the inode number removed."""
        if name in (".", ".."):
            raise OSError("Cannot remove '.' or '..' entries")
        if name not in self.entries:
            raise FileNotFoundError(f"Entry '{name}' not found")
        ino = self.entries.pop(name)
        return ino

    def lookup(self, name: str) -> Optional[int]:
        """Look up a name and return its inode number, or None."""
        return self.entries.get(name)

    def list_entries(self) -> List[DirectoryEntry]:
        """Return all directory entries (excluding '.' and '..')."""
        return [
            DirectoryEntry(name=n, inode_number=i)
            for n, i in sorted(self.entries.items())
            if n not in (".", "..")
        ]

    def list_all_entries(self) -> List[DirectoryEntry]:
        """Return all directory entries including '.' and '..'."""
        return [
            DirectoryEntry(name=n, inode_number=i)
            for n, i in sorted(self.entries.items())
        ]

    def is_empty(self) -> bool:
        """A directory is 'empty' if it only has '.' and '..'."""
        return len(self.entries) <= 2

    def child_count(self) -> int:
        """Number of real children (excluding . and ..)."""
        return len(self.entries) - 2
