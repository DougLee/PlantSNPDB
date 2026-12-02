# 9 个新物种 CDS/PeP 提取处理文档

> 记录 2026-07-22 对 16 个新物种中 9 个的 CDS/PeP 提取（流水线阶段 0）。记录了提取结果、质量限制及输入格式的处理方法。

参见[新物种导入清单](new-species-sop.md)中的目录及依赖设置。`PROJECT_DIR` 表示项目根目录。

## 背景

PlantSNPDB 的 16 个新物种源数据在 `$SRC_BASE/{sp}/`，需提取 CDS/PeP（阶段 0）+ 建 MMseqs2 库（阶段 1）才能进入跨物种比对流水线。最初一批试跑 **0 成功**，根因是 genome 与 gff 的染色体 ID 体系不匹配。本文档记录这批数据的处理方法、质量问题与复现步骤。

**注意**：这批新物种目前都**只在 geno_data 有数据 + 建了库，还没登记到 species 表**（阶段 6），所以 `/api/species` 前端看不到。登记入库是后续单独步骤。

## 数据源与工具

| 项 | 路径 / 环境 |
|---|---|
| 源数据 | `$SRC_BASE/{sp}/{fa/,gff/}` |
| 产物落盘 | `$DATA_DIR/{sp}/{sp}.fa/.gff/_cds.fa/_pep.fa`（下划线命名，对齐 `run_all_v2.sh` 50 物种） |
| MMseqs2 库 | `$WORK_DIR/mmseqs2_db/{sp}_db` |
| 脚本 | `scripts/extract_cds_pep.sh`（gffread 路径）、`scripts/202606/run_all_v2.sh`（建库 + 比对驱动） |

## 两条提取路径

### 路径 A：gffread（`extract_cds_pep.sh`，默认）
适合 genome/gff 同源、格式规范的物种。脚本内做了 3 层加固：
1. **genome header 归一化**：去 NCBI 前缀 `lcl|`/`gi|N|`/`gi|`/`ref|`/物种前缀（`moso_draft_`）
2. **gff scaffold 过滤**：只保留 genome 里有的 chr，丢 unplaced scaffold（否则 gffread 找不到序列 fatal）
3. **gff 清错误行**：过滤 `end<start` 的行（gffread fatal）

### 路径 B：AGAT（gffread 挂掉时的兜底）
gffread 段错误 / gtf 太脏时改用：
```
agat_sp_extract_sequences.pl -g gff -f genome.fa -t cds -o cds.fa   # AGAT
seqkit translate cds.fa > pep.fa                                     # seqkit
```
⚠️ AGAT **`-g` 是 gff、`-f` 是 genome**（和 gffread 相反）。AGAT 的 `-p` 翻译常输出 0，改用 `seqkit translate`。

## 9 物种处理结果

| 物种 | cds | pep | 方法 / 关键修复 |
|---|---|---|---|
| Beta_vulgaris | 28045 | 28044 | gffread + scaffold 过滤（BeetSet gff 含 unplaced scaffold）|
| Chenopodium_quinoa | 54686 | 54686 | gffread + 去 `lcl\|`（genome 是 `lcl\|Contig0`，gff 是 `Contig0`）|
| Coffea_arabica | 37937 | 37937 | gffread + 去 `gi\|`（genome `gi\|1`，gff `1`）。**数据实为 canephora，物种标签错** |
| Eriobotrya_japonica | 20839 | 20839 | gffread 原生通过 |
| Glycyrrhiza_uralensis | 10693 | 6262 | **AGAT + 换 clean gff**（见下）。pep 少是 seqkit 过滤了不完整 ORF |
| Linum_usitatissimum | 52272 | 52272 | **AGAT**（gffread 因 gtf feature=`5'-UTR`+字段空格 fatal）|
| Panicum_virgatum | 84836 | 84836 | cds/pep 7月21日已提；**genome 从 `.tar` 解包**（内是 `.fna.gz`）|
| Phyllostachys_edulis | 49085 | 49085 | gffread + 去 `moso_draft_`（genome `moso_draft_hic_scaffold_1`，gff `hic_scaffold_1`）|
| Spirodela_polyrhiza | 20528 | 20528 | **AGAT**（gffread 段错误 core dumped）|

**Glycyrrhiza 特殊**：该物种有多个 gff 版本（`Glur_r1.01_HC`/`_chr_only`/`_clean`/`_fixed`）。原始 `Glur_r1.01_HC.gff3` 的 chr 是 `Glur_chr1`，和 genome 的 `CM051125.1`（NCBI accession）不匹配；**`Glur_r1.01_HC_clean.gff3` 的 chr 是 CM accession**，匹配 genome。`extract_cds_pep.sh` 的 `get_gff` 取第一个 .gff3 可能选错版本，需核对 chr 匹配后指定 clean 版。

