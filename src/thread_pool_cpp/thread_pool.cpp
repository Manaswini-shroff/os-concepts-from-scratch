/*
 * thread_pool.cpp - Non-template method implementations for ThreadPool.
 *
 * See thread_pool.hpp for the full class definition and template methods.
 */

#include "thread_pool.hpp"

#include <cassert>

namespace os_concepts {

// ---------------------------------------------------------------------------
// Construction / Destruction
// ---------------------------------------------------------------------------

ThreadPool::ThreadPool(size_t num_threads) {
  // Ensure at least one worker thread.
  if (num_threads == 0) {
    num_threads = 1;
  }

  workers_.reserve(num_threads);
  for (size_t i = 0; i < num_threads; ++i) {
    workers_.emplace_back(&ThreadPool::worker_loop, this);
  }
}

ThreadPool::~ThreadPool() { shutdown(); }

// ---------------------------------------------------------------------------
// Worker loop
// ---------------------------------------------------------------------------
// Each worker:
//   1. Acquires the mutex.
//   2. Waits on work_cv_ until there is a task or shutdown is requested.
//   3. If shutdown and queue empty, exits.
//   4. Pops a task, increments active_count_, releases the mutex.
//   5. Executes the task (outside the critical section).
//   6. Decrements active_count_; if everything is done, notifies done_cv_.

void ThreadPool::worker_loop() {
  for (;;) {
    std::function<void()> task;

    {
      std::unique_lock<std::mutex> lock(mutex_);

      // Block until there is work or the pool is shutting down.
      work_cv_.wait(lock, [this] {
        return shutdown_ || !tasks_.empty();
      });

      // Exit if shut down and no pending work.
      if (shutdown_ && tasks_.empty()) {
        return;
      }

      // Dequeue the next task.
      task = std::move(tasks_.front());
      tasks_.pop();
      ++active_count_;
    }

    // Execute outside the critical section so other workers are not blocked.
    task();

    {
      std::unique_lock<std::mutex> lock(mutex_);
      --active_count_;
      if (active_count_ == 0 && tasks_.empty()) {
        done_cv_.notify_all();
      }
    }
  }
}

// ---------------------------------------------------------------------------
// wait_all
// ---------------------------------------------------------------------------

void ThreadPool::wait_all() {
  std::unique_lock<std::mutex> lock(mutex_);
  done_cv_.wait(lock, [this] {
    return tasks_.empty() && active_count_ == 0;
  });
}

// ---------------------------------------------------------------------------
// shutdown
// ---------------------------------------------------------------------------

void ThreadPool::shutdown() {
  {
    std::unique_lock<std::mutex> lock(mutex_);
    if (shutdown_) {
      return;  // Already shut down; avoid double-join.
    }
    shutdown_ = true;
  }

  // Wake every worker so they can observe the shutdown flag.
  work_cv_.notify_all();

  // Join every worker thread.
  for (auto& worker : workers_) {
    if (worker.joinable()) {
      worker.join();
    }
  }
}

// ---------------------------------------------------------------------------
// Statistics
// ---------------------------------------------------------------------------

size_t ThreadPool::pending_tasks() const {
  std::unique_lock<std::mutex> lock(mutex_);
  return tasks_.size();
}

size_t ThreadPool::active_tasks() const {
  std::unique_lock<std::mutex> lock(mutex_);
  return active_count_;
}

size_t ThreadPool::thread_count() const noexcept { return workers_.size(); }

}  // namespace os_concepts
