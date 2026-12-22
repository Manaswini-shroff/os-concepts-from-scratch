# File System Design Document

## Overview

This module simulates a Unix-like inode-based file system in Python. It models the key abstractions found in ext2/ext3/ext4: inodes, directory entries, block allocation with a bitmap, and hierarchical path resolution.

## Architecture

```
  ┌─────────────────────────────────────────────────────┐
  │                    FileSystem                        │
  │   (mount, mkdir, touch, echo, cat, rm, ls, cd, pwd) │
  └──────────────┬──────────────────────────────────────┘
                 │
     ┌───────────┼───────────┐
     │           │           │
  ┌──┴──┐   ┌───┴──┐    ┌───┴────┐
  │ Dir │   │FileOp│    │InodeTbl│
  └──┬──┘   └───┬──┘    └───┬────┘
     │           │           │
     │       ┌───┴───────────┘
     │       │
  ┌──┴───────┴──┐
  │DiskBlockMgr │
  │  (bitmap +  │
  │   blocks)   │
  └─────────────┘
```

### Component Responsibilities

| Component | Role |
|-----------|------|
| `FileSystem` | Top-level API; path resolution; mounts the root directory |
| `Directory` | In-memory directory entry list (name -> inode); `.` and `..` |
| `FileOperations` | Translates byte streams to/from disk blocks via inode pointers |
| `InodeTable` | Allocates, looks up, and frees inodes |
| `DiskBlockManager` | Fixed-size block array + bitmap; allocate/free/read/write blocks |

## Inode Structure

```python
@dataclass
class Inode:
    inode_number: int           # Unique identifier
    file_type: str              # 'file' or 'directory'
    size: int                   # File size in bytes
    block_pointers: List[int]   # Indices into the disk block array
    created_at: str             # Timestamp
    modified_at: str            # Timestamp
    permissions: str            # e.g., "rwxr-xr-x"
    owner: str                  # e.g., "user"
    link_count: int             # Number of hard links
```

In a real file system (ext2), an inode is a 128-byte or 256-byte structure stored in a fixed inode table on disk. It contains 12 direct block pointers, 1 single-indirect, 1 double-indirect, and 1 triple-indirect pointer.

Our simulation simplifies this to a Python list of direct pointers; for files smaller than a few blocks, this is equivalent.

## Directory Representation

A directory is a special file whose "contents" are a list of `(name, inode_number)` entries. Every directory has:

- `.` pointing to itself
- `..` pointing to its parent

```
Directory inode #3:
  .       -> 3
  ..      -> 0  (parent = root)
  src     -> 5
  README  -> 7
```

## Disk Block Management

### Bitmap Free-Space Tracking

```
Block bitmap: ##..#.##..........
              ↑↑  ↑ ↑↑
              used  used
                free
```

`#` = allocated, `.` = free. Allocation scans the bitmap for the first `0` bit and sets it. Freeing a block clears its bit.

### Allocation Strategies

| Strategy | Method | Pros | Cons |
|----------|--------|------|------|
| **Contiguous** | N consecutive blocks | Excellent sequential I/O | External fragmentation; must compact |
| **Linked** | Blocks linked in a chain | No external fragmentation | Poor random access; pointer overhead |
| **Indexed** | One index block + data blocks | Good random access | Index block overhead (wastes 1 block) |

Our simulation defaults to **linked allocation** for simplicity: `allocate_linked(n)` returns any `n` free blocks regardless of contiguity.

## Path Resolution

```
Resolve "/home/user/file.txt":
  1. Start at inode 0 (root)
  2. Look up "home" in root's directory -> inode 2
  3. Look up "user" in inode 2's directory -> inode 5
  4. Look up "file.txt" in inode 5's directory -> inode 8
  5. Return inode 8
```

Relative paths start from `cwd_inode` instead of inode 0.

## File Operations

### Create
1. Allocate a new inode (type=file).
2. Encode content to bytes.
3. Calculate blocks needed: `ceil(len(data) / 4096)`.
4. Allocate blocks via `DiskBlockManager`.
5. Write data chunks to blocks.
6. Update inode's `block_pointers`, `size`, `modified_at`.
7. Add a directory entry in the parent directory.

### Read
1. Resolve path to inode.
2. Read `size` bytes from `block_pointers` sequentially.
3. Decode and return as string.

### Delete
1. Free all blocks in `block_pointers`.
2. Remove directory entry from parent.
3. Free the inode.

## Error Handling

| Condition | Exception |
|-----------|-----------|
| File not found | `FileNotFoundError` |
| File already exists | `FileExistsError` |
| Not a directory | `NotADirectoryError` |
| Is a directory (on rm) | `IsADirectoryError` |
| Directory not empty (on rmdir) | `OSError` |
| Disk full | `OSError` |
| Inode table full | `OSError` |
| FS not mounted | `OSError` |

## Comparison with Real File Systems

| Feature | This Simulator | ext4 (Linux) | NTFS (Windows) |
|---------|---------------|-------------|----------------|
| Metadata | Inode table | Inode table (256 B/inode) | MFT (Master File Table) |
| Directories | List of entries | Hash-tree (htree) | B+ tree |
| Block size | 4 KB | 1-64 KB (default 4 KB) | Cluster (default 4 KB) |
| Free space | Bitmap | Block group bitmaps | Bitmap ($Bitmap) |
| Journaling | No | Yes (JBD2) | Yes ($LogFile) |
| Max file size | Limited by blocks | 16 TB | 16 EB |
| Hard links | Simulated (link_count) | Yes | Yes |
| Symlinks | No | Yes | Yes (reparse points) |
| ACLs | Permissions string | POSIX ACLs + xattr | DACLs / SACLs |

## Potential Extensions

- **Journaling**: write-ahead log to ensure consistency after crashes.
- **Caching**: block cache (buffer cache) to reduce disk reads.
- **Symbolic links**: inode type `symlink` with target path stored in data blocks.
- **Access control lists**: role-based permissions beyond rwxr-xr-x.
- **Large file support**: indirect block pointers for files spanning many blocks.
