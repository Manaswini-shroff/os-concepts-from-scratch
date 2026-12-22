#!/bin/bash
# run_c_tests.sh - Compile and run all C test suites
#
# Usage:
#   chmod +x tests/run_c_tests.sh
#   ./tests/run_c_tests.sh

set -e

echo "============================================"
echo "  Compiling and Running C Tests"
echo "============================================"
echo ""

# Thread pool tests
echo "--- Building test_thread_pool ---"
gcc -Wall -Wextra -std=c11 -pthread -o test_thread_pool \
    tests/test_thread_pool.c \
    src/thread_pool/thread_pool.c \
    src/thread_pool/work_queue.c

echo "--- Running test_thread_pool ---"
./test_thread_pool
echo ""

# Memory allocator tests
echo "--- Building test_allocator ---"
gcc -Wall -Wextra -std=c11 -o test_allocator \
    tests/test_allocator.c \
    src/memory_allocator/allocator.c

echo "--- Running test_allocator ---"
./test_allocator
echo ""

# Cleanup
rm -f test_thread_pool test_allocator

echo "============================================"
echo "  All C tests complete."
echo "============================================"
