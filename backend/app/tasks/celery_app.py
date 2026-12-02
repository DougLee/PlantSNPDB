"""Celery app:broker + result backend 都用 redis。

worker 启动命令:celery -A app.tasks.celery_app worker --loglevel=info
(Slice1 并发 1;PRD 上限 2,MMseqs2 阶段限 8 线程 — 后续 milestone 调。)
"""
from celery import Celery
from celery.signals import worker_ready

from ..config import REDIS_URL

celery_app = Celery(
    "plantsnpdb",
    broker=REDIS_URL,
    backend=REDIS_URL,
    include=["app.tasks.echo_task", "app.tasks.mk_task"],
)
celery_app.conf.update(
    worker_concurrency=1,          # Slice1:单任务跑通链路
    task_acks_late=True,           # worker 崩溃时任务重回队列
    worker_prefetch_multiplier=1,  # 不预取,避免一个长任务堵队列
)


@worker_ready.connect
def _mark_stale_running_failed(**_):
    """worker 启动时,把上次没跑完(running)的任务标 failed(状态机自愈)。

    原因:task 执行中把 status 置 running,若 worker 被杀/重启,该任务永远卡 running。
    重启后这里扫一遍归 failed,前端能看到失败而非无限 pending。"""
    try:
        from .task_repo import fail_all_running
        fail_all_running()
    except Exception:
        # pipeline.db 尚未初始化等情况,不阻塞 worker 启动
        pass
