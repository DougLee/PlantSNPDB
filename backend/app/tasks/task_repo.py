"""TaskRepository:pipeline.db tasks 表的 CRUD。

状态机:pending → running → succeeded/failed
- submit:create_task → pending,然后 celery delay
- task 开始:running
- task 完成:succeeded + result_path;失败:failed + error
"""
import datetime
import sqlite3

from ..config import PIPELINE_DB_PATH


def _now() -> str:
    return datetime.datetime.utcnow().isoformat()


def _connect() -> sqlite3.Connection:
    conn = sqlite3.connect(PIPELINE_DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA busy_timeout=5000")
    return conn


def create_task(task_type: str, payload: str | None = None, user_id: int | None = None) -> str:
    """新建 pending 任务,返回 task_id。"""
    import uuid

    task_id = uuid.uuid4().hex[:12]
    now = _now()
    conn = _connect()
    conn.execute(
        "INSERT INTO tasks (id, type, status, progress, payload, user_id, created_at, updated_at) "
        "VALUES (?, ?, 'pending', 0, ?, ?, ?, ?)",
        (task_id, task_type, payload, user_id, now, now),
    )
    conn.commit()
    conn.close()
    return task_id


def get_task(task_id: str) -> dict | None:
    conn = _connect()
    row = conn.execute("SELECT * FROM tasks WHERE id=?", (task_id,)).fetchone()
    conn.close()
    return dict(row) if row else None


def update_task(
    task_id: str,
    status: str,
    progress: int | None = None,
    result_path: str | None = None,
    error: str | None = None,
) -> None:
    fields, vals = ["status=?", "updated_at=?"], [status, _now()]
    if progress is not None:
        fields.insert(0, "progress=?")
        vals.insert(0, progress)
    if result_path is not None:
        fields.append("result_path=?")
        vals.append(result_path)
    if error is not None:
        fields.append("error=?")
        vals.append(error)
    vals.append(task_id)
    conn = _connect()
    conn.execute(f"UPDATE tasks SET {', '.join(fields)} WHERE id=?", vals)
    conn.commit()
    conn.close()


def fail_all_running() -> int:
    """把所有 running 任务标 failed(worker 重启自愈)。返回受影响行数。"""
    conn = _connect()
    cur = conn.execute(
        "UPDATE tasks SET status='failed', error='worker restarted', updated_at=? "
        "WHERE status='running'",
        (_now(),),
    )
    conn.commit()
    n = cur.rowcount
    conn.close()
    return n
