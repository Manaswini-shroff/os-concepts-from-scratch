/*
 * demo_smart_pointer.cpp - Demonstrates UniquePtr and SharedPtr.
 *
 * Shows:
 *   1. UniquePtr: creation, move semantics, reset, release.
 *   2. SharedPtr: creation, copying (reference count), scope-based cleanup.
 *   3. make_unique / make_shared helpers.
 *   4. RAII: automatic resource cleanup when scope exits.
 *   5. Comparison with raw pointers.
 */

#include <iostream>
#include <string>
#include <vector>

#include "smart_pointer.hpp"

// ---------------------------------------------------------------------------
// A sample resource that logs construction and destruction so we can observe
// RAII lifetime management in the demo output.
// ---------------------------------------------------------------------------
class Resource {
 public:
  explicit Resource(std::string name) : name_(std::move(name)) {
    std::cout << "  [+] Resource \"" << name_ << "\" constructed.\n";
  }
  ~Resource() {
    std::cout << "  [-] Resource \"" << name_ << "\" destroyed.\n";
  }

  const std::string& name() const { return name_; }
  void greet() const {
    std::cout << "  Resource \"" << name_ << "\" says hello.\n";
  }

 private:
  std::string name_;
};

// ===========================================================================
// Demo sections
// ===========================================================================

static void demo_unique_ptr() {
  std::cout << "=== 1. UniquePtr Demo ===\n\n";

  // --- Basic usage ---
  std::cout << "--- 1a. Creation and dereference ---\n";
  {
    auto ptr = os_concepts::make_unique<Resource>("Alpha");
    ptr->greet();
    std::cout << "  ptr.get() = " << ptr.get() << "\n";
  }
  std::cout << "  (scope exited -- Resource should be destroyed above)\n\n";

  // --- Move semantics ---
  std::cout << "--- 1b. Move semantics ---\n";
  {
    auto a = os_concepts::make_unique<Resource>("Bravo");
    std::cout << "  a owns Bravo: " << (a ? "yes" : "no") << "\n";

    // Transfer ownership from a to b.
    os_concepts::UniquePtr<Resource> b = std::move(a);
    std::cout << "  After move: a owns something? " << (a ? "yes" : "no")
              << "\n";
    std::cout << "  After move: b owns something? " << (b ? "yes" : "no")
              << "\n";
    b->greet();
  }
  std::cout << "  (scope exited)\n\n";

  // --- release and reset ---
  std::cout << "--- 1c. release() and reset() ---\n";
  {
    auto ptr = os_concepts::make_unique<Resource>("Charlie");

    // Release: UniquePtr gives up ownership; caller must delete.
    Resource* raw = ptr.release();
    std::cout << "  After release(), ptr owns something? "
              << (ptr ? "yes" : "no") << "\n";
    raw->greet();
    delete raw;  // We are responsible now.
    std::cout << "  Manually deleted raw pointer.\n";
  }
  std::cout << "\n";

  {
    auto ptr = os_concepts::make_unique<Resource>("Delta");
    std::cout << "  Resetting ptr with a new resource:\n";
    ptr.reset(new Resource("Echo"));
    std::cout << "  ptr now manages \"" << ptr->name() << "\".\n";
  }
  std::cout << "  (scope exited)\n\n";
}

static void demo_shared_ptr() {
  std::cout << "=== 2. SharedPtr Demo ===\n\n";

  // --- Basic usage and reference counting ---
  std::cout << "--- 2a. Creation and copying ---\n";
  {
    auto sp1 = os_concepts::make_shared<Resource>("Foxtrot");
    std::cout << "  use_count after creation: " << sp1.use_count() << "\n";

    {
      os_concepts::SharedPtr<Resource> sp2 = sp1;  // Copy.
      std::cout << "  use_count after copy:     " << sp1.use_count() << "\n";
      sp2->greet();

      os_concepts::SharedPtr<Resource> sp3 = sp1;  // Another copy.
      std::cout << "  use_count with 3 owners:  " << sp1.use_count() << "\n";
    }
    // sp2 and sp3 destroyed; ref count back to 1.
    std::cout << "  use_count after inner scope exits: " << sp1.use_count()
              << "\n";
  }
  std::cout << "  (all owners gone -- Resource destroyed above)\n\n";

  // --- Move ---
  std::cout << "--- 2b. Move semantics ---\n";
  {
    auto sp1 = os_concepts::make_shared<Resource>("Golf");
    std::cout << "  sp1 use_count: " << sp1.use_count() << "\n";

    os_concepts::SharedPtr<Resource> sp2 = std::move(sp1);
    std::cout << "  After move: sp1 valid? " << (sp1 ? "yes" : "no") << "\n";
    std::cout << "  After move: sp2 use_count: " << sp2.use_count() << "\n";
  }
  std::cout << "\n";

  // --- reset ---
  std::cout << "--- 2c. reset() ---\n";
  {
    auto sp = os_concepts::make_shared<Resource>("Hotel");
    std::cout << "  use_count: " << sp.use_count() << "\n";
    std::cout << "  Resetting to new resource:\n";
    sp.reset(new Resource("India"));
    std::cout << "  sp now manages \"" << sp->name() << "\", use_count: "
              << sp.use_count() << "\n";
  }
  std::cout << "  (scope exited)\n\n";
}

static void demo_raii_comparison() {
  std::cout << "=== 3. RAII vs. Raw Pointers ===\n\n";

  std::cout << "--- 3a. Raw pointer (error-prone) ---\n";
  {
    Resource* raw = new Resource("RawPointerResource");
    raw->greet();
    // If an exception were thrown here, the resource would leak.
    delete raw;
    std::cout << "  (must remember to delete manually)\n\n";
  }

  std::cout << "--- 3b. Smart pointer (exception-safe, leak-free) ---\n";
  {
    auto smart = os_concepts::make_unique<Resource>("SmartPointerResource");
    smart->greet();
    // Even if an exception is thrown, the destructor runs and the resource
    // is freed.  No manual delete needed.
  }
  std::cout << "  (automatic cleanup via RAII -- no delete needed)\n\n";
}

// ===========================================================================
// main
// ===========================================================================

int main() {
  std::cout << "=== Custom Smart Pointer Demo ===\n\n";

  demo_unique_ptr();
  demo_shared_ptr();
  demo_raii_comparison();

  std::cout << "All demos completed successfully.\n";
  return 0;
}
