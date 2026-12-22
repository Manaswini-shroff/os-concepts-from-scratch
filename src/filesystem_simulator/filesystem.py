"""
filesystem.py - Simple File System Simulator

Combines inodes, directories, disk blocks, and file operations into a
complete file system interface.  Supports:

    mkdir, rmdir, touch, cat, echo, ls, cd, pwd, stat, df, tree

Path resolution handles both absolute ("/foo/bar") and relative ("bar")
paths.  The root directory is always inode 0.

Design mirrors a simplified Unix VFS layer:
    1. Resolve path to an inode via directory traversal.
    2. Perform the requested operation using FileOperations / Directory.
    3. Update metadata (timestamps, link counts).
"""

from typing import Dict, List, Optional, Tuple

from .inode import Inode, InodeTable
from .disk_block import DiskBlockManager, DiskStats
from .directory import Directory
from .file_operations import FileOperations


class FileSystem:
    """Main file system interface."""

    def __init__(self, num_blocks: int = 256, max_inodes: int = 256):
        self.disk = DiskBlockManager(num_blocks)
        self.inode_table = InodeTable(max_inodes)
        self.file_ops = FileOperations(self.disk, self.inode_table)
        self.directories: Dict[int, Directory] = {}  # inode -> Directory
        self.cwd_inode: int = 0  # current working directory
        self.mounted = False

    # ----------------------------------------------------------------
    #  Mount / Unmount
    # ----------------------------------------------------------------

    def mount(self) -> None:
        """Initialise the file system with a root directory."""
        root_inode = self.inode_table.allocate("directory")
        root_dir = Directory(root_inode.inode_number, root_inode.inode_number)
        self.directories[root_inode.inode_number] = root_dir
        self.cwd_inode = root_inode.inode_number
        self.mounted = True

    def unmount(self) -> None:
        """Unmount the file system."""
        self.mounted = False

    # ----------------------------------------------------------------
    #  Path resolution
    # ----------------------------------------------------------------

    def _split_path(self, path: str) -> Tuple[int, List[str]]:
        """
        Split a path into (starting inode, list of components).
        Absolute paths start from root; relative from cwd.
        """
        if path.startswith("/"):
            start = 0  # root inode
            path = path[1:]
        else:
            start = self.cwd_inode

        parts = [p for p in path.split("/") if p]
        return start, parts

    def _resolve_path(self, path: str) -> int:
        """Resolve a path to its inode number. Raises FileNotFoundError."""
        ino, parts = self._split_path(path)
        for part in parts:
            if ino not in self.directories:
                raise NotADirectoryError(f"'{part}' is not a directory")
            dir_obj = self.directories[ino]
            child_ino = dir_obj.lookup(part)
            if child_ino is None:
                raise FileNotFoundError(f"'{part}' not found")
            ino = child_ino
        return ino

    def _resolve_parent(self, path: str) -> Tuple[int, str]:
        """Resolve the parent directory and return (parent_inode, basename)."""
        ino, parts = self._split_path(path)
        if not parts:
            raise ValueError("Empty path")
        basename = parts[-1]
        for part in parts[:-1]:
            if ino not in self.directories:
                raise NotADirectoryError(f"'{part}' is not a directory")
            dir_obj = self.directories[ino]
            child_ino = dir_obj.lookup(part)
            if child_ino is None:
                raise FileNotFoundError(f"'{part}' not found")
            ino = child_ino
        return ino, basename

    # ----------------------------------------------------------------
    #  Directory operations
    # ----------------------------------------------------------------

    def mkdir(self, path: str) -> None:
        """Create a new directory."""
        self._check_mounted()
        parent_ino, name = self._resolve_parent(path)
        if parent_ino not in self.directories:
            raise NotADirectoryError("Parent is not a directory")
        parent_dir = self.directories[parent_ino]
        if parent_dir.lookup(name) is not None:
            raise FileExistsError(f"'{name}' already exists")
        new_inode = self.inode_table.allocate("directory")
        new_dir = Directory(new_inode.inode_number, parent_ino)
        self.directories[new_inode.inode_number] = new_dir
        parent_dir.add_entry(name, new_inode.inode_number)

    def rmdir(self, path: str) -> None:
        """Remove an empty directory."""
        self._check_mounted()
        parent_ino, name = self._resolve_parent(path)
        parent_dir = self.directories[parent_ino]
        child_ino = parent_dir.lookup(name)
        if child_ino is None:
            raise FileNotFoundError(f"'{name}' not found")
        if child_ino not in self.directories:
            raise NotADirectoryError(f"'{name}' is not a directory")
        child_dir = self.directories[child_ino]
        if not child_dir.is_empty():
            raise OSError(f"Directory '{name}' is not empty")
        parent_dir.remove_entry(name)
        del self.directories[child_ino]
        self.inode_table.free(child_ino)

    def ls(self, path: str = ".") -> List[str]:
        """List entries in a directory."""
        self._check_mounted()
        ino = self._resolve_path(path)
        if ino not in self.directories:
            raise NotADirectoryError(f"Not a directory")
        dir_obj = self.directories[ino]
        result = []
        for entry in dir_obj.list_entries():
            inode = self.inode_table.get(entry.inode_number)
            prefix = "d" if inode.file_type == "directory" else "-"
            result.append(f"{prefix} {entry.name}")
        return result

    def cd(self, path: str) -> None:
        """Change current working directory."""
        self._check_mounted()
        ino = self._resolve_path(path)
        if ino not in self.directories:
            raise NotADirectoryError(f"Not a directory")
        self.cwd_inode = ino

    def pwd(self) -> str:
        """Return the absolute path of the current working directory."""
        self._check_mounted()
        if self.cwd_inode == 0:
            return "/"
        # Walk up via '..' entries to build path
        parts = []
        ino = self.cwd_inode
        visited = set()
        while ino != 0:
            if ino in visited:
                break
            visited.add(ino)
            parent_ino = self.directories[ino].entries.get("..", 0)
            # Find name of ino in parent
            if parent_ino in self.directories:
                parent_dir = self.directories[parent_ino]
                for name, child_ino in parent_dir.entries.items():
                    if child_ino == ino and name not in (".", ".."):
                        parts.append(name)
                        break
            ino = parent_ino
        parts.reverse()
        return "/" + "/".join(parts)

    # ----------------------------------------------------------------
    #  File operations
    # ----------------------------------------------------------------

    def touch(self, path: str) -> None:
        """Create an empty file (or update timestamp if exists)."""
        self._check_mounted()
        try:
            ino = self._resolve_path(path)
            self.inode_table.get(ino).touch()
        except FileNotFoundError:
            parent_ino, name = self._resolve_parent(path)
            parent_dir = self.directories[parent_ino]
            inode = self.file_ops.create_file("")
            parent_dir.add_entry(name, inode.inode_number)

    def echo(self, path: str, content: str) -> None:
        """Write content to a file (creates if not exists, overwrites if exists)."""
        self._check_mounted()
        try:
            ino = self._resolve_path(path)
            inode = self.inode_table.get(ino)
            self.file_ops.write_file(inode, content)
        except FileNotFoundError:
            parent_ino, name = self._resolve_parent(path)
            parent_dir = self.directories[parent_ino]
            inode = self.file_ops.create_file(content)
            parent_dir.add_entry(name, inode.inode_number)

    def cat(self, path: str) -> str:
        """Read and return the contents of a file."""
        self._check_mounted()
        ino = self._resolve_path(path)
        inode = self.inode_table.get(ino)
        return self.file_ops.read_file(inode)

    def rm(self, path: str) -> None:
        """Remove a file."""
        self._check_mounted()
        parent_ino, name = self._resolve_parent(path)
        parent_dir = self.directories[parent_ino]
        child_ino = parent_dir.lookup(name)
        if child_ino is None:
            raise FileNotFoundError(f"'{name}' not found")
        inode = self.inode_table.get(child_ino)
        if inode.file_type == "directory":
            raise IsADirectoryError(f"'{name}' is a directory; use rmdir")
        parent_dir.remove_entry(name)
        self.file_ops.delete_file(inode)

    def stat(self, path: str) -> dict:
        """Return inode metadata for a path."""
        self._check_mounted()
        ino = self._resolve_path(path)
        inode = self.inode_table.get(ino)
        return {
            "inode": inode.inode_number,
            "type": inode.file_type,
            "size": inode.size,
            "blocks": len(inode.block_pointers),
            "permissions": inode.permissions,
            "owner": inode.owner,
            "created": inode.created_at,
            "modified": inode.modified_at,
            "links": inode.link_count,
        }

    def df(self) -> dict:
        """Return disk usage statistics."""
        self._check_mounted()
        stats = self.disk.get_stats()
        return {
            "total_blocks": stats.total_blocks,
            "used_blocks": stats.used_blocks,
            "free_blocks": stats.free_blocks,
            "block_size": stats.block_size,
            "total_bytes": stats.total_blocks * stats.block_size,
            "used_bytes": stats.used_blocks * stats.block_size,
            "free_bytes": stats.free_blocks * stats.block_size,
            "fragmentation": f"{stats.fragmentation:.2%}",
            "inodes_used": self.inode_table.used,
            "inodes_free": self.inode_table.free_count,
        }

    def tree(self, path: str = "/", prefix: str = "") -> List[str]:
        """Return a tree-formatted listing."""
        self._check_mounted()
        ino = self._resolve_path(path)
        lines = []
        self._tree_recursive(ino, prefix, lines, is_last=True, is_root=True)
        return lines

    def _tree_recursive(self, ino: int, prefix: str, lines: list,
                        is_last: bool, is_root: bool) -> None:
        inode = self.inode_table.get(ino)
        if is_root:
            lines.append("/")
        if ino in self.directories:
            dir_obj = self.directories[ino]
            entries = dir_obj.list_entries()
            for i, entry in enumerate(entries):
                last = (i == len(entries) - 1)
                connector = "`-- " if last else "|-- "
                child_inode = self.inode_table.get(entry.inode_number)
                suffix = "/" if child_inode.file_type == "directory" else ""
                lines.append(f"{prefix}{connector}{entry.name}{suffix}")
                if child_inode.file_type == "directory":
                    extension = "    " if last else "|   "
                    self._tree_recursive(
                        entry.inode_number, prefix + extension, lines,
                        is_last=last, is_root=False
                    )

    # ----------------------------------------------------------------
    #  Internal helpers
    # ----------------------------------------------------------------

    def _check_mounted(self) -> None:
        if not self.mounted:
            raise OSError("File system not mounted")
