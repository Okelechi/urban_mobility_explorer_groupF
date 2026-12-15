"""Write a small SQL dump of the database for submission.

The full database is ~600 MB (too big for GitHub), so this exports the schema,
all lookup tables, the cleaning stats and a sample of trips:
    python tools/export_dump.py --trips 5000 --out database/sample_dump.sql
"""
import argparse
import os
import sqlite3
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from backend import config  # noqa: E402


def sql_value(value):
    if value is None:
        return "NULL"
    if isinstance(value, (int, float)):
        return repr(value)
    return "'" + str(value).replace("'", "''") + "'"


def dump_table(conn, out, table, where=""):
    rows = conn.execute("SELECT * FROM {} {}".format(table, where))
    count = 0
    for row in rows:
        out.write("INSERT INTO {} VALUES ({});\n".format(table, ", ".join(sql_value(v) for v in row)))
        count += 1
    return count


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--trips", type=int, default=5000)
    parser.add_argument("--out", default=os.path.join(config.BASE_DIR, "database", "sample_dump.sql"))
    args = parser.parse_args()

    conn = sqlite3.connect(config.DB_PATH)
    total = conn.execute("SELECT COUNT(*) FROM trips").fetchone()[0]
    stride = max(1, total // max(1, args.trips))
    schema_path = os.path.join(config.BASE_DIR, "backend", "db", "schema.sql")
    os.makedirs(os.path.dirname(args.out), exist_ok=True)
    with open(schema_path) as handle:
        schema = handle.read().replace("-- @@INDEXES@@", "--")
    with open(args.out, "w", newline="\n") as out:
        out.write("-- Sample dump: schema, lookup tables and 1 in {} trips\n".format(stride))
        out.write("-- Load with: sqlite3 sample.db < sample_dump.sql\n\n")
        out.write(schema + "\nBEGIN TRANSACTION;\n")
        for table in ("vendors", "time_periods", "zones", "cleaning_stats"):
            dump_table(conn, out, table)
        n = dump_table(conn, out, "trips", "WHERE rowid % {} = 0 LIMIT {}".format(stride, args.trips))
        dump_table(conn, out, "excluded_records", "LIMIT 2000")
        out.write("COMMIT;\n")
    print("Wrote {} trips to {}".format(n, args.out))


if __name__ == "__main__":
    main()
