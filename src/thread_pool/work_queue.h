/*
 * work_queue.h - Lock-Free Work Queue API
 *
 * A simple singly-linked FIFO queue for work items.  The queue itself is NOT
 * thread-safe; synchronisation is handled at the thread_pool level with a
 * mutex + condition variable.  Keeping the queue unsynchronised makes it
 * composable: the pool wraps lock acquisition around queue operations so that
 * the condition-variable wait and the dequeue happen atomically inside the
 * same critical section.
 *
 * OS concepts: linked-list data structures for kernel queues, separation of
 * synchronisation concerns from data-structure logic.
 */

#ifndef WORK_QUEUE_H
#define WORK_QUEUE_H

#include "thread_pool.h"

/* A single node in the work queue linked list */
typedef struct work_item {
    work_func_t      func;   /* Function to execute              */
    void            *arg;    /* Argument for the function         */
    struct work_item *next;  /* Pointer to next item in the queue */
} work_item_t;

/* The queue itself: head/tail pointers + size counter */
typedef struct work_queue {
    work_item_t *head;  /* Dequeue from head (FIFO) */
    work_item_t *tail;  /* Enqueue at tail          */
    size_t       size;  /* Number of items          */
} work_queue_t;

/* Initialise an empty queue */
void work_queue_init(work_queue_t *queue);

/* Enqueue a new work item (allocates a node).  Returns 0 on success, -1 on failure. */
int work_queue_push(work_queue_t *queue, work_func_t func, void *arg);

/* Dequeue the front item.  Returns the item (caller must free) or NULL if empty. */
work_item_t *work_queue_pop(work_queue_t *queue);

/* Returns 1 if the queue is empty, 0 otherwise */
int work_queue_is_empty(work_queue_t *queue);

/* Free every remaining item in the queue */
void work_queue_destroy(work_queue_t *queue);

#endif /* WORK_QUEUE_H */
