from bisect import bisect_right
from collections.abc import Iterator, Sequence
from datetime import datetime, timedelta
from decimal import Decimal
from typing import NamedTuple

from faker import Faker

from ecommerce_generator.base import (
    CURRENCY,
    ORDERS_START,
    REFERENCE_TIME,
    Generator,
    to_cents,
)
from ecommerce_generator.customers import Customer
from ecommerce_generator.order_items import OrderItem, OrderItemGenerator

HOUR = 3600
DAY = 24 * HOUR
TAX_RATE = Decimal("0.08")
DISCOUNT_RATES = (Decimal("0.05"), Decimal("0.10"), Decimal("0.20"))
FREE_SHIPPING_FROM = Decimal(100)
SHIPPING_FEE = Decimal("5.99")

# How long after ordering the last status change can have happened.
MAX_SECONDS_TO_STATUS = {
    "confirmed": HOUR,
    "processing": DAY,
    "shipped": 3 * DAY,
    "delivered": 10 * DAY,
    "cancelled": DAY,
}


class Order(NamedTuple):
    order_id: int
    customer_id: int
    order_number: str
    status: str
    currency: str
    subtotal: Decimal
    discount_amount: Decimal
    tax_amount: Decimal
    shipping_amount: Decimal
    total_amount: Decimal
    shipping_name: str | None
    shipping_address1: str | None
    shipping_address2: str | None
    shipping_city: str | None
    shipping_region: str | None
    shipping_postal: str | None
    shipping_country: str | None
    created_at: datetime
    updated_at: datetime


class Address(NamedTuple):
    address1: str
    address2: str | None
    city: str
    region: str
    postal: str


class OrderGenerator(Generator):
    """Generates each order together with its items, because the order's
    subtotal is the sum of its item lines."""

    table = "orders"

    def __init__(
        self,
        seed: int,
        count: int,
        customers: Sequence[Customer],
        items: OrderItemGenerator,
    ) -> None:
        super().__init__(seed)
        self.count = count
        self.customers = customers
        self.signup_times = [customer.created_at for customer in customers]
        self.items = items
        self.fake = Faker("en_US")
        self.fake.seed_instance(self.stream_seed)
        self.addresses: dict[int, Address] = {}

    def rows(self) -> Iterator[tuple[Order, list[OrderItem]]]:
        for index in range(self.count):
            order_id = index + 1
            created_at = self.spread(ORDERS_START, index, self.count)
            items = self.items.for_order(order_id, created_at)
            yield self._order(order_id, created_at, items), items

    def _order(
        self, order_id: int, created_at: datetime, items: list[OrderItem]
    ) -> Order:
        customer = self._customer_at(created_at)
        address = self._address_of(customer)
        status = self._status(REFERENCE_TIME - created_at)

        # Round every part before adding them up, so the total matches exactly.
        subtotal = sum((item.line_total for item in items), Decimal(0))
        discount = Decimal(0)
        if self.chance(0.2):
            discount = to_cents(subtotal * self.rng.choice(DISCOUNT_RATES))
        tax = to_cents((subtotal - discount) * TAX_RATE)
        shipping = Decimal(0) if subtotal >= FREE_SHIPPING_FROM else SHIPPING_FEE

        return Order(
            order_id=order_id,
            customer_id=customer.customer_id,
            order_number=f"ORD-{order_id:09d}",
            status=status,
            currency=CURRENCY,
            subtotal=subtotal,
            discount_amount=discount,
            tax_amount=tax,
            shipping_amount=shipping,
            total_amount=subtotal - discount + tax + shipping,
            shipping_name=f"{customer.first_name} {customer.last_name}",
            shipping_address1=address.address1,
            shipping_address2=address.address2,
            shipping_city=address.city,
            shipping_region=address.region,
            shipping_postal=address.postal,
            shipping_country="US",
            created_at=created_at,
            updated_at=(
                created_at
                if status == "pending"
                else self.later(created_at, MAX_SECONDS_TO_STATUS[status])
            ),
        )

    def _customer_at(self, moment: datetime) -> Customer:
        """A random customer who had signed up by `moment`."""
        signed_up = bisect_right(self.signup_times, moment)
        return self.customers[self.rng.randrange(signed_up)]

    def _address_of(self, customer: Customer) -> Address:
        """Customers keep one address, which also avoids slow Faker calls."""
        address = self.addresses.get(customer.customer_id)
        if address is None:
            address = Address(
                address1=self.fake.street_address(),
                address2=(self.fake.secondary_address() if self.chance(0.2) else None),
                city=self.fake.city(),
                region=self.fake.state_abbr(),
                postal=self.fake.postcode(),
            )
            self.addresses[customer.customer_id] = address
        return address

    def _status(self, age: timedelta) -> str:
        """Older orders are further along; a few are cancelled at any age."""
        if self.chance(0.06):
            return "cancelled"
        if age < timedelta(days=1):
            return self.rng.choice(("pending", "confirmed"))
        if age < timedelta(days=3):
            return self.rng.choice(("confirmed", "processing"))
        if age < timedelta(days=10):
            return self.rng.choice(("processing", "shipped"))
        return "delivered"
