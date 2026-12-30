from collections.abc import Sequence
from datetime import datetime
from decimal import Decimal
from typing import NamedTuple

from ecommerce_generator.base import Generator
from ecommerce_generator.products import Product

ITEMS_PER_ORDER = (1, 1, 1, 2, 2, 3, 4, 5)
QUANTITIES = (1, 1, 1, 1, 2, 2, 3)


class OrderItem(NamedTuple):
    order_item_id: int
    order_id: int
    product_id: int
    product_name: str
    quantity: int
    unit_price: Decimal
    line_total: Decimal
    created_at: datetime
    updated_at: datetime


class OrderItemGenerator(Generator):
    table = "order_items"

    def __init__(self, seed: int, products: Sequence[Product]) -> None:
        super().__init__(seed)
        self.products = products
        self.last_id = 0

    def for_order(self, order_id: int, created_at: datetime) -> list[OrderItem]:
        """One to five lines, each for a different product."""
        # A dict drops repeats while keeping a deterministic order.
        picks = dict.fromkeys(
            self._popular_index() for _ in range(self.rng.choice(ITEMS_PER_ORDER))
        )
        items = []
        for index in picks:
            product = self.products[index]
            quantity = self.rng.choice(QUANTITIES)
            self.last_id += 1
            items.append(
                OrderItem(
                    order_item_id=self.last_id,
                    order_id=order_id,
                    product_id=product.product_id,
                    product_name=product.name,
                    quantity=quantity,
                    unit_price=product.price,
                    line_total=quantity * product.price,
                    created_at=created_at,
                    updated_at=created_at,
                )
            )
        return items

    def _popular_index(self) -> int:
        """Squaring favours low indexes, so some products sell far more."""
        position = self.rng.random()
        return int(position * position * len(self.products))
