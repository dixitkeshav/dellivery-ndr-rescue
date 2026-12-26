"""Offline encrypted snapshot for a maintenance window. Requires the original DATA_KEY."""

import argparse
import json
import os
from pathlib import Path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=["export", "verify", "restore"])
    parser.add_argument("file", type=Path)
    args = parser.parse_args()
    if not os.getenv("DATA_KEY") or not (os.getenv("DB") or os.getenv("DATABASE_URL")):
        parser.error("Set DATA_KEY and exactly one explicit DB or DATABASE_URL")
    if os.getenv("DB") and os.getenv("DATABASE_URL"):
        parser.error("Ambiguous database")
    os.umask(0o077)
    import storage as s

    tables = {"chats": 2, "lookup": 5, "jobs": 2, "preferences": 2, "suppression": 1}
    if args.mode == "export":
        with s.mutex, s.db:
            cur = s.db.cursor()
            cur.execute(
                "BEGIN ISOLATION LEVEL REPEATABLE READ READ ONLY" if s.url else "BEGIN"
            )
            snapshot = {}
            for table in tables:
                cur.execute("SELECT * FROM " + table)
                snapshot[table] = cur.fetchall()
        with args.file.open("xb") as out:
            out.write(s.pack(snapshot).encode())
    data = s.unpack(args.file.read_text())
    if set(data) != set(tables):
        raise ValueError("Unexpected snapshot schema")
    for table, n in tables.items():
        if any(len(row) != n for row in data[table]):
            raise ValueError("Column mismatch")
    ids = set()
    for cid, body in data["chats"]:
        if s.unpack(body)["id"] != cid:
            raise ValueError("Chat mismatch")
        ids.add(cid)
    if ids != {row[0] for row in data["lookup"]}:
        raise ValueError("Index mismatch")
    for _, body in data["preferences"]:
        s.unpack(body)
    if args.mode == "restore":
        with s.mutex, s.db:
            cur = s.db.cursor()
            for table in tables:
                cur.execute("SELECT COUNT(*) FROM " + table)
                if cur.fetchone()[0]:
                    raise RuntimeError("Only restore into an empty database")
            for table, n in tables.items():
                slots = ",".join(["%s" if s.url else "?"] * n)
                cur.executemany(
                    "INSERT INTO " + table + " VALUES (" + slots + ")", data[table]
                )
    print(args.mode, "verified", json.dumps({k: len(v) for k, v in data.items()}))


if __name__ == "__main__":
    main()
