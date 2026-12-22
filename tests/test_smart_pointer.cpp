/*
 * test_smart_pointer.cpp - Unit tests for UniquePtr and SharedPtr.
 *
 * Uses a Tracked class with static construction/destruction counters to
 * verify that every object is properly destroyed (no leaks).
 */

#include <cassert>
#include <iostream>
#include <string>
#include <utility>
#include <vector>

#include "../src/smart_pointer/smart_pointer.hpp"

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
// Tracked: a helper class that counts constructions and destructions.
// ---------------------------------------------------------------------------
class Tracked {
 public:
  static int alive;  // net count: constructions - destructions

  explicit Tracked(int v = 0) : value(v) { ++alive; }
  Tracked(const Tracked& o) : value(o.value) { ++alive; }
  Tracked& operator=(const Tracked&) = default;
  ~Tracked() { --alive; }

  int value;
};
int Tracked::alive = 0;

// ===========================================================================
// UniquePtr Tests
// ===========================================================================

static void test_unique_creation_and_deref() {
  auto p = os_concepts::make_unique<int>(42);
  assert(p);
  assert(*p == 42);
}

static void test_unique_null() {
  os_concepts::UniquePtr<int> p;
  assert(!p);
  assert(p.get() == nullptr);
}

static void test_unique_move() {
  auto a = os_concepts::make_unique<int>(7);
  os_concepts::UniquePtr<int> b = std::move(a);
  assert(!a);
  assert(b);
  assert(*b == 7);
}

static void test_unique_move_assign() {
  auto a = os_concepts::make_unique<int>(1);
  auto b = os_concepts::make_unique<int>(2);
  b = std::move(a);
  assert(!a);
  assert(*b == 1);
}

static void test_unique_release() {
  auto p = os_concepts::make_unique<int>(99);
  int* raw = p.release();
  assert(!p);
  assert(*raw == 99);
  delete raw;
}

static void test_unique_reset() {
  Tracked::alive = 0;
  {
    auto p = os_concepts::make_unique<Tracked>(10);
    assert(Tracked::alive == 1);
    p.reset(new Tracked(20));
    assert(Tracked::alive == 1);  // old one destroyed
    assert(p->value == 20);
    p.reset();
    assert(Tracked::alive == 0);
    assert(!p);
  }
  assert(Tracked::alive == 0);
}

static void test_unique_bool() {
  os_concepts::UniquePtr<int> empty;
  auto full = os_concepts::make_unique<int>(0);
  assert(!empty);
  assert(static_cast<bool>(full));
}

static void test_unique_swap() {
  auto a = os_concepts::make_unique<int>(1);
  auto b = os_concepts::make_unique<int>(2);
  a.swap(b);
  assert(*a == 2);
  assert(*b == 1);
}

static void test_unique_no_leak() {
  Tracked::alive = 0;
  {
    auto p1 = os_concepts::make_unique<Tracked>(1);
    auto p2 = os_concepts::make_unique<Tracked>(2);
    auto p3 = os_concepts::make_unique<Tracked>(3);
    assert(Tracked::alive == 3);
  }
  assert(Tracked::alive == 0);
}

static void test_unique_arrow_operator() {
  auto p = os_concepts::make_unique<std::string>("hello");
  assert(p->size() == 5);
}

// ===========================================================================
// SharedPtr Tests
// ===========================================================================

static void test_shared_creation() {
  auto sp = os_concepts::make_shared<int>(42);
  assert(sp);
  assert(*sp == 42);
  assert(sp.use_count() == 1);
  assert(sp.unique());
}

static void test_shared_null() {
  os_concepts::SharedPtr<int> sp;
  assert(!sp);
  assert(sp.use_count() == 0);
}

static void test_shared_copy_increments_ref() {
  auto sp1 = os_concepts::make_shared<int>(10);
  {
    os_concepts::SharedPtr<int> sp2 = sp1;
    assert(sp1.use_count() == 2);
    assert(sp2.use_count() == 2);
    assert(*sp2 == 10);

    os_concepts::SharedPtr<int> sp3 = sp1;
    assert(sp1.use_count() == 3);
  }
  // sp2, sp3 destroyed
  assert(sp1.use_count() == 1);
}

static void test_shared_copy_assign() {
  auto sp1 = os_concepts::make_shared<int>(1);
  auto sp2 = os_concepts::make_shared<int>(2);

  sp2 = sp1;
  assert(*sp2 == 1);
  assert(sp1.use_count() == 2);
}

