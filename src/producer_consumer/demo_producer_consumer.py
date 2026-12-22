"""Interactive demo of the Producer-Consumer pattern.

Run this script directly to see multiple producers and consumers
operating concurrently with live statistics printed at the end.

Usage::

    python -m src.producer_consumer.demo_producer_consumer
"""

from __future__ import annotations

import sys
import time

from src.producer_consumer.producer_consumer import (
    ProducerConsumerSimulation,
    SimulationMetrics,
)


def _print_header() -> None:
    print("=" * 62)
    print("  Producer-Consumer Pattern Demo")
    print("  Bounded buffer with semaphore synchronisation")
    print("=" * 62)
    print()


def _print_metrics(metrics: SimulationMetrics) -> None:
    print()
    print("-" * 62)
    print("  Simulation Results")
    print("-" * 62)
    print(f"  Total produced:          {metrics.total_produced}")
    print(f"  Total consumed:          {metrics.total_consumed}")
    print(f"  Elapsed time:            {metrics.elapsed_seconds:.3f}s")
    print(f"  Throughput:              {metrics.throughput_items_per_sec:.1f} items/s")
    print(f"  Avg producer wait:       {metrics.avg_producer_wait * 1000:.3f}ms")
    print(f"  Avg consumer wait:       {metrics.avg_consumer_wait * 1000:.3f}ms")
    print(f"  Avg item latency:        {metrics.avg_item_latency * 1000:.3f}ms")
    print()
    print("  Per-producer breakdown:")
    for name, count in sorted(metrics.per_producer.items()):
        print(f"    {name}: {count} items")
    print()
    print("  Per-consumer breakdown:")
    for name, count in sorted(metrics.per_consumer.items()):
        print(f"    {name}: {count} items")
    print("-" * 62)


def main() -> None:
    _print_header()

    configs = [
        {
            "label": "Scenario 1: Balanced (2P / 2C, buffer=5)",
            "buffer_capacity": 5,
            "num_producers": 2,
            "num_consumers": 2,
            "items_per_producer": 50,
            "produce_interval": 0.005,
            "consume_interval": 0.005,
        },
        {
            "label": "Scenario 2: Fast producers, slow consumers (3P / 1C, buffer=3)",
            "buffer_capacity": 3,
            "num_producers": 3,
            "num_consumers": 1,
            "items_per_producer": 30,
            "produce_interval": 0.002,
            "consume_interval": 0.01,
        },
        {
            "label": "Scenario 3: Slow producer, fast consumers (1P / 3C, buffer=10)",
            "buffer_capacity": 10,
            "num_producers": 1,
            "num_consumers": 3,
            "items_per_producer": 60,
            "produce_interval": 0.01,
            "consume_interval": 0.001,
        },
    ]

    for config in configs:
        label = config.pop("label")
        print(f"\n>>> {label}")
        sim = ProducerConsumerSimulation(**config)
        metrics = sim.run(timeout=30.0)
        _print_metrics(metrics)

    print("\nDemo complete.")


if __name__ == "__main__":
    main()
