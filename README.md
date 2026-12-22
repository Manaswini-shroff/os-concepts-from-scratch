# OS Concepts From Scratch

Implementations of core operating system concepts built from the ground up in **C**, **C++**, and **Python**. Each module demonstrates fundamental OS mechanisms with real, working code, comprehensive tests, and detailed design documentation.

| Component | Language | Key Concepts |
|-----------|----------|-------------|
| **Thread Pool** | C | POSIX / Win32 threads, mutexes, condition variables, producer-consumer |
| **Thread Pool (C++17)** | C++ | `std::thread`, `std::future`, RAII, variadic templates, move semantics |
| **Smart Pointers** | C++ | `UniquePtr`, `SharedPtr`, RAII, atomic ref counting, move/copy semantics |
| **Memory Allocator** | C | Heap management, free-list, first/best/worst fit, coalescing, fragmentation |
| **Process Scheduler** | Python | FCFS, SJF, SRTF, Round Robin, Priority, MLFQ, Gantt charts |
| **File System Simulator** | Python | Inodes, directory trees, block allocation, bitmap free-space management |

---

## Architecture Overview

```
os-concepts-from-scratch/
├── src/
│   ├── thread_pool/            # C: multi-threaded work queue
│   ├── thread_pool_cpp/        # C++17: modern thread pool with std::future
│   ├── smart_pointer/          # C++17: UniquePtr & SharedPtr (RAII)
│   ├── memory_allocator/       # C: custom malloc/free
│   ├── process_scheduler/      # Python: 6 scheduling algorithms
│   └── filesystem_simulator/   # Python: inode-based file system
├── tests/                      # C, C++, and Python test suites
├── docs/                       # Design documents
├── Makefile                    # Build & test automation
└── .github/workflows/ci.yml   # CI pipeline
```

---

## 1. Thread Pool (C)

A production-style thread pool with platform abstraction for **Windows** (`CreateThread`, `CRITICAL_SECTION`, `CONDITION_VARIABLE`) and **POSIX** (`pthread`).

### How It Works

```
   Submitter(s)                   Worker Threads
       |                           W1  W2  W3  W4
       |-- submit(func, arg) -->  [ FIFO Work Queue ]
       |                           |   |   |   |
       |                         lock -> dequeue -> unlock -> execute
```

1. Worker threads block on a condition variable when the queue is empty.
2. `thread_pool_submit()` pushes work and signals one worker.
3. `thread_pool_wait()` blocks until `active_tasks == 0 && queue empty`.
4. `thread_pool_destroy()` sets a shutdown flag, broadcasts, and joins all threads.

### Build & Run

```bash
make thread_pool_demo
./thread_pool_demo
```

### API

```c
thread_pool_t *thread_pool_create(size_t num_threads);
int            thread_pool_submit(thread_pool_t *pool, work_func_t func, void *arg);
void           thread_pool_wait(thread_pool_t *pool);
size_t         thread_pool_pending(thread_pool_t *pool);
void           thread_pool_destroy(thread_pool_t *pool);
```

---

## 2. Thread Pool (C++17)

A modern C++ thread pool that replaces the C version's `void*` callbacks with **type-safe futures**, **variadic templates**, and **RAII** lifetime management.

### Improvements Over the C Version

| Aspect | C Version | C++17 Version |
|--------|-----------|---------------|
| Result handling | `void*` — manual casting | `std::future<R>` — type-safe |
| Error propagation | Error codes | Exceptions via `future::get()` |
| Lifetime | Explicit `destroy()` | RAII destructor |
| Task types | `void (*)(void*)` | Any callable (`lambda`, `std::function`, functor) |
| Thread safety | Manual `#ifdef` platform layer | `std::thread`, `std::mutex`, `std::condition_variable` |

### Build & Run

```bash
make thread_pool_cpp_demo
./thread_pool_cpp_demo
```

### API

```cpp
os_concepts::ThreadPool pool(4);

// Submit any callable; returns a future for the result.
auto future = pool.submit([](int x) { return x * x; }, 42);
int result = future.get();  // blocks until done, propagates exceptions

pool.wait_all();             // block until all tasks complete
pool.pending_tasks();        // queued but not started
pool.active_tasks();         // currently executing
pool.thread_count();         // number of worker threads
```

---

## 3. Smart Pointers (C++17)

Custom `UniquePtr<T>` and `SharedPtr<T>` implementations demonstrating RAII, move semantics, and atomic reference counting.

### UniquePtr — Exclusive Ownership

- Non-copyable, movable.
- Calls `delete` in its destructor — no manual cleanup needed.
- `release()` transfers ownership to the caller; `reset()` replaces the managed object.

### SharedPtr — Shared Ownership

- Copyable (increments an `std::atomic<size_t>` reference count).
- Movable (transfers ownership without touching the ref count).
- Deletes the managed object when the last SharedPtr is destroyed.
- Thread-safe ref counting via `std::memory_order_acq_rel`.

### Build & Run

```bash
make smart_pointer_demo
./smart_pointer_demo
```

### API

```cpp
// UniquePtr
auto up = os_concepts::make_unique<MyClass>(args...);
up->method();
MyClass* raw = up.release();   // caller takes ownership

// SharedPtr
auto sp1 = os_concepts::make_shared<MyClass>(args...);
auto sp2 = sp1;                // ref_count == 2
sp1.use_count();               // 2
sp1.reset();                   // sp1 releases; sp2 still valid
```

---

## 4. Memory Allocator (C)

A custom `malloc`/`free` implementation on a 1 MB simulated heap with three placement strategies.

### Allocation Strategies

