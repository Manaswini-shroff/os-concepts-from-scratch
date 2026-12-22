/*
 * smart_pointer.hpp - Custom UniquePtr and SharedPtr implementations.
 *
 * Demonstrates core C++ concepts relevant to systems programming:
 *   - RAII: resources are released automatically when the pointer goes out
 *     of scope, eliminating the class of use-after-free and leak bugs that
 *     plague raw-pointer C code.
 *   - Move semantics: UniquePtr is movable but not copyable, enforcing
 *     exclusive ownership at compile time.
 *   - Atomic reference counting: SharedPtr uses std::atomic<size_t> so that
 *     copies/destructions from different threads are safe without an external
 *     mutex (mirrors the implementation strategy of std::shared_ptr).
 *
 * These are intentionally simplified compared to the standard library
 * versions (no custom deleters, no weak_ptr, no array specialisation) to
 * keep the focus on the ownership and lifetime semantics.
 */

#pragma once

#include <atomic>
#include <cstddef>
#include <functional>
#include <utility>

namespace os_concepts {

// ===========================================================================
// UniquePtr<T> - exclusive ownership, non-copyable, movable
// ===========================================================================

template <typename T>
class UniquePtr {
 public:
  // Construct from a raw pointer (may be nullptr).
  explicit UniquePtr(T* ptr = nullptr) noexcept : ptr_(ptr) {}

  // Destructor deletes the managed object.
  ~UniquePtr() { delete ptr_; }

  // --- Move semantics (transfer ownership) --------------------------------

  UniquePtr(UniquePtr&& other) noexcept : ptr_(other.ptr_) {
    other.ptr_ = nullptr;
  }

  UniquePtr& operator=(UniquePtr&& other) noexcept {
    if (this != &other) {
      delete ptr_;
      ptr_ = other.ptr_;
      other.ptr_ = nullptr;
    }
    return *this;
  }

  // --- Copying is deleted (enforces unique ownership) ---------------------

  UniquePtr(const UniquePtr&) = delete;
  UniquePtr& operator=(const UniquePtr&) = delete;

  // --- Accessors ----------------------------------------------------------

  T& operator*() const { return *ptr_; }
  T* operator->() const { return ptr_; }
  T* get() const noexcept { return ptr_; }

  // Release ownership without deleting; caller takes responsibility.
  T* release() noexcept {
    T* tmp = ptr_;
    ptr_ = nullptr;
    return tmp;
  }

  // Replace managed object; deletes the old one.
  void reset(T* ptr = nullptr) noexcept {
    if (ptr_ != ptr) {
      delete ptr_;
      ptr_ = ptr;
    }
  }

  // Boolean conversion: true if managing a non-null pointer.
  explicit operator bool() const noexcept { return ptr_ != nullptr; }

  void swap(UniquePtr& other) noexcept { std::swap(ptr_, other.ptr_); }

 private:
  T* ptr_;
};

// ===========================================================================
// SharedPtr<T> - reference-counted shared ownership
// ===========================================================================

template <typename T>
class SharedPtr {
 public:
  // Default: empty (null) shared pointer.
  SharedPtr() noexcept : ptr_(nullptr), ref_count_(nullptr) {}

  // Construct from raw pointer; allocates the control block (ref counter).
  explicit SharedPtr(T* ptr) : ptr_(ptr), ref_count_(nullptr) {
    if (ptr_) {
      ref_count_ = new std::atomic<size_t>(1);
    }
  }

  // Destructor decrements and potentially deletes.
  ~SharedPtr() { release(); }

  // --- Copy (shared ownership, increments ref count) ----------------------

  SharedPtr(const SharedPtr& other) noexcept
      : ptr_(other.ptr_), ref_count_(other.ref_count_) {
    if (ref_count_) {
      ref_count_->fetch_add(1, std::memory_order_relaxed);
    }
  }

  SharedPtr& operator=(const SharedPtr& other) noexcept {
    if (this != &other) {
      release();
      ptr_ = other.ptr_;
      ref_count_ = other.ref_count_;
      if (ref_count_) {
        ref_count_->fetch_add(1, std::memory_order_relaxed);
      }
    }
    return *this;
  }

  // --- Move (transfer ownership, no ref-count change) ---------------------

  SharedPtr(SharedPtr&& other) noexcept
      : ptr_(other.ptr_), ref_count_(other.ref_count_) {
    other.ptr_ = nullptr;
    other.ref_count_ = nullptr;
  }

  SharedPtr& operator=(SharedPtr&& other) noexcept {
    if (this != &other) {
      release();
      ptr_ = other.ptr_;
      ref_count_ = other.ref_count_;
      other.ptr_ = nullptr;
      other.ref_count_ = nullptr;
    }
    return *this;
  }

  // --- Accessors ----------------------------------------------------------

  T& operator*() const { return *ptr_; }
  T* operator->() const { return ptr_; }
  T* get() const noexcept { return ptr_; }

  size_t use_count() const noexcept {
    return ref_count_ ? ref_count_->load(std::memory_order_relaxed) : 0;
  }

  bool unique() const noexcept { return use_count() == 1; }

  void reset(T* ptr = nullptr) {
    release();
    ptr_ = ptr;
    if (ptr_) {
      ref_count_ = new std::atomic<size_t>(1);
    } else {
      ref_count_ = nullptr;
    }
  }

  explicit operator bool() const noexcept { return ptr_ != nullptr; }

  void swap(SharedPtr& other) noexcept {
    std::swap(ptr_, other.ptr_);
    std::swap(ref_count_, other.ref_count_);
  }

 private:
  T* ptr_;
  std::atomic<size_t>* ref_count_;

  // Decrement the reference count; delete managed object and control block
  // when the count reaches zero.
  void release() {
    if (ref_count_) {
      // Use acq_rel to ensure all prior writes to the managed object are
      // visible before we potentially delete it.
      if (ref_count_->fetch_sub(1, std::memory_order_acq_rel) == 1) {
        delete ptr_;
        delete ref_count_;
      }
    }
    ptr_ = nullptr;
    ref_count_ = nullptr;
  }
};

// ===========================================================================
// Factory helpers (analogous to std::make_unique / std::make_shared)
// ===========================================================================

template <typename T, typename... Args>
UniquePtr<T> make_unique(Args&&... args) {
  return UniquePtr<T>(new T(std::forward<Args>(args)...));
}

template <typename T, typename... Args>
SharedPtr<T> make_shared(Args&&... args) {
  return SharedPtr<T>(new T(std::forward<Args>(args)...));
}

}  // namespace os_concepts
