from collections.abc import Iterator
from datetime import datetime, timedelta
from typing import NamedTuple

from faker import Faker

from ecommerce_generator.base import ORDERS_START, Generator

# Customers start signing up before the first order, so that every order has
# existing customers to choose from.
SIGNUPS_START = ORDERS_START - timedelta(days=180)
ONE_YEAR = 365 * 24 * 3600


class Customer(NamedTuple):
    customer_id: int
    email: str
    first_name: str
    last_name: str
    phone: str | None
    status: str
    created_at: datetime
    updated_at: datetime


class CustomerGenerator(Generator):
    table = "customers"

    def __init__(self, seed: int, count: int) -> None:
        super().__init__(seed)
        self.count = count
        self.fake = Faker("en_US")
        self.fake.seed_instance(self.stream_seed)

    def rows(self) -> Iterator[Customer]:
        for index in range(self.count):
            customer_id = index + 1
            created_at = self.spread(SIGNUPS_START, index, self.count)
            inactive = self.chance(0.05)
            edited = inactive or self.chance(0.3)
            yield Customer(
                customer_id=customer_id,
                # Built from the ID: unique, and example.com is reserved.
                email=f"customer{customer_id}@example.com",
                first_name=self.fake.first_name(),
                last_name=self.fake.last_name(),
                phone=self._phone() if self.chance(0.8) else None,
                status="inactive" if inactive else "active",
                created_at=created_at,
                updated_at=self.later(created_at, ONE_YEAR) if edited else created_at,
            )

    def _phone(self) -> str:
        # 555-0100 to 555-0199 is reserved for fictional use.
        area = self.rng.randint(201, 989)
        return f"+1-{area}-555-01{self.rng.randrange(100):02d}"
