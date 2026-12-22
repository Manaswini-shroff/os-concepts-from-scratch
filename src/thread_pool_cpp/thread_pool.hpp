/*
 * thread_pool.hpp - Modern C++17 Thread Pool
 *
 * A thread pool that uses std::thread, std::mutex, std::condition_variable,
 * and std::future to provide a type-safe, RAII-managed work submission system.
 *
 * Key C++ concepts demonstrated:
 *   - RAII: pool lifetime tied to object scope (destructor joins all threads)
 *   - Move semantics: tasks are moved into the queue, not copied
 *   - std::future / std::packaged_task: type-safe result retrieval
 *   - Variadic templates: submit() accepts any callable with any arguments
 *   - std::invoke_result_t: compile-time return type deduction
 *
 * Comparison with the C implementation (src/thread_pool/thread_pool.c):
 *   - C version uses void* for task arguments and void return; callers must
 *     cast and manage result memory manually.
 *   - C++ version returns std::future<R>, propagating both results and
 *     exceptions through a type-safe channel.
 *   - C version requires explicit thread_pool_destroy(); C++ destructor
 *     handles cleanup automatically.
 */

#pragma once

#include <atomic>
#include <condition_variable>
#include <cstddef>
#include <functional>
#include <future>
#include <memory>
#include <mutex>
#include <queue>
#include <stdexcept>
#include <thread>
#include <type_traits>
#include <vector>

namespace os_concepts {

class ThreadPool {
 public:
  // Create a pool with the given number of worker threads.
  // Defaults to the hardware concurrency reported by the OS.
  explicit ThreadPool(size_t num_threads = std::thread::hardware_concurrency());

  // Destructor performs graceful shutdown: finishes pending work, then joins.
  ~ThreadPool();

  // Non-copyable, non-movable (threads hold a pointer to *this).
  ThreadPool(const ThreadPool&) = delete;
  ThreadPool& operator=(const ThreadPool&) = delete;
  ThreadPool(ThreadPool&&) = delete;
  ThreadPool& operator=(ThreadPool&&) = delete;

  // Submit a callable and its arguments; returns a future for the result.
  // Throws std::runtime_error if the pool has been shut down.
  template <typename F, typename... Args>
  auto submit(F&& f, Args&&... args)
      -> std::future<std::invoke_result_t<F, Args...>>;

  // Block until every submitted task has completed.
  void wait_all();

  // Query pool statistics (all thread-safe).
  size_t pending_tasks() const;
  size_t active_tasks() const;
  size_t thread_count() const noexcept;

  // Initiate graceful shutdown.  Waits for in-flight tasks to finish,
  // then joins all worker threads.  Called automatically by the destructor.
  void shutdown();

 private:
  void worker_loop();

  std::vector<std::thread> workers_;
  std::queue<std::function<void()>> tasks_;

  mutable std::mutex mutex_;
  std::condition_variable work_cv_;
  std::condition_variable done_cv_;

  size_t active_count_ = 0;
  bool shutdown_ = false;
};

// ---------------------------------------------------------------------------
// Template implementation (must reside in the header)
// ---------------------------------------------------------------------------

template <typename F, typename... Args>
auto ThreadPool::submit(F&& f, Args&&... args)
    -> std::future<std::invoke_result_t<F, Args...>> {
  using return_type = std::invoke_result_t<F, Args...>;

  // Wrap the callable + args into a packaged_task so we can get a future.
  auto task = std::make_shared<std::packaged_task<return_type()>>(
      std::bind(std::forward<F>(f), std::forward<Args>(args)...));

  std::future<return_type> result = task->get_future();

  {
    std::unique_lock<std::mutex> lock(mutex_);
    if (shutdown_) {
      throw std::runtime_error("Cannot submit to a shut-down thread pool");
    }
    tasks_.emplace([task]() { (*task)(); });
  }

  work_cv_.notify_one();
  return result;
}

}  // namespace os_concepts
