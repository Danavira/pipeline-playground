import argparse
import os
import sys
import time

import psycopg

from ecommerce_generator.dataset import SIZES, generate
from ecommerce_generator.load import TargetError, load


def parse_args(argv: list[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog="ecommerce-generator",
        description="Load seeded, reproducible e-commerce data into PostgreSQL.",
    )
    parser.add_argument(
        "--seed", type=int, required=True, help="same seed and size, same data"
    )
    parser.add_argument("--size", choices=SIZES, default="S", help="default: S")
    parser.add_argument(
        "--dsn",
        default=os.environ.get("SOURCE_DSN", ""),
        help="connection string; default: $SOURCE_DSN, then the PG* variables",
    )
    parser.add_argument(
        "--target-schema", default="public", help="schema to load into; default: public"
    )
    parser.add_argument(
        "--create-schema",
        action=argparse.BooleanOptionalAction,
        default=True,
        help="create the schema and tables first; default: on",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    started = time.perf_counter()
    try:
        counts = load(
            args.dsn,
            args.target_schema,
            args.create_schema,
            generate(args.seed, SIZES[args.size]),
        )
    except (TargetError, psycopg.Error) as error:
        print(f"error: {error}", file=sys.stderr)
        print("Nothing was loaded.", file=sys.stderr)
        return 1

    elapsed = time.perf_counter() - started
    print(
        f"Loaded seed {args.seed}, size {args.size} into schema "
        f"{args.target_schema!r} in {elapsed:.1f}s"
    )
    for table, count in counts.items():
        print(f"  {table:<12} {count:>10,}")
    return 0