| Strategy | Selection | Pros | Cons |
|----------|----------|------|------|
| **First Fit** | First block >= size | Fast (short scan) | Fragments heap start |
| **Best Fit** | Smallest block >= size | Minimal waste | Many tiny fragments |
| **Worst Fit** | Largest block | Large remainders | Often worst overall |

### Key Features

- **Block splitting**: allocated block is split if remainder >= 32 bytes
- **Coalescing**: adjacent free blocks are merged on `mem_free()`
- **Corruption detection**: magic number `0xDEADBEEF` verified on every operation
- **Fragmentation metric**: `1 - (largest_free_block / total_free_bytes)`

### Build & Run

```bash
make allocator_demo
./allocator_demo
```

### API

```c
void        mem_init(alloc_strategy_t strategy);
void       *mem_alloc(size_t size);
void        mem_free(void *ptr);
void       *mem_realloc(void *ptr, size_t new_size);
void        mem_dump(void);
mem_stats_t mem_get_stats(void);
void        mem_destroy(void);
```

---

## 5. Process Scheduler (Python)

Simulation of six CPU scheduling algorithms, all evaluated on the same workload for fair comparison.

### Algorithms

| Algorithm | Type | Key Property |
|-----------|------|-------------|
| **FCFS** | Non-preemptive | Simple, convoy effect |
| **SJF** | Non-preemptive | Optimal avg wait (if burst known) |
| **SRTF** | Preemptive | Min avg wait, high context switches |
| **Round Robin** | Preemptive | Fair, configurable quantum |
| **Priority** | Both modes | Risk of starvation |
| **MLFQ** | Preemptive | Adaptive, 3 queues with aging |

### Run

```bash
python -m src.process_scheduler.demo_scheduler
```

### Output Includes
- Colour-coded Gantt charts (via `rich`)
- Per-process metrics table (turnaround, waiting, response times)
- Side-by-side algorithm comparison with best-performer highlights

---

## 6. File System Simulator (Python)

An inode-based file system with an interactive shell, modelled after Unix/ext2.

### Design

```
                    +-----------+
                    | FileSystem|  <-- high-level API
                    +-----+-----+
                          |
              +-----------+-----------+
              |           |           |
         +----+----+ +----+----+ +---+---+
         |Directory| |FileOps  | |InodeTab|
         +---------+ +---------+ +--------+
                          |
                   +------+------+
                   |DiskBlockMgr |  <-- block I/O + bitmap
                   +-------------+
```

### Interactive Shell

```bash
python -m src.filesystem_simulator.demo_filesystem
```

Commands: `ls`, `cd`, `mkdir`, `rmdir`, `touch`, `echo "text" > file`, `cat`, `rm`, `stat`, `df`, `pwd`, `tree`, `debug`, `help`, `exit`

---

## Building & Testing

### Prerequisites

- **C**: GCC or Clang with C11 support, POSIX threads (or Windows)
- **C++**: GCC 7+ or Clang 5+ with C++17 support
- **Python**: 3.9+ with `pip install rich pytest`

### Build Everything

```bash
make all            # Build C and C++ demos
```

### Run All Tests

```bash
make test           # C + C++ + Python tests
make test_c         # C tests only
make test_cpp       # C++ tests only
make test_python    # Python tests only
```

### Individual Test Suites

```bash
# C (thread pool)
gcc -Wall -Wextra -std=c11 -pthread -o test_tp tests/test_thread_pool.c \
    src/thread_pool/thread_pool.c src/thread_pool/work_queue.c && ./test_tp

# C (allocator)
gcc -Wall -Wextra -std=c11 -o test_alloc tests/test_allocator.c \
    src/memory_allocator/allocator.c && ./test_alloc

# C++ (thread pool)
g++ -Wall -Wextra -std=c++17 -pthread -o test_tp_cpp \
    tests/test_thread_pool_cpp.cpp src/thread_pool_cpp/thread_pool.cpp && ./test_tp_cpp

# C++ (smart pointers)
g++ -Wall -Wextra -std=c++17 -o test_sp tests/test_smart_pointer.cpp && ./test_sp

# Python
python -m pytest tests/ -v
```

---

## Continuous Integration

The GitHub Actions workflow (`.github/workflows/ci.yml`) runs on every push and PR:

1. **C job**: builds demos, runs thread pool and allocator tests on Ubuntu
2. **Python job**: matrix-tests across Python 3.9-3.12, lints with flake8, runs pytest

---

## Design Documents

| Document | Description |
|----------|------------|
| [`docs/thread_pool_design.md`](docs/thread_pool_design.md) | Thread pool architecture, synchronisation primitives, shutdown protocol |
| [`docs/cpp_design.md`](docs/cpp_design.md) | C++ design rationale: RAII, smart pointers, C vs C++ thread pool comparison |
| [`docs/allocator_design.md`](docs/allocator_design.md) | Allocation strategies compared with fragmentation data |
| [`docs/scheduler_comparison.md`](docs/scheduler_comparison.md) | All 6 algorithms benchmarked on same workload |
| [`docs/filesystem_design.md`](docs/filesystem_design.md) | Inode-based FS architecture, comparison with ext4/NTFS |

---

## Skills Demonstrated

- **Operating Systems**: process scheduling, memory management, file systems, concurrency
- **System-Level Development**: C with POSIX/Win32 threading, manual memory management
- **Modern C++**: RAII, move semantics, `std::future`, `std::atomic`, variadic templates, smart pointers
- **Software Engineering**: modular design, comprehensive testing, CI/CD, documentation
- **Debugging & Analysis**: heap corruption detection, fragmentation metrics, algorithm comparison
- **Cross-Platform**: `#ifdef _WIN32` abstraction for Windows + Linux builds

---

## License

MIT License. See [LICENSE](LICENSE).
