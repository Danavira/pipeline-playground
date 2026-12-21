import random
from datetime import datetime, timedelta, timezone

from mimesis import Internet, Person
from mimesis.locales import Locale

_person = Person(Locale.EN)
_internet = Internet()


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def random_past(max_days: int = 90) -> datetime:
    offset = timedelta(seconds=random.randint(0, max_days * 86_400))
    return utcnow() - offset


def fake_email() -> str:
    return f"{_person.username()}.{random.randint(10, 999)}@{_internet.free_email_domain()}"
