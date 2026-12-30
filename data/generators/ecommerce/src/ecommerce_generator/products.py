from collections.abc import Iterator
from datetime import datetime, timedelta
from decimal import Decimal
from typing import NamedTuple

from faker import Faker

from ecommerce_generator.base import CURRENCY, ORDERS_START, Generator

# The whole catalogue exists before the first order.
CATALOGUE_START = ORDERS_START - timedelta(days=365)
CATALOGUE_DAYS = 365

CATEGORIES = {
    "Home": ("Lamp", "Cushion", "Vase", "Blanket", "Clock"),
    "Kitchen": ("Mug", "Pan", "Knife", "Bowl", "Kettle"),
    "Outdoor": ("Tent", "Backpack", "Bottle", "Chair", "Torch"),
    "Office": ("Notebook", "Desk Mat", "Pen Set", "Organizer", "Stand"),
    "Clothing": ("Jacket", "T-Shirt", "Scarf", "Cap", "Socks"),
}
STYLES = ("Classic", "Compact", "Modern", "Rustic", "Everyday", "Premium")
MATERIALS = ("Cotton", "Steel", "Oak", "Ceramic", "Recycled", "Bamboo")


class Product(NamedTuple):
    product_id: int
    sku: str
    name: str
    description: str | None
    category: str | None
    price: Decimal
    currency: str
    stock_quantity: int
    is_active: bool
    created_at: datetime
    updated_at: datetime


class ProductGenerator(Generator):
    table = "products"

    def __init__(self, seed: int, count: int) -> None:
        super().__init__(seed)
        self.count = count
        self.fake = Faker("en_US")
        self.fake.seed_instance(self.stream_seed)

    def rows(self) -> Iterator[Product]:
        for index in range(self.count):
            product_id = index + 1
            category = self.rng.choice(tuple(CATEGORIES))
            name = " ".join(
                (
                    self.rng.choice(STYLES),
                    self.rng.choice(MATERIALS),
                    self.rng.choice(CATEGORIES[category]),
                )
            )
            day = CATALOGUE_DAYS * index // self.count
            created_at = CATALOGUE_START + timedelta(
                days=day, seconds=self.rng.randrange(24 * 3600)
            )
            yield Product(
                product_id=product_id,
                sku=f"SKU-{product_id:06d}",
                name=name,
                description=self.fake.sentence() if self.chance(0.9) else None,
                category=category,
                price=Decimal(self.rng.randint(299, 24_999)) / 100,
                currency=CURRENCY,
                stock_quantity=self.rng.randint(0, 500),
                is_active=self.chance(0.95),
                created_at=created_at,
                updated_at=self.later(created_at, 3 * 365 * 24 * 3600),
            )
