CC      = gcc
CFLAGS  = -Wall -Wextra -std=c11
LDFLAGS = -pthread

# ====================================================================
#  Build targets
# ====================================================================

all: thread_pool_demo allocator_demo

thread_pool_demo: src/thread_pool/demo_thread_pool.c src/thread_pool/thread_pool.c src/thread_pool/work_queue.c
	$(CC) $(CFLAGS) $(LDFLAGS) -o $@ $^

allocator_demo: src/memory_allocator/demo_allocator.c src/memory_allocator/allocator.c
	$(CC) $(CFLAGS) -o $@ $^

# ====================================================================
#  Test targets
# ====================================================================

test: test_c test_python

test_c: test_thread_pool test_allocator

test_thread_pool: tests/test_thread_pool.c src/thread_pool/thread_pool.c src/thread_pool/work_queue.c
	$(CC) $(CFLAGS) $(LDFLAGS) -o $@ $^
	./$@

test_allocator: tests/test_allocator.c src/memory_allocator/allocator.c
	$(CC) $(CFLAGS) -o $@ $^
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
	rm -f *.o *.exe
	find . -type d -name __pycache__ -exec rm -rf {} + 2>/dev/null || true
	find . -type d -name .pytest_cache -exec rm -rf {} + 2>/dev/null || true

.PHONY: all test test_c test_python demo_scheduler demo_filesystem clean
