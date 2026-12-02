"""MK 任务(Slice3):subprocess 调用 batch_mk_test.py 计算 MK/MKA。"""
import os
import subprocess
import sys

from ..config import PIPELINE_IO_DIR
from .celery_app import celery_app
from .task_repo import update_task


@celery_app.task
def mk_task(task_id: str, input_path: str) -> None:
    """Celery task:Pi 表 → mk_results.tsv(14 列)。"""
    update_task(task_id, status="running", progress=0)
    work_dir = os.path.join(PIPELINE_IO_DIR, task_id)
    os.makedirs(work_dir, exist_ok=True)
    result_path = os.path.join(work_dir, "mk_results.tsv")

    # batch_mk_test.py 在仓库 scripts/202606/ 下
    # __file__ = backend/app/tasks/mk_task.py → 4 层 dirname 到项目根(本地 PlantSNPDB / 容器 /app)
    repo = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(__file__))))
    script = os.path.join(repo, "scripts", "202606", "batch_mk_test.py")

    try:
        with open(result_path, "w") as out:
            subprocess.run(
                [sys.executable, script, input_path],
                stdout=out,
                stderr=subprocess.PIPE,
                check=True,
                timeout=300,
            )
        update_task(task_id, status="succeeded", progress=1, result_path=result_path)
    except subprocess.CalledProcessError as e:
        err = e.stderr.decode("utf-8", errors="replace")[:500] if e.stderr else str(e)
        update_task(task_id, status="failed", error=err)
    except subprocess.TimeoutExpired:
        update_task(task_id, status="failed", error="MK computation timed out after 300s")
    except Exception as e:
        update_task(task_id, status="failed", error=str(e)[:500])
