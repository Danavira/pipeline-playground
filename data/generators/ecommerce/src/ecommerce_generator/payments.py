from datetime import datetime
from decimal import Decimal
from typing import NamedTuple

from ecommerce_generator.base import Generator, to_cents
from ecommerce_generator.orders import Order

MINUTE = 60
DAY = 24 * 60 * MINUTE

# Synthetic provider names, with the payment methods each one accepts.
PROVIDERS = {
    "cardpay": ("credit_card", "debit_card"),
    "walletpay": ("wallet",),
    "bankpay": ("bank_transfer",),
}


class Payment(NamedTuple):
    payment_id: int
    order_id: int
    provider: str
    provider_reference: str | None
    payment_method: str
    status: str
    amount: Decimal
    refunded_amount: Decimal
    paid_at: datetime | None
    created_at: datetime
    updated_at: datetime


class PaymentGenerator(Generator):
    table = "payments"

    def __init__(self, seed: int) -> None:
        super().__init__(seed)
        self.last_id = 0

    def for_order(self, order: Order) -> list[Payment]:
        """The order's payment, sometimes preceded by a failed attempt."""
        payments = []
        attempted_at = order.created_at
        if self.chance(0.05):
            payments.append(self._payment(order, "failed", attempted_at))
            attempted_at = self.later(attempted_at, 10 * MINUTE)
        payments.append(self._payment(order, self._status(order), attempted_at))
        return payments

    def _status(self, order: Order) -> str:
        if order.status == "pending":
            return "pending"
        if order.status == "confirmed":
            return "authorized"
        if order.status == "cancelled":
            return "cancelled"
        if order.status == "delivered":
            draw = self.rng.random()
            if draw < 0.03:
                return "refunded"
            if draw < 0.05:
                return "partially_refunded"
        return "captured"

    def _payment(self, order: Order, status: str, created_at: datetime) -> Payment:
        self.last_id += 1
        provider = self.rng.choice(tuple(PROVIDERS))
        amount = order.total_amount

        # Status, paid_at and refunded_amount must agree; the schema can't check it.
        paid_at = None
        refunded = Decimal(0)
        updated_at = created_at
        if status in ("captured", "refunded", "partially_refunded"):
            paid_at = updated_at = self.later(created_at, 5 * MINUTE)
        if status == "refunded":
            refunded = amount
        elif status == "partially_refunded":
            refunded = to_cents(amount / 2)
        if refunded:
            # Refunds follow delivery.
            updated_at = self.later(max(order.updated_at, updated_at), 30 * DAY)
        elif status == "cancelled":
            updated_at = max(order.updated_at, created_at)

        return Payment(
            payment_id=self.last_id,
            order_id=order.order_id,
            provider=provider,
            # The provider hasn't answered yet while a payment is pending.
            provider_reference=(
                None if status == "pending" else f"{provider}-{self.last_id:010d}"
            ),
            payment_method=self.rng.choice(PROVIDERS[provider]),
            status=status,
            amount=amount,
            refunded_amount=refunded,
            paid_at=paid_at,
            created_at=created_at,
            updated_at=updated_at,
        )
