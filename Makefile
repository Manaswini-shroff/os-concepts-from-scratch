CC      = gcc
CFLAGS  = -Wall -Wextra -std=c11
LDFLAGS = -pthread

CXX      = g++
CXXFLAGS = -Wall -Wextra -std=c++17

# ====================================================================
#  Build targets
# ====================================================================

all: thread_pool_demo allocator_demo thread_pool_cpp_demo smart_pointer_demo

thread_pool_demo: src/thread_pool/demo_thread_pool.c src/thread_pool/thread_pool.c src/thread_pool/work_queue.c
	$(CC) $(CFLAGS) $(LDFLAGS) -o $@ $^

allocator_demo: src/memory_allocator/demo_allocator.c src/memory_allocator/allocator.c
	$(CC) $(CFLAGS) -o $@ $^

thread_pool_cpp_demo: src/thread_pool_cpp/demo_thread_pool.cpp src/thread_pool_cpp/thread_pool.cpp
	$(CXX) $(CXXFLAGS) -pthread -o $@ $^

smart_pointer_demo: src/smart_pointer/demo_smart_pointer.cpp
	$(CXX) $(CXXFLAGS) -o $@ $^

# ====================================================================
#  Test targets
# ====================================================================

test: test_c test_cpp test_python

test_c: test_thread_pool test_allocator

test_cpp: test_thread_pool_cpp test_smart_pointer

test_thread_pool: tests/test_thread_pool.c src/thread_pool/thread_pool.c src/thread_pool/work_queue.c
	$(CC) $(CFLAGS) $(LDFLAGS) -o $@ $^
	./$@

test_allocator: tests/test_allocator.c src/memory_allocator/allocator.c
	$(CC) $(CFLAGS) -o $@ $^
	./$@

test_thread_pool_cpp: tests/test_thread_pool_cpp.cpp src/thread_pool_cpp/thread_pool.cpp
	$(CXX) $(CXXFLAGS) -pthread -o $@ $^
	./$@

test_smart_pointer: tests/test_smart_pointer.cpp
	$(CXX) $(CXXFLAGS) -o $@ $^
	./$@

test_python:
	python -m pytest tests/test_scheduler.py tests/test_filesystem.py -v

# ====================================================================
#  Python demos
# ====================================================================

demo_scheduler:
	python -m src.process_scheduler.demo_scheduler

demo_filesystem:
	python -m src.filesystem_simulator.demo_filesystem

# ====================================================================
#  Cleanup
# ====================================================================

clean:
	rm -f thread_pool_demo allocator_demo test_thread_pool test_allocator
	rm -f thread_pool_cpp_demo smart_pointer_demo test_thread_pool_cpp test_smart_pointer
	rm -f *.o *.exe
	find . -type d -name __pycache__ -exec rm -rf {} + 2>/dev/null || true
	find . -type d -name .pytest_cache -exec rm -rf {} + 2>/dev/null || true

.PHONY: all test test_c test_cpp test_python demo_scheduler demo_filesystem clean
