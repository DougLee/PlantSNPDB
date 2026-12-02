"""MMseqs2 同源查询 (Gitee IJWZBJ)。

同步 API：取 query_species 的 gene 蛋白序列，用 MMseqs2 在预建的
target_species 数据库中搜索同源基因，返回 6 列结果（≤5 行）。

预建 db 路径：{MMSEQS_DB_DIR}/{target_species}_db（DB 由部署侧预先建好，
本服务只做 search）。灵敏度/覆盖度/同一性可由调用方覆盖（其余固定）。
"""
import os
import shutil
import subprocess
import tempfile

from ..config import MMSEQS_DB_DIR
from . import fasta

# 默认 search 参数(科研用户可在范围内调 sensitivity/coverage/min_seq_id;
# cov-mode/max-seqs/threads 固定,用户不感知)
# coverage 默认 0.6(原 0.7):2026-11-18 发现跨科物种对(如 cotton vs Malus)
# 真实同源常落在 qcov 0.65~0.7 区间被卡掉,降到 0.6 可召回;S1 高级参数仍可调严。
DEFAULT_SENSITIVITY = 6.5
DEFAULT_COVERAGE = 0.6
DEFAULT_MIN_SEQ_ID = 0.3

# 可调参数范围(超范围 ValueError)
SENSITIVITY_RANGE = (1.0, 7.5)
COVERAGE_RANGE = (0.5, 1.0)
MIN_SEQ_ID_RANGE = (0.0, 1.0)

# convertalis 输出列：query, target, evalue, pident, alnlen, qcov
_FORMAT = "query,target,evalue,pident,alnlen,qcov"


def _run(cmd: list[str], **kw) -> subprocess.CompletedProcess:
    """跑子进程；强制参数数组（禁 shell=True），统一捕获输出。"""
    return subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                          text=True, **kw)


# 蛋白氨基酸字符(标准 20 + 歧义 B/Z/J/U/O + X 任意 + * stop + - gap)
_PROTEIN_CHARS = set("ACDEFGHIKLMNPQRSTVWYBXZJUO*X-")
_DNA_CHARS = set("ATGCN")


def parse_query_sequence(raw: str) -> tuple[str, str]:
    """解析 + 校验用户输入的蛋白序列 → (seq, query_name)。

    - FASTA(> 开头)取 header + 序列;纯序列直接用
    - 去换行/空格,大写
    - 蛋白氨基酸校验(全 ATGCN 报错提示 DNA);非法字符报错
    - ≤10000 aa;单序列(多 > 取第一段)
    - query 名:FASTA header / 纯序列前 15 aa
    """
    lines = [l.strip() for l in raw.strip().splitlines() if l.strip()]
    if not lines:
        raise ValueError("序列为空")
    seq_lines = lines
    query_name = ""
    if lines[0].startswith(">"):
        query_name = lines[0][1:].strip()[:50]
        seq_lines = lines[1:]
        for i, l in enumerate(seq_lines):
            if l.startswith(">"):
                seq_lines = seq_lines[:i]  # 单序列:截到下一个 >
                break
    seq = "".join(seq_lines).replace(" ", "").upper()
    if not seq:
        raise ValueError("序列为空(只有 header?)")
    chars = set(seq)
    if chars <= _DNA_CHARS:
        raise ValueError("输入疑似 DNA 核酸序列,请输入蛋白(氨基酸)序列")
    illegal = chars - _PROTEIN_CHARS
    if illegal:
        raise ValueError(f"含非法字符(非蛋白氨基酸): {''.join(sorted(illegal))[:20]}")
    if len(seq) > 10000:
        raise ValueError(f"序列过长({len(seq)} aa),上限 10000")
    if not query_name:
        query_name = seq[:15]
    return seq, query_name


