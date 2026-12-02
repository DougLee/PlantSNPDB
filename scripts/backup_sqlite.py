#!/usr/bin/env python3
"""在线热备份 plantsnpdb.sqlite → 压缩 → 轮转保留最近 N 份。

在宿主机上跑(不在容器里)。源库以只读方式打开,绝不写生产库。
走 SQLite 在线 backup API:即使有并发写(import 进行中)也能拿到一致快照。

用法: python3 scripts/backup_sqlite.py
建议 crontab: 每日凌晨跑一次(见 docs/deploy-architecture.md)。
"""
import sqlite3
import subprocess
import glob
import os
import sys
import datetime

PROJECT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.environ.get("DB_PATH", os.path.join(PROJECT_DIR, "backend", "plantsnpdb.sqlite"))
DEST_DIR = os.environ.get("PLANTSNP_BACKUP_DIR", os.path.join(PROJECT_DIR, ".local", "backups"))
KEEP = int(os.environ.get("PLANTSNP_BACKUP_KEEP", "7"))


def main():
    os.makedirs(DEST_DIR, exist_ok=True)
    ts = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
    tmp_db = os.path.join(DEST_DIR, f".tmp_{ts}.db")
    dst_gz = os.path.join(DEST_DIR, f"plantsnpdb_{ts}.db.gz")

    # 源库以 URI 只读方式打开,保证绝不向生产库写任何 journal/wal 副作用文件。
    src = sqlite3.connect(f"file:{SRC}?mode=ro", uri=True)
    try:
        dst = sqlite3.connect(tmp_db)
        try:
            src.backup(dst)  # 在线一致快照
        finally:
            dst.close()
    finally:
        src.close()

    # pigz 并行压缩(无文件名参数 → 读 stdin 写 stdout)
    try:
        with open(tmp_db, "rb") as fin, open(dst_gz, "wb") as fout:
            subprocess.run(["pigz"], stdin=fin, stdout=fout, check=True)
    finally:
        if os.path.exists(tmp_db):
            os.remove(tmp_db)
        if os.path.exists(dst_gz) and os.path.getsize(dst_gz) == 0:
            os.remove(dst_gz)
            sys.exit("压缩失败:输出为空,已清理")

    # 轮转:只保留最近 KEEP 份
    files = sorted(glob.glob(os.path.join(DEST_DIR, "plantsnpdb_*.db.gz")))
    for old in files[:-KEEP]:
        os.remove(old)

    size = os.path.getsize(dst_gz) / 1e9
    print(f"✓ 备份完成: {dst_gz} ({size:.2f} GB), 保留 {min(len(files), KEEP)} 份")


if __name__ == "__main__":
    main()
