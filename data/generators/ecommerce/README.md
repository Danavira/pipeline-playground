# E-commerce data generator

Loads synthetic, reproducible e-commerce data into a PostgreSQL source database. It stands in for the application that owns that database; pipelines read from the database and never import this code. See the [feature brief](../../../docs/features/data-generator.md) for the design decisions.

## Run it

Requires [uv](https://docs.astral.sh/uv/) and a PostgreSQL database. From this directory:

```bash
# A throwaway local database, ready for WAL-based extraction
docker run -d --name ecommerce-source -p 127.0.0.1:5432:5432 \
  -e POSTGRES_PASSWORD=postgres postgres:17 -c wal_level=logical

export SOURCE_DSN="postgresql://postgres:postgres@127.0.0.1:5432/postgres"
uv run ecommerce-generator --seed 42 --size S
```

| Option | Default | Meaning |
|---|---|---|
| `--seed` | required | The same seed and size give identical rows |
| `--size` | `S` | Size preset, see below |
| `--dsn` | `$SOURCE_DSN`, then the `PG*` variables | Connection string. Prefer the environment for passwords: arguments show up in process lists |
| `--target-schema` | `public` | Schema to load into, created if missing |
| `--create-schema` / `--no-create-schema` | on | Create the tables first, or load into existing empty ones |

| Size | Customers | Products | Orders |
|---|---|---|---|
| `S` | 1,000 | 200 | 10,000 |
| `M` | 100,000 | 5,000 | 1,000,000 |

Orders have one to five items, and about 5% have an extra failed payment attempt, so those two tables' row counts vary with the seed.

## Behaviour

- **All or nothing:** the tables and rows are created in one transaction. Any error rolls back everything and exits non-zero.
- **Reruns fail, never duplicate:** a run stops if the tables already exist, or already have rows when using `--no-create-schema`. To start over, drop the tables or use another `--target-schema`.
- **WAL:** because the load is one transaction, a logical replication slot sees all of it at once, at commit.

## Data

[`schema.sql`](schema.sql) is the only definition of the tables: `customers`, `products`, `orders`, `order_items` and `payments`.

- Orders cover the two years before a fixed reference time, 2026-01-01 UTC. The current time is never used.
- IDs are sequential and follow creation order. The database doesn't assign them, so later inserts must supply their own.
- Older orders are mostly `delivered`; the last ten days hold the ones in progress. Payment status follows order status.
- Low product IDs sell more than high ones.
- All data is synthetic. Emails use `example.com` and phone numbers use the reserved 555-01xx range.

The Faker version is pinned because another version may give different data for the same seed. Record the generator commit, seed and size in experiment records.

## Code

| File | Role |
|---|---|
| `base.py` | Seeded random stream per table, fixed reference time |
| `customers.py`, `products.py`, `orders.py`, `order_items.py`, `payments.py` | One row type and generator per table |
| `dataset.py` | Size presets, table order and batching |
| `load.py` | Target checks and `COPY`, in one transaction |
| `cli.py` | Command line |

To change a column, update both `schema.sql` and the matching row type.
