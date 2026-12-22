"""Classic Producer-Consumer synchronization pattern.

Demonstrates bounded-buffer concurrency using threading primitives:
semaphores, mutexes, and condition variables.

Key concepts illustrated:
    * **Bounded buffer** — a fixed-size shared resource protected by
      counting semaphores so producers block when the buffer is full
      and consumers block when it is empty.
    * **Mutual exclusion** — a ``threading.Lock`` guards the buffer
      itself so that only one thread modifies it at a time.
    * **Poison pill** — a sentinel value used to signal consumers to
      shut down gracefully.
    * **Performance metrics** — throughput and average wait times are
      tracked to quantify concurrency behaviour.
"""

from __future__ import annotations

import logging
import random
import threading
import time
from collections import deque
from dataclasses import dataclass, field
from typing import Any, Deque, Dict, List, Optional

logger = logging.getLogger(__name__)

# Sentinel value used to signal consumers to terminate.
_POISON_PILL = object()


# ====================================================================
#  BoundedBuffer
# ====================================================================

class BoundedBuffer:
    """Thread-safe bounded buffer backed by counting semaphores.

    Uses two semaphores — ``empty`` (initially *capacity*) and ``full``
    (initially 0) — plus a mutex lock to coordinate access.

    Args:
        capacity: Maximum number of items the buffer can hold.
    """

    def __init__(self, capacity: int = 10) -> None:
        if capacity <= 0:
            raise ValueError("Buffer capacity must be positive")
        self._capacity = capacity
        self._buffer: Deque[Any] = deque()
        self._mutex = threading.Lock()
        self._empty = threading.Semaphore(capacity)  # slots available for producers
        self._full = threading.Semaphore(0)           # items available for consumers

    @property
    def capacity(self) -> int:
        return self._capacity

    def size(self) -> int:
        """Return the current number of items in the buffer."""
        with self._mutex:
            return len(self._buffer)

    def put(self, item: Any, timeout: Optional[float] = None) -> bool:
        """Add an item to the buffer (blocks if full).

        Args:
            item: The item to place in the buffer.
            timeout: Maximum seconds to wait for a free slot.
                ``None`` means wait indefinitely.

        Returns:
            ``True`` if the item was added, ``False`` on timeout.
        """
        acquired = self._empty.acquire(timeout=timeout)
        if not acquired:
            return False
        with self._mutex:
            self._buffer.append(item)
        self._full.release()
        return True

    def get(self, timeout: Optional[float] = None) -> Any:
        """Remove and return an item from the buffer (blocks if empty).

        Args:
            timeout: Maximum seconds to wait for an item.
                ``None`` means wait indefinitely.

        Returns:
            The oldest item in the buffer, or ``None`` on timeout.
        """
        acquired = self._full.acquire(timeout=timeout)
        if not acquired:
            return None
        with self._mutex:
            item = self._buffer.popleft()
        self._empty.release()
        return item


# ====================================================================
#  Producer
# ====================================================================

class Producer(threading.Thread):
    """Produces items and places them into a :class:`BoundedBuffer`.

    Each item is a small dictionary with a sequence number, the
    producer's name, and a creation timestamp.

    Args:
        buffer: The shared bounded buffer.
        num_items: Total items this producer will create (``-1`` for
            infinite until ``stop()`` is called).
        produce_interval: Seconds to sleep between producing items.
        name: Thread / producer name.
    """

    def __init__(
        self,
        buffer: BoundedBuffer,
        num_items: int = 20,
        produce_interval: float = 0.05,
        name: str = "Producer-1",
    ) -> None:
        super().__init__(name=name, daemon=True)
        self._buffer = buffer
        self._num_items = num_items
        self._produce_interval = produce_interval
        self._produced_count = 0
        self._stop_event = threading.Event()
        self._total_wait_time = 0.0

    @property
    def produced_count(self) -> int:
        return self._produced_count

    @property
    def total_wait_time(self) -> float:
        return self._total_wait_time

    def stop(self) -> None:
        """Signal the producer to stop after the current item."""
        self._stop_event.set()

    def run(self) -> None:
        """Producer main loop."""
        seq = 0
        while not self._stop_event.is_set():
            if self._num_items >= 0 and seq >= self._num_items:
                break

            item = {
                "seq": seq,
                "producer": self.name,
                "created_at": time.monotonic(),
            }

            start = time.monotonic()
            success = self._buffer.put(item, timeout=1.0)
            wait = time.monotonic() - start
            self._total_wait_time += wait

            if success:
                self._produced_count += 1
                seq += 1
                logger.debug(
                    "%s produced item #%d (wait=%.4fs)", self.name, seq, wait
                )

            if self._produce_interval > 0:
                time.sleep(self._produce_interval)

        logger.info(
            "%s finished: produced %d items", self.name, self._produced_count
        )


