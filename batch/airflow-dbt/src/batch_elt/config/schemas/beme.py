from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Optional
from uuid import uuid4


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


@dataclass
class User:
    email: str
    is_premium: bool = False
    id: str = field(default_factory=lambda: str(uuid4()))
    created_at: datetime = field(default_factory=_utcnow)
    updated_at: datetime = field(default_factory=_utcnow)


@dataclass
class Persona:
    id: str
    name: str
    category: str
    system_prompt: str
    is_active: bool = True
    base_template_modifiers: Optional[str] = None
    created_at: datetime = field(default_factory=_utcnow)
    updated_at: datetime = field(default_factory=_utcnow)


@dataclass
class GeneratedTask:
    persona_id: str
    day_number: int
    title: str
    description: str
    created_at: datetime = field(default_factory=_utcnow)


@dataclass
class UserActivity:
    user_id: str
    persona_id: str
    day_number: int
    completed_at: datetime = field(default_factory=_utcnow)
