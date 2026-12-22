/*
 * demo_thread_pool.cpp - Demonstrates the C++17 ThreadPool.
 *
 * Shows:
 *   1. Submitting tasks that return int values via std::future.
 *   2. Submitting tasks with different return types (int, string, void).
 *   3. Timing the total execution.
 *   4. Exception propagation through futures.
 */

#include <chrono>
#include <cstdio>
#include <iostream>
#include <string>
#include <thread>
#include <vector>

#include "thread_pool.hpp"

// ---------------------------------------------------------------------------
// Helper: compute the square of n with a small simulated delay.
// ---------------------------------------------------------------------------
static int compute_square(int n) {
  std::this_thread::sleep_for(std::chrono::milliseconds(50));
  return n * n;
}

// ---------------------------------------------------------------------------
// Helper: return a formatted greeting string.
// ---------------------------------------------------------------------------
static std::string greet(const std::string& name) {
  std::this_thread::sleep_for(std::chrono::milliseconds(30));
  return "Hello, " + name + "!";
}

// ---------------------------------------------------------------------------
// Helper: a void task that just prints from the worker thread.
// ---------------------------------------------------------------------------
static void log_message(int id) {
  std::printf("  [Worker TID %u] Processing task %d\n",
              static_cast<unsigned>(
                  std::hash<std::thread::id>{}(std::this_thread::get_id()) %
                  10000),
              id);
}

// ---------------------------------------------------------------------------
// Helper: a task that deliberately throws.
// ---------------------------------------------------------------------------
static int throwing_task() {
  throw std::runtime_error("Intentional error from task");
  return 0;  // unreachable
}

// ---------------------------------------------------------------------------
// main
// ---------------------------------------------------------------------------
int main() {
  using Clock = std::chrono::steady_clock;

  constexpr size_t kNumThreads = 4;
  constexpr int kNumSquareTasks = 20;

  std::cout << "=== C++17 Thread Pool Demo ===\n\n";

  os_concepts::ThreadPool pool(kNumThreads);
  std::cout << "Pool created with " << pool.thread_count() << " threads.\n\n";

  // ---- 1. Submit 20 square-computation tasks ----
  std::cout << "--- 1. Integer results (squares) ---\n";
  auto t0 = Clock::now();

  std::vector<std::future<int>> square_futures;
  square_futures.reserve(kNumSquareTasks);
  for (int i = 1; i <= kNumSquareTasks; ++i) {
    square_futures.push_back(pool.submit(compute_square, i));
  }

  // Collect results as they complete.
  for (int i = 0; i < kNumSquareTasks; ++i) {
    int result = square_futures[i].get();
    std::printf("  square(%2d) = %4d\n", i + 1, result);
  }

  auto t1 = Clock::now();
  auto ms =
      std::chrono::duration_cast<std::chrono::milliseconds>(t1 - t0).count();
  std::cout << "  Completed " << kNumSquareTasks << " tasks in " << ms
            << " ms (with " << kNumThreads << " threads).\n";
  std::cout << "  Sequential would take ~" << kNumSquareTasks * 50
            << " ms.\n\n";

  // ---- 2. String return type ----
  std::cout << "--- 2. String results ---\n";
  std::vector<std::string> names = {"Alice", "Bob", "Charlie", "Diana"};
  std::vector<std::future<std::string>> greet_futures;
  for (const auto& name : names) {
    greet_futures.push_back(pool.submit(greet, name));
  }
  for (auto& fut : greet_futures) {
    std::cout << "  " << fut.get() << "\n";
  }
  std::cout << "\n";

  // ---- 3. Void tasks ----
  std::cout << "--- 3. Void tasks (fire-and-forget with wait) ---\n";
  for (int i = 0; i < 8; ++i) {
    pool.submit(log_message, i);
  }
  pool.wait_all();
  std::cout << "  All void tasks completed.\n\n";

  // ---- 4. Exception propagation ----
  std::cout << "--- 4. Exception propagation ---\n";
  auto bad_future = pool.submit(throwing_task);
  try {
    bad_future.get();
    std::cout << "  ERROR: expected exception was not thrown!\n";
  } catch (const std::runtime_error& e) {
    std::cout << "  Caught expected exception: \"" << e.what() << "\"\n";
  }
  std::cout << "\n";

  // ---- 5. Pool stats ----
  std::cout << "--- 5. Pool stats ---\n";
  pool.wait_all();
  std::cout << "  Thread count : " << pool.thread_count() << "\n";
  std::cout << "  Pending tasks: " << pool.pending_tasks() << "\n";
  std::cout << "  Active tasks : " << pool.active_tasks() << "\n\n";

  // Pool is destroyed automatically when it goes out of scope (RAII).
  std::cout << "Pool going out of scope -- destructor will join threads.\n";
  return 0;
}
