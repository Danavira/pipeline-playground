"""Wires the table generators together in dependency order."""

from collections.abc import Iterator, Sequence
from itertools import batched
from typing import NamedTuple

from ecommerce_generator.customers import Customer, CustomerGenerator
from ecommerce_generator.order_items import OrderItem, OrderItemGenerator
from ecommerce_generator.orders import Order, OrderGenerator
from ecommerce_generator.payments import Payment, PaymentGenerator
from ecommerce_generator.products import Product, ProductGenerator

# Row type per table, parents first. The field names are the COPY columns.
TABLES: dict[str, type[NamedTuple]] = {
    "customers": Customer,
    "products": Product,
    "orders": Order,
    "order_items": OrderItem,
    "payments": Payment,
}

ORDERS_PER_BATCH = 10_000


class Size(NamedTuple):
    customers: int
    products: int
    orders: int


SIZES = {
    "S": Size(customers=1_000, products=200, orders=10_000),
    "M": Size(customers=100_000, products=5_000, orders=1_000_000),
}


def generate(seed: int, size: Size) -> Iterator[tuple[str, Sequence[tuple]]]:
    """Yield (table, rows) batches; a batch only references earlier batches.

    Customers and products stay in memory because orders refer to them. Orders
    and their children are batched, so memory doesn't grow with order count.
    """
    customers = list(CustomerGenerator(seed, size.customers).rows())
    yield "customers", customers
    products = list(ProductGenerator(seed, size.products).rows())
    yield "products", products

    items = OrderItemGenerator(seed, products)
    orders = OrderGenerator(seed, size.orders, customers, items)
    payments = PaymentGenerator(seed)
    for batch in batched(orders.rows(), ORDERS_PER_BATCH):
        yield "orders", [order for order, _ in batch]
        yield "order_items", [item for _, lines in batch for item in lines]
        yield (
            "payments",
            [payment for order, _ in batch for payment in payments.for_order(order)],
        )
