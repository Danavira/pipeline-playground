import logging
import random
import sys
import time

import psycopg

from .config import BATCH_SIZE, PG_DSN, SLEEP_INTERVAL
from .db import ensure_schema, generate_activity, generate_user, seed_personas

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s %(message)s",
    stream=sys.stdout,
)
log = logging.getLogger(__name__)


def _connect() -> psycopg.Connection:
    log.info("Connecting to PostgreSQL...")
    return psycopg.connect(PG_DSN, autocommit=False)


def main() -> None:
    conn = _connect()
    ensure_schema(conn)
    seed_personas(conn)

    log.info(
        "Starting BeMe data generation — batch_size=%d  interval=%.1fs",
        BATCH_SIZE,
        SLEEP_INTERVAL,
    )

    total_users = 0
    total_activity = 0

    while True:
        try:
            for _ in range(BATCH_SIZE):
                user_id = generate_user(conn)
                if user_id:
                    total_users += 1
                    for _ in range(random.randint(1, 5)):
                        generate_activity(conn, user_id)
                        total_activity += 1

            if total_users % 50 == 0 and total_users > 0:
                log.info(
                    "Progress: users=%d  activity_records=%d",
                    total_users,
                    total_activity,
                )

        except Exception as exc:
            log.exception("Error during generation: %s", exc)
            conn.rollback()
            try:
                conn.close()
            except Exception:
                pass
            log.info("Reconnecting...")
            conn = _connect()

        time.sleep(SLEEP_INTERVAL)
