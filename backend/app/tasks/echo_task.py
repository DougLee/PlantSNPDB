"""Echo task:延迟后把输入原样写到 result.json。

Slice1 用它端到端验证异步链路(提交→running→succeeded→取产物),不含真实算法。
真实阶段4 task_mk 在 Slice3 替换,沿用同样的"更新状态 + 写产物文件"模式。
"""
import json
import os
import time

from ..config import PIPELINE_IO_DIR
from .celery_app import celery_app
from .task_repo import update_task


@celery_app.task
def echo_task(task_id: str, payload: str | None):
    update_task(task_id, status="running", progress=0)
    time.sleep(10)  # 模拟计算耗时

    work_dir = os.path.join(PIPELINE_IO_DIR, task_id)
    os.makedirs(work_dir, exist_ok=True)
    result_path = os.path.join(work_dir, "result.json")
    with open(result_path, "w") as f:
        json.dump({"echo": payload, "task_id": task_id}, f, ensure_ascii=False)

    update_task(task_id, status="succeeded", progress=1, result_path=result_path)
    return {"task_id": task_id, "result_path": result_path}
