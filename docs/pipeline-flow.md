# 批量同源基因比对与坐标对齐流程

## 总览

```
run_all_pairs.sh (调度器，12路并行)
  └─> run_pipeline_fast.py (单对物种的主流程)
        └─> topos_algn_fast.py (坐标对齐子步骤)
```

---

## 流程图

```
┌─────────────────────────────────────────────────────────┐
│                    run_all_pairs.sh                      │
│                     调度层 (12 并行)                      │
│                                                          │
│  53 物种 → C(53,2) = 1378 对                             │
│  ┌──────────┐                                           │
│  │ clean_pep│ 过滤蛋白序列中含 . 或 - 的条目              │
│  └────┬─────┘                                           │
│       │  跳过已有 result.tsv 的对                        │
│       ▼                                                  │
│  ┌──────────────────────────────────────┐               │
│  │  acquire_slot (信号量控制并发 ≤ 12)   │               │
│  └──────────────┬───────────────────────┘               │
│                 │  对每对物种启动子进程                    │
│                 ▼                                        │
│  ┌──────────────────────────────────────┐               │
│  │      run_pipeline_fast.py            │               │
│  │          (见下方详细流程)              │               │
│  └──────────────────────────────────────┘               │
│                 │                                        │
│       release_slot                                       │
│                 │                                        │
│                 ▼                                        │
│         wait 所有任务完成                                 │
│         输出失败列表 failed.txt                           │
└─────────────────────────────────────────────────────────┘
```

### 单对物种详细流程

```
物种A (例: cotton)                物种B (例: Vitis_vinifera)
    │                                 │
    │  genome.fa, gff, pep.fa, cds.fa │
    ▼                                 ▼
┌─────────────────────────────────────────────────────────────┐
│  Step 1: GFF 清洗                                           │
│  去空行、过滤列数不足的行                                      │
│  → outdir/cleaned_gff/*.gff                                 │
└──────────────────────────┬──────────────────────────────────┘
                           ▼
┌─────────────────────────────────────────────────────────────┐
│  Step 2: Pickle 缓存                                        │
│  CDS + genome 序列序列化为 pickle，加速后续读取                 │
│  缓存在源文件旁 (共享复用)，同时软链接到 outdir                  │
│  → {source}/*.fa.pickle  (缓存)                              │
│  → outdir/{species}.*.pickle (软链接)                        │
└──────────────────────────┬──────────────────────────────────┘
                           ▼
┌─────────────────────────────────────────────────────────────┐
│  Step 3: BLASTp 同源比对 (14 线程)                           │
│  蛋白序列双向比对，找同源基因对                                 │
│  → outdir/gene.relation.txt  (基因A \t 基因B)               │
└──────────────────────────┬──────────────────────────────────┘
                           ▼
┌─────────────────────────────────────────────────────────────┐
│  Step 4: MUSCLE 多序列比对 (24 并行)                         │
│  toseq_table_fast.sh:                                       │
│    gene.relation.txt 拆成 24 份                               │
│    每份用 seqkit 提取序列 + muscle -align 比对                 │
│    合并结果                                                   │
│  → outdir/seq.table_aligned.tsv                             │
│    (基因A \t 序列A \t 基因B \t 序列B, 含 gap 对齐)            │
└──────────────────────────┬──────────────────────────────────┘
                           ▼
┌─────────────────────────────────────────────────────────────┐
│  Step 5: 坐标对齐 (topos_algn_fast.py)                      │
│                                                             │
│  5a. 加载 pickle (CDS序列 + genome序列)                      │
│  5b. 解析 GFF → strand / chromosome / CDS外显子坐标          │
│  5c. 读取 aligned.tsv → 逐位点展开                          │
│  5d. 提取 CDS 密码子 (3碱基/位点)                            │
│  5e. 计算 4D 简并位点 (4-fold degenerate)                   │
│  5f. 所有位点 3x 展开 (密码子 → 3个碱基位置)                  │
│  5g. CDS位置 → 基因组物理位置                                 │
│      外显子前缀和 + 二分查找 → 定位 exon → 计算偏移            │
│  5h. 从 genome 序列提取物理碱基                               │
│                                                             │
│  → outdir/result.tsv (最终结果)                              │
└─────────────────────────────────────────────────────────────┘
```

