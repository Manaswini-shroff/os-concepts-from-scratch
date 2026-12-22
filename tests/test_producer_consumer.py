"""Tests for the Producer-Consumer pattern implementation."""

import threading
import time
import unittest

from src.producer_consumer.producer_consumer import (
    BoundedBuffer,
    Consumer,
    Producer,
    ProducerConsumerSimulation,
    _POISON_PILL,
)


class TestBoundedBufferInit(unittest.TestCase):
    """Buffer creation and capacity."""

    def test_capacity(self):
        buf = BoundedBuffer(capacity=5)
        self.assertEqual(buf.capacity, 5)

    def test_initially_empty(self):
        buf = BoundedBuffer(capacity=5)
        self.assertEqual(buf.size(), 0)

    def test_zero_capacity_raises(self):
        with self.assertRaises(ValueError):
            BoundedBuffer(capacity=0)

    def test_negative_capacity_raises(self):
        with self.assertRaises(ValueError):
            BoundedBuffer(capacity=-1)


class TestBoundedBufferPutGet(unittest.TestCase):
    """Put and get operations."""

    def test_put_and_get(self):
        buf = BoundedBuffer(capacity=3)
        buf.put("A")
        buf.put("B")
        self.assertEqual(buf.size(), 2)
        self.assertEqual(buf.get(), "A")
        self.assertEqual(buf.get(), "B")
        self.assertEqual(buf.size(), 0)

    def test_fifo_order(self):
        buf = BoundedBuffer(capacity=5)
        for i in range(5):
            buf.put(i)
        for i in range(5):
            self.assertEqual(buf.get(), i)

    def test_put_blocks_when_full(self):
        buf = BoundedBuffer(capacity=1)
        buf.put("first")
        # Should timeout because buffer is full
        result = buf.put("second", timeout=0.1)
        self.assertFalse(result)

    def test_get_returns_none_on_timeout(self):
        buf = BoundedBuffer(capacity=3)
        result = buf.get(timeout=0.1)
        self.assertIsNone(result)

    def test_concurrent_put_get(self):
        """Multiple threads put and get without deadlock or data loss."""
        buf = BoundedBuffer(capacity=5)
        num_items = 100
        produced = []
        consumed = []

        def producer():
            for i in range(num_items):
                buf.put(i)
                produced.append(i)

        def consumer():
            for _ in range(num_items):
                item = buf.get(timeout=5.0)
                if item is not None:
                    consumed.append(item)

        t1 = threading.Thread(target=producer)
        t2 = threading.Thread(target=consumer)
        t1.start()
        t2.start()
        t1.join(timeout=10)
        t2.join(timeout=10)

        self.assertEqual(len(consumed), num_items)
        self.assertEqual(sorted(consumed), list(range(num_items)))


class TestProducer(unittest.TestCase):
    """Producer thread tests."""

    def test_produces_correct_count(self):
        buf = BoundedBuffer(capacity=20)
        p = Producer(buf, num_items=10, produce_interval=0, name="P1")
        p.start()
        p.join(timeout=5)
        self.assertEqual(p.produced_count, 10)

    def test_stop_signal(self):
        buf = BoundedBuffer(capacity=20)
        p = Producer(buf, num_items=-1, produce_interval=0.01, name="P1")
        p.start()
        time.sleep(0.1)
        p.stop()
        p.join(timeout=5)
        # Should have produced some items but stopped
        self.assertGreater(p.produced_count, 0)


class TestConsumer(unittest.TestCase):
    """Consumer thread tests."""

    def test_consumes_items(self):
        buf = BoundedBuffer(capacity=20)
        for i in range(5):
            buf.put({"seq": i, "producer": "test", "created_at": time.monotonic()})
        buf.put(_POISON_PILL)

        c = Consumer(buf, process_interval=0, name="C1")
        c.start()
        c.join(timeout=5)
        self.assertEqual(c.consumed_count, 5)

    def test_stops_on_poison_pill(self):
        buf = BoundedBuffer(capacity=5)
        buf.put(_POISON_PILL)

        c = Consumer(buf, process_interval=0, name="C1")
        c.start()
        c.join(timeout=5)
        self.assertEqual(c.consumed_count, 0)
        self.assertFalse(c.is_alive())

    def test_stop_event(self):
        buf = BoundedBuffer(capacity=5)
        c = Consumer(buf, process_interval=0, name="C1")
        c.start()
        time.sleep(0.2)
        c.stop()
        c.join(timeout=5)
        self.assertFalse(c.is_alive())


class TestSimulation(unittest.TestCase):
    """End-to-end simulation tests."""

    def test_basic_simulation(self):
        sim = ProducerConsumerSimulation(
            buffer_capacity=5,
            num_producers=2,
            num_consumers=2,
            items_per_producer=10,
            produce_interval=0,
            consume_interval=0,
        )
        metrics = sim.run(timeout=10)
        self.assertEqual(metrics.total_produced, 20)
        self.assertEqual(metrics.total_consumed, 20)

    def test_metrics_contain_per_thread_data(self):
        sim = ProducerConsumerSimulation(
            buffer_capacity=5,
            num_producers=2,
            num_consumers=2,
            items_per_producer=5,
            produce_interval=0,
            consume_interval=0,
        )
        metrics = sim.run(timeout=10)
        self.assertIn("Producer-1", metrics.per_producer)
        self.assertIn("Producer-2", metrics.per_producer)
        self.assertIn("Consumer-1", metrics.per_consumer)
        self.assertIn("Consumer-2", metrics.per_consumer)

    def test_throughput_positive(self):
        sim = ProducerConsumerSimulation(
            buffer_capacity=5,
            num_producers=1,
            num_consumers=1,
            items_per_producer=10,
            produce_interval=0,
            consume_interval=0,
        )
        metrics = sim.run(timeout=10)
        self.assertGreater(metrics.throughput_items_per_sec, 0)

    def test_no_items_lost_under_contention(self):
        """High contention: many producers, small buffer, verify no data loss."""
        sim = ProducerConsumerSimulation(
            buffer_capacity=2,
            num_producers=4,
            num_consumers=4,
            items_per_producer=25,
            produce_interval=0,
            consume_interval=0,
        )
        metrics = sim.run(timeout=15)
        self.assertEqual(metrics.total_produced, 100)
        self.assertEqual(metrics.total_consumed, 100)

    def test_single_producer_single_consumer(self):
        sim = ProducerConsumerSimulation(
            buffer_capacity=10,
            num_producers=1,
            num_consumers=1,
            items_per_producer=50,
            produce_interval=0,
            consume_interval=0,
        )
        metrics = sim.run(timeout=10)
        self.assertEqual(metrics.total_produced, 50)
        self.assertEqual(metrics.total_consumed, 50)


if __name__ == "__main__":
    unittest.main()
