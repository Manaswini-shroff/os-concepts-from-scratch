/*
 * test_thread_pool_cpp.cpp - Unit tests for the C++17 ThreadPool.
 *
 * Uses a simple assert-based framework (no external dependencies).
 * Each test function is self-contained and prints PASS/FAIL.
 */

#include <atomic>
#include <cassert>
#include <chrono>
#include <cstdio>
#include <iostream>
#include <numeric>
#include <stdexcept>
#include <string>
#include <thread>
#include <vector>

#include "../src/thread_pool_cpp/thread_pool.hpp"

static int tests_run = 0;
static int tests_passed = 0;

#define RUN_TEST(fn)                                 \
  do {                                               \
    ++tests_run;                                     \
    std::cout << "  " << #fn << "... ";              \
    try {                                            \
      fn();                                          \
      ++tests_passed;                                \
      std::cout << "PASS\n";                         \
    } catch (const std::exception& e) {              \
      std::cout << "FAIL (" << e.what() << ")\n";   \
    } catch (...) {                                  \
      std::cout << "FAIL (unknown exception)\n";     \
    }                                                \
  } while (0)

// ---------------------------------------------------------------------------
// Tests
// ---------------------------------------------------------------------------

// Submit work and verify correct results via futures.
static void test_basic_submit_and_result() {
  os_concepts::ThreadPool pool(4);
  auto fut = pool.submit([](int a, int b) { return a + b; }, 3, 7);
  assert(fut.get() == 10);
}

// Submit more tasks than threads; all must complete with correct results.
static void test_more_tasks_than_threads() {
  constexpr int kTasks = 100;
  os_concepts::ThreadPool pool(4);
  std::vector<std::future<int>> futures;
  futures.reserve(kTasks);

  for (int i = 0; i < kTasks; ++i) {
    futures.push_back(pool.submit([](int n) { return n * n; }, i));
  }

  for (int i = 0; i < kTasks; ++i) {
    assert(futures[i].get() == i * i);
  }
}

// wait_all blocks until every submitted task has finished.
static void test_wait_all() {
  std::atomic<int> counter{0};
  constexpr int kTasks = 50;

  {
    os_concepts::ThreadPool pool(4);
    for (int i = 0; i < kTasks; ++i) {
      pool.submit([&counter]() {
        std::this_thread::sleep_for(std::chrono::milliseconds(5));
        counter.fetch_add(1, std::memory_order_relaxed);
      });
    }
    pool.wait_all();
    assert(counter.load() == kTasks);
  }
}

// An exception thrown inside a task is captured and rethrown via future::get().
static void test_exception_propagation() {
  os_concepts::ThreadPool pool(2);
  auto fut = pool.submit([]() -> int {
    throw std::runtime_error("test error");
    return 0;
  });

  bool caught = false;
  try {
    fut.get();
  } catch (const std::runtime_error& e) {
    caught = true;
    assert(std::string(e.what()) == "test error");
  }
  assert(caught);
}

// After shutdown(), submit() must throw.
static void test_shutdown_rejects_work() {
  os_concepts::ThreadPool pool(2);
  pool.shutdown();

  bool threw = false;
  try {
    pool.submit([]() {});
  } catch (const std::runtime_error&) {
    threw = true;
  }
  assert(threw);
}

// Verify thread_count(), pending_tasks(), and active_tasks() return sane values.
static void test_pool_stats() {
  constexpr size_t kThreads = 4;
  os_concepts::ThreadPool pool(kThreads);

  assert(pool.thread_count() == kThreads);

  pool.wait_all();
  assert(pool.pending_tasks() == 0);
  assert(pool.active_tasks() == 0);
}

// Different return types (int, string, double) all work.
static void test_multiple_return_types() {
  os_concepts::ThreadPool pool(2);

  auto f_int = pool.submit([]() { return 42; });
  auto f_str = pool.submit([]() { return std::string("hello"); });
  auto f_dbl = pool.submit([]() { return 3.14; });

  assert(f_int.get() == 42);
  assert(f_str.get() == "hello");
  assert(std::abs(f_dbl.get() - 3.14) < 1e-9);
}

// Pool with a single thread still works.
static void test_single_thread_pool() {
  os_concepts::ThreadPool pool(1);
  std::vector<std::future<int>> futures;
  for (int i = 0; i < 10; ++i) {
    futures.push_back(pool.submit([](int n) { return n + 1; }, i));
  }
  for (int i = 0; i < 10; ++i) {
    assert(futures[i].get() == i + 1);
  }
}

// Stress test: many short tasks.
static void test_stress() {
  constexpr int kTasks = 1000;
  os_concepts::ThreadPool pool(8);

  std::atomic<int> sum{0};
  for (int i = 0; i < kTasks; ++i) {
    pool.submit([&sum, i]() {
      sum.fetch_add(i, std::memory_order_relaxed);
    });
  }
  pool.wait_all();

  int expected = kTasks * (kTasks - 1) / 2;
  assert(sum.load() == expected);
}

// ===========================================================================
// main
// ===========================================================================

int main() {
  std::cout << "\n=== C++ ThreadPool Tests ===\n\n";

  RUN_TEST(test_basic_submit_and_result);
  RUN_TEST(test_more_tasks_than_threads);
  RUN_TEST(test_wait_all);
  RUN_TEST(test_exception_propagation);
  RUN_TEST(test_shutdown_rejects_work);
  RUN_TEST(test_pool_stats);
  RUN_TEST(test_multiple_return_types);
  RUN_TEST(test_single_thread_pool);
  RUN_TEST(test_stress);

  std::cout << "\n" << tests_passed << "/" << tests_run << " tests passed.\n";

  if (tests_passed == tests_run) {
    std::cout << "All thread pool tests PASSED.\n\n";
    return 0;
  } else {
    std::cout << "Some tests FAILED.\n\n";
    return 1;
  }
}