## 脚本行为

### `scripts/extract_cds_pep.sh`
- 加多物种位置参数：`bash "$PROJECT_DIR/scripts/extract_cds_pep.sh" 物种1 物种2 ...`（不传 = 原 16 物种全量）
- **genome header 归一化**：`sed -i 's/^>lcl[|]/>/; s/^>gi|[0-9]*[|]/>/; ...'`
- **gff scaffold 过滤**：用 genome chr 集合过滤 gff 第 1 列
- **gff 清 `end<start` 错误行**
- 修 integer bug：`grep -c ... || echo 0` → `grep -c ... ; x=${x:-0}`（前者在 0 匹配时 exit 1 + echo 0 双 0，`[ -eq ]` 报错走 else 误判成功）
- `get_genome` 增加非 gz `.fa/.fna/.fasta` 支持
- `get_gff` gz 优先 / 非 gz 直接 cp（避免 zcat 报 `not in gzip format`）

### `scripts/202606/run_all_v2.sh`
- 加 `--build-only` 标志：只跑 `build_mmseqs2_dbs`（clean_pep + mmseqs createdb），跳过比对
- 加多物种位置参数（覆盖 SPECIES）
- `--build-only` 强制删旧库重建（绕过幂等 skip，旧库可能基于不完整 pep）

## 踩过的坑（教训）

1. **GNU sed 的 `|` 是"或"**：`s/^>lcl|/>/` 会把 `>lcl|Sp7498_chr1` 改成 `>|Sp7498_chr1`（残留 `|`），导致 genome/gff 不匹配、AGAT 提到空壳 cds。**必须用字符类 `[|]`**：`s/^>lcl[|]/>/`。
2. **gffread 段错误**（Spirodela）：gffread 程序 bug 被数据触发，非脚本层能修，换 AGAT。
3. **gtf 脏格式**（Linum）：feature type `5'-UTR` 含单引号 + 字段空格，gffread 解析 fatal，AGAT 宽容通过。
4. **AGAT `-p` 翻译常输出 0**：改用 `seqkit translate`从 cds 翻译 pep。
5. **多个 gff 版本**（Glycyrrhiza）：同目录多个 .gff3，`get_gff` 取第一个可能选错，要核对 chr 匹配选对版本。
6. **`.tar` 里是 `.fna.gz`**（Panicum）：解包后还要 zcat，不是直接的 `.fa`。
7. **`grep -c || echo 0` 双 0 bug**：0 匹配时 grep exit 1 + echo 0 → `"0\n0"`，整数比较报错走 else，cds=0 被误判成功并 cp 空文件。用 `${x:-0}` 代替。
8. **VCF 异常巨大**（Panicum 877G）：正常 VCF 几十 G，877G 极不合理（疑损坏/未过滤），zcat 查 header 都超时，阶段 3 Pi 前要专门排查。

## 复现命令

```bash
# 路径 A：gffread（同源 + 格式规范的物种）
cd "$PROJECT_DIR/scripts/202606"
bash "$PROJECT_DIR/scripts/extract_cds_pep.sh" Beta_vulgaris Chenopodium_quinoa Coffea_arabica Eriobotrya_japonica Phyllostachys_edulis
bash run_all_v2.sh --build-only Beta_vulgaris Chenopodium_quinoa Coffea_arabica Eriobotrya_japonica Phyllostachys_edulis

# 路径 B：AGAT（gffread 挂的：Spirodela/Linum/Glycyrrhiza）
sp=Spirodela_polyrhiza; d=$DATA_DIR/$sp
# genome 解压 + 归一化(按需去前缀,用 [|])
zcat <源fa.gz> | sed 's/^>lcl[|]/>/' > $d/$sp.fa
zcat <源gff.gz> > $d/$sp.gff
agat_sp_extract_sequences.pl -g $d/$sp.gff -f $d/$sp.fa -t cds -o $d/${sp}_cds.fa
seqkit translate $d/${sp}_cds.fa > $d/${sp}_pep.fa
bash run_all_v2.sh --build-only $sp
```

## 遗留问题

- **Panicum_virgatum VCF 877G 异常**：cds/pep/库/genome 都就绪，但 VCF 极大（zcat 查 header 超时），阶段 3 Pi 前必须排查（损坏？未过滤？该重新拿）。
- **9 物种均未入 species 表**：前端看不到，需阶段 6 手动 INSERT + 清 `/api/species` 缓存。
- **Coffea_arabica 数据实为 canephora**：目录标签和实际数据不符，入库时物种信息要核对。