# ====================================================================
#  Consumer
# ====================================================================

class Consumer(threading.Thread):
    """Consumes items from a :class:`BoundedBuffer`.

    Processes each item (simulated by a brief sleep) and tracks
    processing statistics.

    Args:
        buffer: The shared bounded buffer.
        process_interval: Simulated per-item processing time in seconds.
        name: Thread / consumer name.
    """

    def __init__(
        self,
        buffer: BoundedBuffer,
        process_interval: float = 0.03,
        name: str = "Consumer-1",
    ) -> None:
        super().__init__(name=name, daemon=True)
        self._buffer = buffer
        self._process_interval = process_interval
        self._consumed_count = 0
        self._stop_event = threading.Event()
        self._total_wait_time = 0.0
        self._total_latency = 0.0  # creation-to-consumption latency

    @property
    def consumed_count(self) -> int:
        return self._consumed_count

    @property
    def total_wait_time(self) -> float:
        return self._total_wait_time

    @property
    def total_latency(self) -> float:
        return self._total_latency

    def stop(self) -> None:
        """Signal the consumer to stop."""
        self._stop_event.set()

    def run(self) -> None:
        """Consumer main loop — exits on poison pill or stop signal."""
        while not self._stop_event.is_set():
            start = time.monotonic()
            item = self._buffer.get(timeout=0.5)
            wait = time.monotonic() - start
            self._total_wait_time += wait

            if item is None:
                continue  # Timeout — check stop flag and retry

            if item is _POISON_PILL:
                logger.info("%s received poison pill, shutting down.", self.name)
                break

            created_at = item.get("created_at", start)
            self._total_latency += time.monotonic() - created_at
            self._consumed_count += 1

            logger.debug(
                "%s consumed item #%d from %s (wait=%.4fs)",
                self.name,
                item.get("seq", "?"),
                item.get("producer", "?"),
                wait,
            )

            # Simulate processing
            if self._process_interval > 0:
                time.sleep(self._process_interval)

        logger.info(
            "%s finished: consumed %d items", self.name, self._consumed_count
        )


# ====================================================================
#  Simulation orchestrator
# ====================================================================

@dataclass
class SimulationMetrics:
    """Performance metrics collected from a simulation run.

    Attributes:
        total_produced: Total items produced across all producers.
        total_consumed: Total items consumed across all consumers.
        elapsed_seconds: Wall-clock time for the simulation.
        throughput_items_per_sec: Items consumed per second.
        avg_producer_wait: Average time a producer waited to put().
        avg_consumer_wait: Average time a consumer waited to get().
        avg_item_latency: Average creation-to-consumption latency.
        per_producer: Per-producer item counts.
        per_consumer: Per-consumer item counts.
    """

    total_produced: int = 0
    total_consumed: int = 0
    elapsed_seconds: float = 0.0
    throughput_items_per_sec: float = 0.0
    avg_producer_wait: float = 0.0
    avg_consumer_wait: float = 0.0
    avg_item_latency: float = 0.0
    per_producer: Dict[str, int] = field(default_factory=dict)
    per_consumer: Dict[str, int] = field(default_factory=dict)


