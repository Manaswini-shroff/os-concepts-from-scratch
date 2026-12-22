"""
test_filesystem.py - Pytest tests for the file system simulator

Run:
    python -m pytest tests/test_filesystem.py -v
"""

import sys
import os
import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from src.filesystem_simulator.filesystem import FileSystem
from src.filesystem_simulator.inode import InodeTable, Inode
from src.filesystem_simulator.disk_block import DiskBlockManager
from src.filesystem_simulator.directory import Directory


# ----------------------------------------------------------------
#  Fixtures
# ----------------------------------------------------------------

@pytest.fixture
def fs():
    """Return a mounted FileSystem for each test."""
    filesystem = FileSystem(num_blocks=64, max_inodes=128)
    filesystem.mount()
    yield filesystem
    filesystem.unmount()


# ================================================================
#  Directory tests
# ================================================================

class TestDirectories:
    def test_mkdir(self, fs):
        fs.mkdir("/home")
        entries = fs.ls("/")
        assert any("home" in e for e in entries)

    def test_mkdir_nested(self, fs):
        fs.mkdir("/home")
        fs.mkdir("/home/user")
        entries = fs.ls("/home")
        assert any("user" in e for e in entries)

    def test_rmdir_empty(self, fs):
        fs.mkdir("/tmp")
        fs.rmdir("/tmp")
        entries = fs.ls("/")
        assert not any("tmp" in e for e in entries)

    def test_rmdir_non_empty_raises(self, fs):
        fs.mkdir("/data")
        fs.touch("/data/file.txt")
        with pytest.raises(OSError):
            fs.rmdir("/data")

    def test_cd_and_pwd(self, fs):
        fs.mkdir("/home")
        fs.cd("/home")
        assert fs.pwd() == "/home"

    def test_cd_dotdot(self, fs):
        fs.mkdir("/home")
        fs.cd("/home")
        fs.cd("..")
        assert fs.pwd() == "/"

    def test_mkdir_duplicate_raises(self, fs):
        fs.mkdir("/docs")
        with pytest.raises(FileExistsError):
            fs.mkdir("/docs")

    def test_cd_nonexistent_raises(self, fs):
        with pytest.raises(FileNotFoundError):
            fs.cd("/nonexistent")


# ================================================================
#  File tests
# ================================================================

class TestFiles:
    def test_touch_creates_file(self, fs):
        fs.touch("/hello.txt")
        entries = fs.ls("/")
        assert any("hello.txt" in e for e in entries)

    def test_echo_and_cat(self, fs):
        fs.echo("/greeting.txt", "Hello, OS World!")
        content = fs.cat("/greeting.txt")
        assert content == "Hello, OS World!"

    def test_write_overwrites(self, fs):
        fs.echo("/data.txt", "first")
        fs.echo("/data.txt", "second")
        assert fs.cat("/data.txt") == "second"

    def test_rm_file(self, fs):
        fs.touch("/temp.txt")
        fs.rm("/temp.txt")
        entries = fs.ls("/")
        assert not any("temp.txt" in e for e in entries)

    def test_rm_nonexistent_raises(self, fs):
        with pytest.raises(FileNotFoundError):
            fs.rm("/ghost.txt")

    def test_cat_nonexistent_raises(self, fs):
        with pytest.raises(FileNotFoundError):
            fs.cat("/missing.txt")

    def test_rm_directory_raises(self, fs):
        fs.mkdir("/mydir")
        with pytest.raises(IsADirectoryError):
            fs.rm("/mydir")


# ================================================================
#  Stat and df tests
# ================================================================

class TestMetadata:
    def test_stat_file(self, fs):
        fs.echo("/info.txt", "some data")
        info = fs.stat("/info.txt")
        assert info["type"] == "file"
        assert info["size"] == len("some data")
        assert info["inode"] >= 0

    def test_stat_directory(self, fs):
        fs.mkdir("/docs")
        info = fs.stat("/docs")
        assert info["type"] == "directory"

    def test_df(self, fs):
        info = fs.df()
        assert info["total_blocks"] == 64
        assert info["free_blocks"] <= 64
        assert "fragmentation" in info

    def test_df_after_writes(self, fs):
        before = fs.df()
        fs.echo("/big.txt", "x" * 8192)  # 2 blocks
        after = fs.df()
        assert after["used_blocks"] > before["used_blocks"]


# ================================================================
#  Nested path tests
# ================================================================

class TestPaths:
    def test_deep_nesting(self, fs):
        fs.mkdir("/a")
        fs.mkdir("/a/b")
        fs.mkdir("/a/b/c")
        fs.echo("/a/b/c/file.txt", "deep")
        assert fs.cat("/a/b/c/file.txt") == "deep"

    def test_relative_paths(self, fs):
        fs.mkdir("/home")
        fs.cd("/home")
        fs.touch("readme.md")
        entries = fs.ls(".")
        assert any("readme.md" in e for e in entries)

    def test_tree(self, fs):
        fs.mkdir("/src")
        fs.mkdir("/src/lib")
        fs.touch("/src/main.c")
        lines = fs.tree("/")
        assert len(lines) > 0
        assert "/" in lines[0]


# ================================================================
#  Disk block manager tests
# ================================================================

class TestDiskBlocks:
    def test_allocate_and_free(self):
        disk = DiskBlockManager(num_blocks=16)
        idx = disk.allocate_block()
        assert 0 <= idx < 16
        disk.free_block(idx)
        assert disk.bitmap[idx] == 0

    def test_contiguous_allocation(self):
        disk = DiskBlockManager(num_blocks=16)
        blocks = disk.allocate_contiguous(4)
        assert len(blocks) == 4
        # Must be contiguous
        for i in range(1, len(blocks)):
            assert blocks[i] == blocks[i - 1] + 1

    def test_linked_allocation(self):
        disk = DiskBlockManager(num_blocks=16)
        # Fragment the disk first
        a = disk.allocate_block()
        b = disk.allocate_block()
        disk.free_block(a)
        # Linked should still work
        blocks = disk.allocate_linked(3)
        assert len(blocks) == 3

    def test_disk_full_raises(self):
        disk = DiskBlockManager(num_blocks=4)
        for _ in range(4):
            disk.allocate_block()
        with pytest.raises(OSError):
            disk.allocate_block()

    def test_write_read_block(self):
        disk = DiskBlockManager(num_blocks=4)
        idx = disk.allocate_block()
        disk.write_block(idx, b"Hello, Blocks!")
        data = disk.read_block(idx)
        assert data[:14] == b"Hello, Blocks!"


# ================================================================
#  Inode table tests
# ================================================================

class TestInodeTable:
    def test_allocate_inode(self):
        table = InodeTable(max_inodes=8)
        inode = table.allocate("file")
        assert inode.file_type == "file"
        assert inode.inode_number >= 0

    def test_inode_table_full(self):
        table = InodeTable(max_inodes=2)
        table.allocate("file")
        table.allocate("directory")
        with pytest.raises(OSError):
            table.allocate("file")

    def test_free_inode(self):
        table = InodeTable(max_inodes=4)
        inode = table.allocate("file")
        ino = inode.inode_number
        table.free(ino)
        with pytest.raises(FileNotFoundError):
            table.get(ino)


# ================================================================
#  Edge cases
# ================================================================

class TestEdgeCases:
    def test_unmounted_raises(self):
        fs_obj = FileSystem()
        with pytest.raises(OSError):
            fs_obj.ls()

    def test_empty_file(self, fs):
        fs.touch("/empty.txt")
        content = fs.cat("/empty.txt")
        assert content == ""
