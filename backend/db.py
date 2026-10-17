"""Neon Postgres helper for SaleRadar."""
import os
from dotenv import load_dotenv
import psycopg

load_dotenv(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".env"))


def get_url():
    url = os.environ.get("DATABASE_URL", "").strip().strip("'\"")
    if not url:
        raise RuntimeError("DATABASE_URL set nahi hai")
    return url


def connect():
    return psycopg.connect(get_url(), connect_timeout=15)


SCHEMA = """
CREATE TABLE IF NOT EXISTS products (
    brand        TEXT NOT NULL,
    product_url  TEXT NOT NULL,
    data         JSONB NOT NULL,
    source_file  TEXT,
    status       TEXT NOT NULL DEFAULT 'active',
    first_seen   TIMESTAMPTZ,
    last_seen    TIMESTAMPTZ,
    missing_runs INT NOT NULL DEFAULT 0,
    removed_at   TIMESTAMPTZ,
    updated_at   TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (brand, product_url)
);
CREATE INDEX IF NOT EXISTS idx_products_status ON products (status);
CREATE INDEX IF NOT EXISTS idx_products_brand ON products (brand);

CREATE TABLE IF NOT EXISTS runs (
    run_id      TEXT PRIMARY KEY,
    started_at  TIMESTAMPTZ,
    finished_at TIMESTAMPTZ,
    status      TEXT,
    data        JSONB NOT NULL
);

CREATE TABLE IF NOT EXISTS kv_state (
    key        TEXT PRIMARY KEY,
    value      JSONB NOT NULL,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
"""


def init_schema():
    with connect() as conn:
        conn.execute(SCHEMA)
        conn.commit()
    print("Tables ready: products, runs, kv_state")


if __name__ == "__main__":
    init_schema()
