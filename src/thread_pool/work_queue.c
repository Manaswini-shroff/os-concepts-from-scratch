/*
 * work_queue.c - Linked-list FIFO work queue implementation
 *
 * This is a straightforward singly-linked list queue.  Enqueue appends to
 * the tail; dequeue removes from the head.  Each node is heap-allocated so
 * the queue can grow without a fixed upper bound.
 *
 * Thread-safety note: this module is intentionally NOT thread-safe.  The
 * thread pool wraps every call in a mutex so the condition-variable wait
 * and the dequeue can be performed atomically.
 */

#include <stdlib.h>
#include "work_queue.h"

/* ------------------------------------------------------------------ */
/*  Initialise an empty queue                                          */
/* ------------------------------------------------------------------ */
void work_queue_init(work_queue_t *queue)
{
    if (!queue) return;
    queue->head = NULL;
    queue->tail = NULL;
    queue->size = 0;
}

/* ------------------------------------------------------------------ */
/*  Enqueue: allocate a node, link it at the tail                      */
/* ------------------------------------------------------------------ */
int work_queue_push(work_queue_t *queue, work_func_t func, void *arg)
{
    if (!queue || !func) return -1;

    work_item_t *item = (work_item_t *)malloc(sizeof(work_item_t));
    if (!item) return -1;          /* allocation failure */

    item->func = func;
    item->arg  = arg;
    item->next = NULL;

    if (queue->tail) {
        queue->tail->next = item;  /* append after current tail */
    } else {
        queue->head = item;        /* queue was empty           */
    }
    queue->tail = item;
    queue->size++;
    return 0;
}

/* ------------------------------------------------------------------ */
/*  Dequeue: remove and return the head node (caller frees it)         */
/* ------------------------------------------------------------------ */
work_item_t *work_queue_pop(work_queue_t *queue)
{
    if (!queue || !queue->head) return NULL;

    work_item_t *item = queue->head;
    queue->head = item->next;

    if (!queue->head) {
        queue->tail = NULL;        /* queue is now empty */
    }

    queue->size--;
    item->next = NULL;             /* detach from list   */
    return item;
}

/* ------------------------------------------------------------------ */
/*  Predicate: is the queue empty?                                     */
/* ------------------------------------------------------------------ */
int work_queue_is_empty(work_queue_t *queue)
{
    if (!queue) return 1;
    return (queue->head == NULL) ? 1 : 0;
}

/* ------------------------------------------------------------------ */
/*  Destroy: free every remaining node                                 */
/* ------------------------------------------------------------------ */
void work_queue_destroy(work_queue_t *queue)
{
    if (!queue) return;

    work_item_t *current = queue->head;
    while (current) {
        work_item_t *next = current->next;
        free(current);
        current = next;
    }

    queue->head = NULL;
    queue->tail = NULL;
    queue->size = 0;
}
