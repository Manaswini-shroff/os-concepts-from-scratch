# C++ Implementations Design Document

## Why C++ for Systems Programming

C++ is the dominant language for performance-critical systems software (operating systems, databases, game engines, browsers). Three pillars make it uniquely suited:

### RAII (Resource Acquisition Is Initialization)

Every resource (memory, file handle, mutex lock, network socket) is tied to an object's lifetime. When the object goes out of scope, its destructor runs deterministically — no garbage collector, no `finally` blocks, no manual cleanup calls to forget.

```cpp
{
    std::unique_lock<std::mutex> lock(mutex_);  // acquires lock
    // ... critical section ...
}  // lock released here, guaranteed — even if an exception is thrown
```

This eliminates entire categories of bugs: resource leaks, double-free, use-after-close.

### Type Safety and Zero-Cost Abstractions

Templates generate specialised code at compile time. A `std::future<int>` carries its result type through the type system — there is no `void*` casting, no runtime type checks, and the compiler optimises away the abstraction layers.

### Move Semantics

C++11 move semantics allow transferring ownership of expensive resources (heap allocations, file descriptors) in O(1) without copying. This is critical for high-performance systems where copying buffers would be prohibitive.

---

## Thread Pool: C vs C++ Comparison

### Architecture (Shared)

Both implementations follow the same producer-consumer pattern:

```
Submitter(s)  -->  [ FIFO Task Queue ]  -->  Worker Threads
```

Workers block on a condition variable; submitters enqueue work and signal.

### Key Differences

| Aspect | C Implementation | C++17 Implementation |
|--------|-----------------|---------------------|
| **Task type** | `void (*func)(void* arg)` | `std::function<void()>` wrapping any callable |
| **Result passing** | Caller allocates result struct, casts `void*` | `std::future<R>` — type-safe, blocks until ready |
| **Error handling** | Return codes (`-1`), no task-level errors | Exceptions propagate through `future::get()` |
| **Platform layer** | Manual `#ifdef _WIN32` with thin wrappers | `std::thread`, `std::mutex`, `std::condition_variable` (portable) |
| **Lifetime** | `thread_pool_create()` / `thread_pool_destroy()` | Constructor / Destructor (RAII) |
| **Memory management** | `malloc`/`free` for queue nodes | Standard containers (`std::queue`, `std::vector`) |
| **Shutdown safety** | Must remember to call `destroy` | Destructor calls `shutdown()` automatically |

### C: Manual Result Handling

```c
// Submitter must allocate and cast:
typedef struct { int input; int result; } square_work_t;

void compute_square(void* arg) {
    square_work_t* w = (square_work_t*)arg;
    w->result = w->input * w->input;
}

square_work_t work = { .input = 5 };
thread_pool_submit(pool, compute_square, &work);
thread_pool_wait(pool);
printf("Result: %d\n", work.result);  // hope you waited long enough!
```

### C++: Type-Safe Futures

```cpp
auto future = pool.submit([](int x) { return x * x; }, 5);
int result = future.get();  // blocks, type-safe, exception-safe
```

### Performance Characteristics

Both implementations have equivalent performance for the core path (mutex lock, dequeue, unlock, execute). The C++ version adds:

- **Overhead**: One `std::shared_ptr<std::packaged_task>` allocation per submission (~40-80 bytes). This is negligible compared to the cost of the task itself in real workloads.
- **Benefit**: No `void*` casting means the compiler can inline and optimise the actual callable, potentially yielding *better* codegen for small tasks.

---

## Smart Pointers: Preventing Memory Leaks

### The Problem

In C, every `malloc` must have a corresponding `free`. In complex code paths with early returns, exceptions (in C++ code calling C libraries), or branching logic, it is easy to miss a `free`:

```c
void process() {
    char* buf = malloc(1024);
    if (error_condition) return;  // LEAK: buf never freed
    // ...
    free(buf);
}
```

### The Solution: RAII Smart Pointers

```cpp
void process() {
    auto buf = os_concepts::make_unique<char[]>(1024);
    if (error_condition) return;  // OK: ~UniquePtr calls delete[]
    // ...
}  // buf freed automatically
```

### UniquePtr — Exclusive Ownership

