"""pipeline.db:独立于主 sqlite,存在线工具的任务(和 Slice2 的用户)。

WAL + busy_timeout 支持读写并发。主库仍是只读查询,pipeline.db 承接所有写。
"""
import os
import sqlite3

from ..config import PIPELINE_DB_PATH


def get_pipeline_db():
    """FastAPI dependency:yields pipeline.db 连接,总是关闭。"""
    conn = sqlite3.connect(PIPELINE_DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA busy_timeout=5000")
    try:
        yield conn
    finally:
        conn.close()


def init_pipeline_db():
    """建表 + WAL。启动时调(Slice1 只 tasks 表;Slice2 加 users)。"""
    db_dir = os.path.dirname(PIPELINE_DB_PATH)
    if db_dir:
        os.makedirs(db_dir, exist_ok=True)  # 防御:挂载点未就绪时也确保目录存在
    conn = sqlite3.connect(PIPELINE_DB_PATH)
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA busy_timeout=5000")
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS tasks (
            id TEXT PRIMARY KEY,
            type TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'pending',
            progress INTEGER NOT NULL DEFAULT 0,
            payload TEXT,
            result_path TEXT,
            error TEXT,
            user_id TEXT,
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL
        )
        """
    )
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            email TEXT UNIQUE NOT NULL,
            password_hash TEXT NOT NULL,
            created_at TEXT NOT NULL
        )
        """
    )
    conn.commit()
    conn.close()
