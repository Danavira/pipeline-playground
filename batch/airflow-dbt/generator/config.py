import os

SLEEP_INTERVAL = float(os.getenv("SLEEP_INTERVAL", "1.0"))
BATCH_SIZE = int(os.getenv("BATCH_SIZE", "3"))

PG_DSN = (
    f"host={os.environ['PG_HOST']} "
    f"port={os.getenv('PG_PORT', '5432')} "
    f"dbname={os.environ['PG_DBNAME']} "
    f"user={os.environ['PG_USER']} "
    f"password={os.environ['PG_PASSWORD']}"
)
