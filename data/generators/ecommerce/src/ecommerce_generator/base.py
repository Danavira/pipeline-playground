"""Shared building blocks: seeded randomness and a fixed clock."""

import random
from datetime import UTC, datetime, timedelta
from decimal import ROUND_HALF_UP, Decimal
from typing import ClassVar

# Every timestamp is an offset from these, never from the current time.
REFERENCE_TIME = datetime(2026, 1, 1, tzinfo=UTC)
ORDERS_START = REFERENCE_TIME - timedelta(days=730)

CURRENCY = "USD"
CENT = Decimal("0.01")


def to_cents(amount: Decimal) -> Decimal:
    return amount.quantize(CENT, rounding=ROUND_HALF_UP)


class Generator:
    """Base class for one table's generator.

    Each table gets its own random stream, derived from the run's seed and the
    table name, so changing one generator doesn't shift the values of another.
    """

    table: ClassVar[str]

    def __init__(self, seed: int) -> None:
        self.stream_seed = f"{seed}:{self.table}"
        self.rng = random.Random(self.stream_seed)

    def chance(self, probability: float) -> bool:
        return self.rng.random() < probability

    def later(self, moment: datetime, max_seconds: int) -> datetime:
        """A random time after `moment`, but never past the reference time."""
        delay = timedelta(seconds=self.rng.randint(1, max_seconds))
        return min(moment + delay, REFERENCE_TIME)

    def spread(self, start: datetime, index: int, count: int) -> datetime:
        """The time of event `index` of `count`, spread evenly with jitter.

        Times never decrease as `index` grows, so IDs follow creation order,
        as they would in a real application.
        """
        span = int((REFERENCE_TIME - start).total_seconds())
        slot_start = span * index // count
        slot_end = span * (index + 1) // count
        offset = self.rng.randrange(slot_start, max(slot_end, slot_start + 1))
        return start + timedelta(seconds=offset)
