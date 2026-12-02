"""上传中间结果 tsv 校验(Slice3).

目前只校验 Pi 表(result_with_pi.tsv):24 列、纯文本、≤50MB、非二进制。
后续 stage2/3 上传格式若有差异可扩展格式参数。
"""
import os

MAX_SIZE = 50 * 1024 * 1024  # 50MB

# batch_mk_test.py 接受 ≥22 列(result.tsv 20 + 2 pi);真实文件可能是 22 或 24,
# 这里按 batch 的下限校验,避免误拒。
PI_TABLE_MIN_COLS = 22


def validate_pi_table(path: str) -> tuple[bool, str]:
    """校验上传的 Pi 表。返回 (ok, error_message)。"""
    size = os.path.getsize(path)
    if size == 0:
        return False, "Empty file"
    if size > MAX_SIZE:
        return False, f"File too large: {size / 1e6:.1f}MB > 50MB"

    with open(path, "rb") as f:
        if b"\x00" in f.read(2048):
            return False, "Binary file not allowed"

    with open(path, "r", encoding="utf-8", errors="replace") as f:
        header = f.readline()
        if not header:
            return False, "Missing header line"
        for i, line in enumerate(f, start=2):
            if i > 5:
                break  # 只抽样前 5 行
            line = line.rstrip("\n\r")
            if not line:
                continue
            parts = line.split("\t")
            if len(parts) < PI_TABLE_MIN_COLS:
                return False, f"Line {i}: expected ≥{PI_TABLE_MIN_COLS} tab columns, got {len(parts)}"
    return True, ""