class ProducerConsumerSimulation:
    """Orchestrates multiple producers and consumers with metrics.

    Args:
        buffer_capacity: Size of the shared bounded buffer.
        num_producers: Number of producer threads.
        num_consumers: Number of consumer threads.
        items_per_producer: Items each producer creates.
        produce_interval: Seconds between produce operations.
        consume_interval: Seconds for simulated processing per item.
    """

    def __init__(
        self,
        buffer_capacity: int = 10,
        num_producers: int = 2,
        num_consumers: int = 2,
        items_per_producer: int = 20,
        produce_interval: float = 0.01,
        consume_interval: float = 0.005,
    ) -> None:
        self._buffer = BoundedBuffer(buffer_capacity)
        self._items_per_producer = items_per_producer
        self._produce_interval = produce_interval
        self._consume_interval = consume_interval

        self._producers: List[Producer] = [
            Producer(
                buffer=self._buffer,
                num_items=items_per_producer,
                produce_interval=produce_interval,
                name=f"Producer-{i + 1}",
            )
            for i in range(num_producers)
        ]
        self._consumers: List[Consumer] = [
            Consumer(
                buffer=self._buffer,
                process_interval=consume_interval,
                name=f"Consumer-{i + 1}",
            )
            for i in range(num_consumers)
        ]

    @property
    def buffer(self) -> BoundedBuffer:
        return self._buffer

    @property
    def producers(self) -> List[Producer]:
        return list(self._producers)

    @property
    def consumers(self) -> List[Consumer]:
        return list(self._consumers)

    def run(self, timeout: float = 30.0) -> SimulationMetrics:
        """Run the simulation and collect metrics.

        Producers run until their item quota is met, then poison pills
        are sent to signal consumers to shut down.

        Args:
            timeout: Maximum wall-clock seconds for the simulation.

        Returns:
            :class:`SimulationMetrics` summarising the run.
        """
        start_time = time.monotonic()

        # Start all threads
        for c in self._consumers:
            c.start()
        for p in self._producers:
            p.start()

        # Wait for producers to finish
        for p in self._producers:
            remaining = max(0, timeout - (time.monotonic() - start_time))
            p.join(timeout=remaining)

        # Send poison pills (one per consumer)
        for _ in self._consumers:
            self._buffer.put(_POISON_PILL, timeout=5.0)

        # Wait for consumers to finish
        for c in self._consumers:
            remaining = max(0, timeout - (time.monotonic() - start_time))
            c.join(timeout=remaining)

        elapsed = time.monotonic() - start_time

        return self._collect_metrics(elapsed)

    def _collect_metrics(self, elapsed: float) -> SimulationMetrics:
        """Aggregate per-thread statistics into a SimulationMetrics."""
        total_produced = sum(p.produced_count for p in self._producers)
        total_consumed = sum(c.consumed_count for c in self._consumers)

        prod_waits = [p.total_wait_time for p in self._producers if p.produced_count > 0]
        cons_waits = [c.total_wait_time for c in self._consumers if c.consumed_count > 0]
        cons_latencies = [c.total_latency for c in self._consumers if c.consumed_count > 0]

        avg_p_wait = (
            sum(w / p.produced_count for w, p in zip(prod_waits, self._producers) if p.produced_count > 0)
            / len(prod_waits)
            if prod_waits else 0.0
        )
        avg_c_wait = (
            sum(w / c.consumed_count for w, c in zip(cons_waits, self._consumers) if c.consumed_count > 0)
            / len(cons_waits)
            if cons_waits else 0.0
        )
        avg_latency = (
            sum(l / c.consumed_count for l, c in zip(cons_latencies, self._consumers) if c.consumed_count > 0)
            / len(cons_latencies)
            if cons_latencies else 0.0
        )

        return SimulationMetrics(
            total_produced=total_produced,
            total_consumed=total_consumed,
            elapsed_seconds=round(elapsed, 4),
            throughput_items_per_sec=round(total_consumed / elapsed, 2) if elapsed > 0 else 0,
            avg_producer_wait=round(avg_p_wait, 6),
            avg_consumer_wait=round(avg_c_wait, 6),
            avg_item_latency=round(avg_latency, 6),
            per_producer={p.name: p.produced_count for p in self._producers},
            per_consumer={c.name: c.consumed_count for c in self._consumers},
        )
