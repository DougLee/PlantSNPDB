"""在线工具任务端点。

Slice1:echo(链路验证)/ Slice2:认证 / Slice3:mk + upload。
"""
import json
import os
import shutil
import uuid

from fastapi import APIRouter, Depends, HTTPException, UploadFile, File
from pydantic import BaseModel

from ..config import PIPELINE_IO_DIR
from ..tasks import task_repo
from ..tasks.auth import AuthDependency
from ..tasks.echo_task import echo_task
from ..tasks.mk_task import mk_task
from ..tasks.validator import validate_pi_table

router = APIRouter(prefix="/api/pipeline", tags=["pipeline"])

# batch_mk_test.py 输出 14 列;前端 MkResultsTable 的 ComparisonResult 字段对齐
MK_COLS = [
    "gene1", "gene2", "Dn", "Ds", "Pn", "Ps",
    "num_test_div", "num_ref_div", "pi_test_mean", "pi_ref_mean",
    "NI_MK", "p_val_MK", "NI_MKA", "p_val_MKA",
]


class SubmitRequest(BaseModel):
    type: str = "echo"
    payload: str | None = None
    input_id: str | None = None


def _upload_path(input_id: str) -> str:
    return os.path.join(PIPELINE_IO_DIR, "uploads", f"{input_id}.tsv")


@router.post("/upload")
async def upload(file: UploadFile = File(...), user=Depends(AuthDependency)):
    """上传 Pi 表(result_with_pi.tsv)→ input_id。校验失败返回 400。"""
    input_id = uuid.uuid4().hex[:12]
    os.makedirs(os.path.join(PIPELINE_IO_DIR, "uploads"), exist_ok=True)
    path = _upload_path(input_id)
    with open(path, "wb") as f:
        shutil.copyfileobj(file.file, f)
    ok, err = validate_pi_table(path)
    if not ok:
        os.remove(path)
        raise HTTPException(status_code=400, detail=f"Invalid Pi table: {err}")
    return {"input_id": input_id}


@router.post("/submit")
def submit(req: SubmitRequest, user=Depends(AuthDependency)):
    """提交任务 → task_id。支持 echo / mk。"""
    if req.type == "echo":
        task_id = task_repo.create_task(req.type, req.payload, user_id=user["id"])
        echo_task.delay(task_id, req.payload)
    elif req.type == "mk":
        if not req.input_id:
            raise HTTPException(
                status_code=400, detail="MK task requires input_id (upload Pi table first)"
            )
        input_path = _upload_path(req.input_id)
        if not os.path.exists(input_path):
            raise HTTPException(status_code=404, detail="Uploaded input not found")
        task_id = task_repo.create_task(req.type, req.input_id, user_id=user["id"])
        mk_task.delay(task_id, input_path)
    else:
        raise HTTPException(status_code=400, detail=f"Unknown task type: {req.type}")
    return {"task_id": task_id, "status": "pending"}


@router.get("/{task_id}/status")
def status(task_id: str, _=Depends(AuthDependency)):
    """轮询任务状态 + 进度。"""
    t = task_repo.get_task(task_id)
    if not t:
        raise HTTPException(status_code=404, detail="Task not found")
    return {
        "task_id": t["id"],
        "status": t["status"],
        "progress": t["progress"],
        "error": t["error"],
    }


@router.get("/{task_id}/result")
def result(task_id: str, _=Depends(AuthDependency)):
    """取任务产物。echo → json;mk → 14 列结果数组。"""
    t = task_repo.get_task(task_id)
    if not t:
        raise HTTPException(status_code=404, detail="Task not found")
    if t["status"] != "succeeded":
        raise HTTPException(
            status_code=400, detail=f"Task not succeeded (status={t['status']})"
        )
    path = t["result_path"]
    if not path or not os.path.exists(path):
        raise HTTPException(status_code=404, detail="Result file not found")
    if t["type"] == "mk":
        rows = []
        with open(path) as f:
            next(f)  # 跳过 batch_mk_test.py 输出的 header 行
            for line in f:
                parts = line.rstrip("\n").split("\t")
                if len(parts) != 14:
                    continue
                row = {}
                for i, col in enumerate(MK_COLS):
                    v = parts[i]
                    try:
                        v = float(v)
                    except ValueError:
                        pass
                    row[col] = v
                rows.append(row)
        return {"type": "mk", "results": rows}
    with open(path) as f:
        return json.load(f)