static void test_shared_move() {
  auto sp1 = os_concepts::make_shared<int>(42);
  os_concepts::SharedPtr<int> sp2 = std::move(sp1);
  assert(!sp1);
  assert(sp2);
  assert(*sp2 == 42);
  assert(sp2.use_count() == 1);
}

static void test_shared_move_assign() {
  auto sp1 = os_concepts::make_shared<int>(1);
  auto sp2 = os_concepts::make_shared<int>(2);
  sp2 = std::move(sp1);
  assert(!sp1);
  assert(*sp2 == 1);
  assert(sp2.use_count() == 1);
}

static void test_shared_reset() {
  Tracked::alive = 0;
  {
    auto sp = os_concepts::make_shared<Tracked>(10);
    assert(Tracked::alive == 1);
    sp.reset(new Tracked(20));
    assert(Tracked::alive == 1);
    assert(sp->value == 20);
    sp.reset();
    assert(Tracked::alive == 0);
    assert(!sp);
  }
  assert(Tracked::alive == 0);
}

static void test_shared_scope_cleanup() {
  Tracked::alive = 0;
  {
    os_concepts::SharedPtr<Tracked> outer;
    {
      auto inner = os_concepts::make_shared<Tracked>(5);
      outer = inner;
      assert(Tracked::alive == 1);
      assert(inner.use_count() == 2);
    }
    // inner gone, but outer still holds the resource.
    assert(Tracked::alive == 1);
    assert(outer.use_count() == 1);
  }
  // outer gone -> resource destroyed.
  assert(Tracked::alive == 0);
}

static void test_shared_no_leak_many() {
  Tracked::alive = 0;
  {
    std::vector<os_concepts::SharedPtr<Tracked>> ptrs;
    auto base = os_concepts::make_shared<Tracked>(0);
    for (int i = 0; i < 100; ++i) {
      ptrs.push_back(base);
    }
    assert(base.use_count() == 101);
    assert(Tracked::alive == 1);
  }
  assert(Tracked::alive == 0);
}

static void test_shared_swap() {
  auto a = os_concepts::make_shared<int>(1);
  auto b = os_concepts::make_shared<int>(2);
  a.swap(b);
  assert(*a == 2);
  assert(*b == 1);
}

static void test_make_unique_with_args() {
  auto p = os_concepts::make_unique<std::pair<int, std::string>>(42, "hello");
  assert(p->first == 42);
  assert(p->second == "hello");
}

static void test_make_shared_with_args() {
  auto p = os_concepts::make_shared<std::pair<int, std::string>>(7, "world");
  assert(p->first == 7);
  assert(p->second == "world");
  assert(p.use_count() == 1);
}

// ===========================================================================
// main
// ===========================================================================

int main() {
  std::cout << "\n=== Smart Pointer Tests ===\n\n";

  std::cout << "-- UniquePtr --\n";
  RUN_TEST(test_unique_creation_and_deref);
  RUN_TEST(test_unique_null);
  RUN_TEST(test_unique_move);
  RUN_TEST(test_unique_move_assign);
  RUN_TEST(test_unique_release);
  RUN_TEST(test_unique_reset);
  RUN_TEST(test_unique_bool);
  RUN_TEST(test_unique_swap);
  RUN_TEST(test_unique_no_leak);
  RUN_TEST(test_unique_arrow_operator);

  std::cout << "\n-- SharedPtr --\n";
  RUN_TEST(test_shared_creation);
  RUN_TEST(test_shared_null);
  RUN_TEST(test_shared_copy_increments_ref);
  RUN_TEST(test_shared_copy_assign);
  RUN_TEST(test_shared_move);
  RUN_TEST(test_shared_move_assign);
  RUN_TEST(test_shared_reset);
  RUN_TEST(test_shared_scope_cleanup);
  RUN_TEST(test_shared_no_leak_many);
  RUN_TEST(test_shared_swap);

  std::cout << "\n-- Factory helpers --\n";
  RUN_TEST(test_make_unique_with_args);
  RUN_TEST(test_make_shared_with_args);

  std::cout << "\n" << tests_passed << "/" << tests_run << " tests passed.\n";

  if (tests_passed == tests_run) {
    std::cout << "All smart pointer tests PASSED.\n\n";
    return 0;
  } else {
    std::cout << "Some tests FAILED.\n\n";
    return 1;
  }
}
