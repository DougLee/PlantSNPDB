"""序列比对端点 (Gitee IJX3XV)。

GET /api/alignment?speciesA&speciesB&query_gene&target_gene —— 公开、同步、不走 Celery。
query_gene/target_gene 由前端从 ortholog 最佳对选出后直接传入;
后端只跑 Bio.Align 比对 + 坐标映射 → 20 列结果 (不再内部跑 MMseqs2)。
"""
from fastapi import APIRouter, HTTPException

from ..infra.alignment import align_orthologs

router = APIRouter(prefix="/api/alignment", tags=["alignment"])


@router.get("")
def alignment(speciesA: str, speciesB: str, query_gene: str, target_gene: str):
    try:
        results = align_orthologs(speciesA, speciesB, query_gene, target_gene)
    except ValueError as e:
        # 无 gff/genome / 脚本缺失 → 400
        raise HTTPException(status_code=400, detail=str(e))
    except RuntimeError as e:
        # 脚本崩溃 / 子进程失败 → 400
        raise HTTPException(status_code=400, detail=str(e))

    return {
        "species_a": speciesA,
        "species_b": speciesB,
        "query_gene": query_gene,
        "target_gene": target_gene,
        "results": results,
        "count": len(results),
    }