Models a single owner. The type system enforces this at compile time: copying is deleted, only moving is allowed.

```
UniquePtr<T> a(new T);
UniquePtr<T> b = a;            // COMPILE ERROR: copy deleted
UniquePtr<T> c = std::move(a); // OK: ownership transferred
// a is now null; c owns the object
```

**Implementation**: a single raw pointer. No reference counting overhead. `sizeof(UniquePtr<T>) == sizeof(T*)`.

### SharedPtr — Shared Ownership with Atomic Reference Counting

Models shared ownership where multiple pointers can refer to the same object. The object is deleted when the last SharedPtr is destroyed.

```
SharedPtr<T> a(new T);    // ref_count = 1
{
    SharedPtr<T> b = a;   // ref_count = 2
}                         // b destroyed, ref_count = 1
// a still valid
```

**Implementation**:
- A raw pointer `T* ptr_` to the managed object.
- A pointer to an `std::atomic<size_t>` control block holding the reference count.
- Copy increments the count with `fetch_add(1, memory_order_relaxed)`.
- Destruction decrements with `fetch_sub(1, memory_order_acq_rel)` and deletes when count reaches zero.

### Why `std::atomic` for the Reference Count?

Without atomics, two threads simultaneously copying or destroying SharedPtrs to the same object could cause a data race on the counter, leading to double-free or use-after-free.

```
Thread A: ref_count = 2        Thread B: ref_count = 2
Thread A: ref_count-- → 1      Thread B: ref_count-- → 1  (RACE!)
// Both see 1, neither deletes → LEAK
// Or both see 0 → DOUBLE FREE
```

With `std::atomic<size_t>`:
- `fetch_sub` is a single atomic RMW (read-modify-write) operation.
- `memory_order_acq_rel` ensures that all writes to the managed object by thread A are visible to thread B before B potentially deletes it.

### Comparison with Standard Library

| Feature | Our `UniquePtr` | `std::unique_ptr` |
|---------|-----------------|-------------------|
| Custom deleter | No | Yes (template param) |
| Array specialisation | No | Yes (`unique_ptr<T[]>`) |
| `make_unique` | Yes | Yes (C++14) |
| Move semantics | Yes | Yes |

| Feature | Our `SharedPtr` | `std::shared_ptr` |
|---------|-----------------|-------------------|
| Custom deleter | No | Yes (type-erased) |
| `weak_ptr` support | No | Yes |
| `make_shared` optimisation | Separate allocation | Single allocation (control block + object) |
| Atomic ref counting | Yes | Yes |
| Aliasing constructor | No | Yes |

Our implementations are intentionally simplified to focus on the core ownership and lifetime semantics. They demonstrate the fundamental mechanisms that underpin the standard library versions.

---

## Design Decisions

### Thread Pool

1. **`std::bind` in `submit()`**: We bind the callable and arguments into a nullary function so the queue stores a uniform `std::function<void()>`. This is the same approach used by many production thread pools (e.g., folly, Boost.Asio).

2. **`std::shared_ptr<std::packaged_task>`**: A `packaged_task` is move-only, but `std::function` requires copyability. Wrapping in `shared_ptr` makes it copyable. This is a well-known idiom.

3. **Single mutex**: Sufficient for most workloads. For extreme contention, a lock-free queue (e.g., Folly's `MPMCQueue`) would be more appropriate.

### Smart Pointers

1. **Separate control block**: `SharedPtr` allocates the ref count separately from the managed object. `std::make_shared` can combine them into one allocation for better cache locality, but the separate approach is simpler and demonstrates the concept clearly.

2. **`memory_order_acq_rel` on decrement**: This is the minimum ordering needed. `relaxed` would be incorrect because a thread that sees the count drop to zero might not see all prior writes to the managed object. `acq_rel` ensures a happens-before relationship.

3. **`memory_order_relaxed` on increment**: Safe because incrementing the count never leads to deletion; we only need the decrement to be properly ordered.

---

## Build and Test

```bash
# Build all C++ targets
make thread_pool_cpp_demo smart_pointer_demo

# Run C++ tests
make test_cpp

# Individual tests
make test_thread_pool_cpp
make test_smart_pointer
```
