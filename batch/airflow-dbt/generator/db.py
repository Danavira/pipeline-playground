import logging
import random
from uuid import uuid4

import psycopg

from .fake import fake_email, random_past, utcnow
from .queries import INSERT_ACTIVITY, INSERT_USER, UPSERT_GENERATED_TASK, UPSERT_PERSONA
from .schema import CREATE_TABLES, INIT_WATERMARKS
from .seed import PERSONAS, TASK_TEMPLATES

log = logging.getLogger(__name__)

_PERSONA_IDS = [p["id"] for p in PERSONAS]


def ensure_schema(conn: psycopg.Connection) -> None:
    with conn.cursor() as cur:
        cur.execute(CREATE_TABLES)
        cur.execute(INIT_WATERMARKS)
    conn.commit()
    log.info("Schema verified.")


def seed_personas(conn: psycopg.Connection) -> None:
    with conn.cursor() as cur:
        cur.executemany(UPSERT_PERSONA, PERSONAS)
    conn.commit()
    log.info("Seeded %d personas.", len(PERSONAS))


def generate_user(conn: psycopg.Connection) -> str | None:
    signup_time = random_past(max_days=90)
    user = {
        "id": str(uuid4()),
        "email": fake_email(),
        "is_premium": random.random() < 0.15,  # 15% premium conversion rate
        "created_at": signup_time,
        "updated_at": signup_time,
    }
    with conn.cursor() as cur:
        cur.execute(INSERT_USER, user)
        row = cur.fetchone()
    conn.commit()
    return row[0] if row else None


def _seed_task_if_missing(
    conn: psycopg.Connection, persona_id: str, day_number: int
) -> None:
    templates = TASK_TEMPLATES.get(persona_id, [])
    if not templates:
        return
    template = templates[(day_number - 1) % len(templates)]
    with conn.cursor() as cur:
        cur.execute(
            UPSERT_GENERATED_TASK,
            {
                "persona_id": persona_id,
                "day_number": day_number,
                "title": template["title"],
                "description": template["description"],
                "created_at": utcnow(),
            },
        )
    conn.commit()


def generate_activity(conn: psycopg.Connection, user_id: str) -> int:
    persona_id = random.choice(_PERSONA_IDS)
    # Weighted toward lower day numbers — simulates drop-off after day 1
    day_number = random.choices(
        range(1, 31),
        weights=[max(1, 31 - d) for d in range(1, 31)],
    )[0]

    _seed_task_if_missing(conn, persona_id, day_number)

    with conn.cursor() as cur:
        cur.execute(
            INSERT_ACTIVITY,
            {
                "user_id": user_id,
                "persona_id": persona_id,
                "day_number": day_number,
                "completed_at": random_past(max_days=30),
            },
        )
    conn.commit()
    return day_number
