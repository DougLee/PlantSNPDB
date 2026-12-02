"""MK/MKA 测试端点 (工具四,阶段4)。

GET /api/mktest?speciesA&speciesB&query_gene&target_gene —— 公开、同步、不走 Celery。
复用 diversity_with_pi 拿 22 列位点表,内联 mk_compute 跑 MK/MKA → 14 列结果。
"""
from fastapi import APIRouter, HTTPException

from ..infra.diversity import diversity_with_pi
from ..infra.mktest import mk_compute

router = APIRouter(prefix="/api/mktest", tags=["mktest"])


@router.get("")
def mktest(speciesA: str, speciesB: str, query_gene: str, target_gene: str):
    try:
        rows, warnings = diversity_with_pi(speciesA, speciesB, query_gene, target_gene)
    except ValueError as e:
        # 无 gff/genome / 脚本缺失 → 400
        raise HTTPException(status_code=400, detail=str(e))
    except RuntimeError as e:
        # 脚本崩溃 / 子进程失败 → 400
        raise HTTPException(status_code=400, detail=str(e))

    if not rows:
        raise HTTPException(status_code=400, detail="无对齐位点,无法跑 MK 测试")

    result = mk_compute(rows, speciesA, speciesB, query_gene, target_gene)

    return {
        "species_a": speciesA,
        "species_b": speciesB,
        "query_gene": query_gene,
        "target_gene": target_gene,
        "results": [result],
        "warnings": warnings,
    }
