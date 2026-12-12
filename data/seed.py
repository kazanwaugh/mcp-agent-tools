"""Regenerate the local database from fictional event inventory."""
from pathlib import Path
import sqlite3

PATH = Path(__file__).with_name("enterprise_ops.db")

def seed(path: Path = PATH) -> None:
    with sqlite3.connect(path) as db:
        db.executescript("""
            CREATE TABLE IF NOT EXISTS customers (
                customer_id INTEGER PRIMARY KEY, name TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS orders (
                order_id INTEGER PRIMARY KEY, customer_id INTEGER NOT NULL,
                sku TEXT NOT NULL, city TEXT NOT NULL, quantity INTEGER NOT NULL,
                value_usd REAL NOT NULL
            );
            CREATE TABLE IF NOT EXISTS inventory (
                sku TEXT NOT NULL, city TEXT NOT NULL, available_units INTEGER NOT NULL,
                PRIMARY KEY (sku, city)
            );
        """)
        db.executemany("INSERT OR REPLACE INTO customers VALUES (?, ?)", [
            (n, f"Demo Event Partner {n:02}") for n in range(1, 11)
        ])
        db.executemany("INSERT OR REPLACE INTO orders VALUES (?, ?, ?, ?, ?, ?)", [
            (4600+n, n, f"AUDIO-{n:03}", "Seattle", n + 2, 500 + 75*n)
            for n in range(1, 11)
        ])
        db.executemany("INSERT OR REPLACE INTO inventory VALUES (?, ?, ?)", [
            (f"AUDIO-{n:03}", "Seattle", 5+n) for n in range(1, 11)
        ])

if __name__ == "__main__":
    seed()
