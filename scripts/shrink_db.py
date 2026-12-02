#!/usr/bin/env python3
"""Slice #14: shrink sqlite by dropping proteins/cds_sequences tables.

Sequences are now read from the source .fa files (app/infra/fasta.py), so the
raw sequence text no longer needs to live in the DB (it was the main cause of
the 8.3G bloat).

Usage: python shrink_db.py [db_path]
Backs up to <db>.bak first, then DROP + VACUUM. Safe to re-run (idempotent).
"""
import sqlite3
import os
import sys
import shutil

DB = sys.argv[1] if len(sys.argv) > 1 else "plantsnpdb.sqlite"

if not os.path.isfile(DB):
    sys.exit(f"DB not found: {DB}")

before = os.path.getsize(DB)
backup = DB + ".bak"
shutil.copy(DB, backup)
print(f"backup  -> {backup}")

conn = sqlite3.connect(DB)
for tbl in ("proteins", "cds_sequences"):
    cur = conn.execute(f"SELECT COUNT(*) FROM sqlite_master WHERE type='table' AND name='{tbl}'")
    if cur.fetchone()[0]:
        conn.execute(f"DROP TABLE {tbl}")
        print(f"dropped  {tbl}")
    else:
        print(f"skip     {tbl} (not present)")
conn.commit()
conn.execute("VACUUM")
conn.close()

after = os.path.getsize(DB)
saved = before - after
print(f"size     {before/1e6:.1f} MB -> {after/1e6:.1f} MB  (saved {saved/1e6:.1f} MB, {saved*100//before}%)")