def mmseqs_ortholog(
    query_species: str,
    gene: str,
    target_species: str,
    query_sequence: str | None = None,
    sensitivity: float | None = None,
    coverage: float | None = None,
    min_seq_id: float | None = None,
) -> list[dict]:
    """在 target_species 的预建 db 中搜索 gene（取自 query_species 蛋白组）的同源。

    sensitivity/coverage/min_seq_id 为 None 时用默认；非 None 时校验范围。

    Returns: list[dict]，每行 {query, target, evalue, pident, alnlen, qcov}，
    按 evalue 升序，≤5 行。

    Raises:
        ValueError: 基因/蛋白序列不存在、target 无预建 db、或参数超范围。
        RuntimeError: mmseqs 二进制缺失或子进程失败。
    """
    # 参数覆盖 + 范围校验
    s = DEFAULT_SENSITIVITY if sensitivity is None else float(sensitivity)
    c = DEFAULT_COVERAGE if coverage is None else float(coverage)
    m = DEFAULT_MIN_SEQ_ID if min_seq_id is None else float(min_seq_id)
    if not (SENSITIVITY_RANGE[0] <= s <= SENSITIVITY_RANGE[1]):
        raise ValueError(f"sensitivity 超范围 {SENSITIVITY_RANGE}: {s}")
    if not (COVERAGE_RANGE[0] <= c <= COVERAGE_RANGE[1]):
        raise ValueError(f"coverage 超范围 {COVERAGE_RANGE}: {c}")
    if not (MIN_SEQ_ID_RANGE[0] <= m <= MIN_SEQ_ID_RANGE[1]):
        raise ValueError(f"min_seq_id 超范围 {MIN_SEQ_ID_RANGE}: {m}")

    search_args = [
        "-s", f"{s}",
        "-c", f"{c}",
        "--cov-mode", "2",
        "--min-seq-id", f"{m}",
        "--max-seqs", "5",
        "--threads", "8",
    ]

    # 1) 取 query 蛋白序列:序列模式用用户输入(解析校验),否则库内 pep
    if query_sequence:
        seq, query_name = parse_query_sequence(query_sequence)
    else:
        seq = fasta.get_sequence(query_species, "pep", gene)
        if not seq:
            raise ValueError(
                f"蛋白序列不存在：species={query_species} gene={gene}"
            )
        query_name = gene

    # 2) target 预建 db 路径校验
    target_db = os.path.join(MMSEQS_DB_DIR, f"{target_species}_db")
    if not os.path.exists(target_db):
        raise ValueError(
            f"目标物种无预建 MMseqs2 数据库：{target_db}"
        )

    # mmseqs 二进制可用性
    if shutil.which("mmseqs") is None:
        raise RuntimeError("mmseqs 二进制未找到（PATH 中无 mmseqs）")

    tmpdir = tempfile.mkdtemp(prefix="mmseqs_orth_")
    try:
        query_fa = os.path.join(tmpdir, "query.fa")
        query_db = os.path.join(tmpdir, "query_db")
        result_db = os.path.join(tmpdir, "result_db")
        out_tsv = os.path.join(tmpdir, "result.tsv")

        with open(query_fa, "w") as f:
            f.write(f">{query_name}\n{seq}\n")

        # createdb：query.fa → query_db
        p = _run(["mmseqs", "createdb", query_fa, query_db])
        if p.returncode != 0:
            raise RuntimeError(f"mmseqs createdb 失败：{p.stderr.strip()}")

        # search：query_db vs target_db
        p = _run(["mmseqs", "search", query_db, target_db, result_db,
                  tmpdir, *search_args])
        if p.returncode != 0:
            raise RuntimeError(f"mmseqs search 失败：{p.stderr.strip()}")

        # convertalis：6 列 tsv
        p = _run(["mmseqs", "convertalis", query_db, target_db, result_db,
                  out_tsv, "--format-output", _FORMAT])
        if p.returncode != 0:
            raise RuntimeError(f"mmseqs convertalis 失败：{p.stderr.strip()}")

        # 3) 解析 6 列 tsv
        results: list[dict] = []
        if os.path.exists(out_tsv):
            with open(out_tsv) as f:
                for line in f:
                    line = line.rstrip("\n")
                    if not line:
                        continue
                    cols = line.split("\t")
                    if len(cols) < 6:
                        continue
                    results.append({
                        "query": cols[0],
                        "target": cols[1],
                        "evalue": float(cols[2]),
                        "pident": float(cols[3]),
                        "alnlen": float(cols[4]),
                        "qcov": float(cols[5]),
                    })

        # evalue 升序（已在 max-seqs 限制内）
        results.sort(key=lambda r: r["evalue"])
        return results
    finally:
        shutil.rmtree(tmpdir, ignore_errors=True)
