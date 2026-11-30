"""Build the sample SQLite database from data/sample_boq.csv.

Usage:
    python scripts/build_sample_db.py
    python scripts/build_sample_db.py --csv data/sample_boq.csv --db data/sample.db

The data is sample data I made up for this demo. It is not from a
real project or a real client.
"""

import argparse
import csv
import os
import sqlite3
import sys

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def build(csv_path, db_path):
    """Create the boq_items table and load the CSV rows. Returns row count."""
    if os.path.exists(db_path):
        os.remove(db_path)
    conn = sqlite3.connect(db_path)
    try:
        conn.execute(
            "CREATE TABLE boq_items ("
            "id INTEGER PRIMARY KEY, "
            "trade TEXT NOT NULL, "
            "description TEXT NOT NULL, "
            "unit TEXT NOT NULL, "
            "quantity REAL NOT NULL, "
            "rate REAL NOT NULL)"
        )
        with open(csv_path, newline="", encoding="utf-8") as handle:
            reader = csv.DictReader(handle)
            rows = [
                (
                    row["trade"].strip(),
                    row["description"].strip(),
                    row["unit"].strip(),
                    float(row["quantity"]),
                    float(row["rate"]),
                )
                for row in reader
            ]
        conn.executemany(
            "INSERT INTO boq_items (trade, description, unit, quantity, rate) "
            "VALUES (?, ?, ?, ?, ?)",
            rows,
        )
        conn.commit()
    finally:
        conn.close()
    return len(rows)


def main(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument("--csv", default=os.path.join(REPO_ROOT, "data", "sample_boq.csv"))
    parser.add_argument("--db", default=os.path.join(REPO_ROOT, "data", "sample.db"))
    args = parser.parse_args(argv)
    count = build(args.csv, args.db)
    print("Built %s with %d sample rows." % (args.db, count))
    return 0


if __name__ == "__main__":
    sys.exit(main())