---

## 各脚本详细说明

### 1. `run_all_pairs.sh` — 调度层

- **输入:** 53 个物种列表
- **预处理:** `clean_pep` 用 awk 过滤蛋白序列中含 `.` 或 `-` 的条目
- **跳过逻辑:** 已有 `result.tsv` 的对自动跳过
- **并发控制:** 基于 `.semaphore/slot.*` 文件的简易信号量
- **产出:** `run_all.log`（主日志）、`logs/{A}_vs_{B}.log`（每对日志）、`failed.txt`（失败列表）

### 2. `run_pipeline_fast.py` — 单对主流程

| 步骤 | 做什么 | 工具 | 产出 |
|------|--------|------|------|
| GFF 清洗 | 去空行、过滤不合法行 | Python | `outdir/cleaned_gff/*.gff` |
| Pickle 缓存 | CDS/genome 序列序列化 | Bio.SeqIO | `*.fa.pickle`（源目录） |
| BLASTp | 14线程蛋白比对找同源对 | blastp | `outdir/gene.relation.txt` |
| MUSCLE 比对 | 24并行拆分，逐对序列比对 | muscle + seqkit | `outdir/seq.table_aligned.tsv` |
| Pickle 软链接 | 链接到 outdir 供 topos 查找 | os.symlink | `outdir/{species}.*.pickle` |
| 坐标对齐 | 调用 topos_algn_fast.py | 子进程 | `outdir/result.tsv` |

### 3. `topos_algn_fast.py` — 坐标对齐

- **输入:** aligned.tsv、两个 cleaned GFF、物种名、outdir
- **4D 简并位点:** 通过密码子表判断第3位是否为 4-fold degenerate
- **坐标映射:** CDS 位置 → 外显子偏移 → 基因组物理位置（支持正负链）
- **输出:** `result.tsv`

### result.tsv 字段说明

每行一个碱基位点，两个物种各包含以下字段：

| 字段 | 含义 |
|------|------|
| `{species}_gene` | 基因名 |
| `{species}_chr` | 染色体 |
| `{species}_aa_pos` | 氨基酸位置 |
| `{species}_aa_base` | 氨基酸碱基 |
| `{species}_pos_oncds` | CDS 上的位置 |
| `{species}_cds_base` | CDS 上的碱基 |
| `{species}_strand` | 正负链 |
| `{species}_chr_pos` | 基因组物理坐标 |
| `{species}_chr_base` | 基因组物理碱基 |
| `{species}_4d` | 4D 简并位点标记 |

---

## 文件路径约定

```
$WORK_DIR/
├── run_all_pairs.sh          # 调度脚本
├── run_pipeline_fast.py      # 单对主流程
├── topos_algn_fast.py        # 坐标对齐
├── toseq_table_fast.sh       # MUSCLE 并行比对
├── run_all.log               # 主日志
├── failed.txt                # 失败列表
├── cleaned_pep/              # 清洗后的蛋白序列
│   └── {species}_pep.fa
├── logs/                     # 每对物种的日志
│   └── {A}_vs_{B}.log
├── .semaphore/               # 并发控制信号量
│   └── slot.*
└── output/                   # 结果目录
    └── {A}_vs_{B}/
        ├── cleaned_gff/       # 清洗后的 GFF
        ├── *.pickle           # pickle 软链接
        ├── gene.relation.txt  # BLAST 同源对
        ├── seq.table_aligned.tsv  # MUSCLE 比对结果
        └── result.tsv         # 最终结果
```

源数据位于 `$DATA_DIR/{species}/`，包含 genome.fa、gff、pep.fa、cds.fa。
