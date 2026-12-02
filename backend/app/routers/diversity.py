"""核苷酸多样性 (Pi) 端点 (Gitee IJXK8Q)。

GET /api/diversity?speciesA&speciesB&query_gene&target_gene —— 公开、同步、不走 Celery。
复用 align_orthologs 拿 20 列位点表,对每物种基因区间实时算 vcftools --site-pi,
回填 {species}_pi 两列 → 22 列结果。
"""
from fastapi import APIRouter, HTTPException

from ..infra.diversity import diversity_with_pi

router = APIRouter(prefix="/api/diversity", tags=["diversity"])


@router.get("")
def diversity(speciesA: str, speciesB: str, query_gene: str, target_gene: str):
    try:
        results, warnings = diversity_with_pi(speciesA, speciesB, query_gene, target_gene)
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
        "warnings": warnings,
    }
