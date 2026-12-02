"""同源查询端点 (Gitee IJWZBJ / IJY3SU)。

POST /api/ortholog —— Gene ID 模式 {speciesA, gene, speciesB} 或
                     序列模式 {query_sequence, speciesB}。秒级,不走 Celery。
GET /api/ortholog —— (过渡,兼容现有前端 Gene ID 模式;Slice2 前端全改 POST 后可移除)
"""
from typing import Optional

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from ..infra.mmseqs import mmseqs_ortholog

router = APIRouter(prefix="/api/ortholog", tags=["ortholog"])


class OrthologRequest(BaseModel):
    speciesA: Optional[str] = None
    gene: Optional[str] = None
    speciesB: str
    query_sequence: Optional[str] = None
    sensitivity: Optional[float] = None
    coverage: Optional[float] = None
    min_seq_id: Optional[float] = None


def _run_ortholog(speciesA, gene, speciesB, query_sequence, sensitivity, coverage, min_seq_id):
    try:
        results = mmseqs_ortholog(
            speciesA, gene, speciesB,
            query_sequence=query_sequence,
            sensitivity=sensitivity, coverage=coverage, min_seq_id=min_seq_id,
        )
    except ValueError as e:
        msg = str(e)
        if "蛋白序列不存在" in msg or "基因" in msg:
            raise HTTPException(status_code=404, detail=msg)
        raise HTTPException(status_code=400, detail=msg)
    except RuntimeError as e:
        raise HTTPException(status_code=400, detail=str(e))

    return {
        "species_a": speciesA,
        "gene": gene,
        "species_b": speciesB,
        "results": results,
        "count": len(results),
    }


@router.post("")
def ortholog_post(req: OrthologRequest):
    # 序列模式必须给 query_sequence;Gene ID 模式必须给 speciesA + gene
    if req.query_sequence:
        return _run_ortholog(None, None, req.speciesB, req.query_sequence,
                             req.sensitivity, req.coverage, req.min_seq_id)
    if not req.speciesA or not req.gene:
        raise HTTPException(status_code=400, detail="Gene ID 模式需提供 speciesA + gene;序列模式需提供 query_sequence")
    return _run_ortholog(req.speciesA, req.gene, req.speciesB, None,
                         req.sensitivity, req.coverage, req.min_seq_id)


@router.get("")
def ortholog(
    speciesA: str,
    gene: str,
    speciesB: str,
    sensitivity: float | None = None,
    coverage: float | None = None,
    min_seq_id: float | None = None,
):
    # 过渡:兼容现有前端(Slice2 全改 POST 后可移除)
    return _run_ortholog(speciesA, gene, speciesB, None, sensitivity, coverage, min_seq_id)
