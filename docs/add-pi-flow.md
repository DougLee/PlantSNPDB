# add_pi.py: 为 result.tsv 添加 Pi 值

## 背景

批量比对流水线（run_all_v2.sh）产出的 `result.tsv` 有 20 列（物种A 10列 + 物种B 10列）。下游 MKtester.py 需要 22 列（每个物种信息末尾加一列 Pi 值）。

## 完整流程

### Step 1: 从 result.tsv 提取位点

```bash
# 物种A: col 2(chr) + col 8(chr_pos) in awk (1-indexed)
awk -F'\t' 'NR>1{print $2"\t"$8}' result.tsv | sort -u > pos_A.txt

# 物种B: col 12(chr) + col 18(chr_pos)
awk -F'\t' 'NR>1{print $12"\t"$18}' result.tsv | sort -u > pos_B.txt
```

### Step 2: 用 vcftools 计算单位点 Pi

```bash
vcftools --gzvcf $DATA_DIR/<species>/vcf/<species>.vcf.gz \
         --site-pi --positions pos_A.txt --out pi_A
```

输出: `pi_A.sites.pi`（格式: CHROM  POS  PI）

### Step 3: 加载 Pi 并合并回 result.tsv

生成 22 列的 `result_with_pi.tsv`:

```
col 0-9 (物种A 10列) + pi_a (col 10) + col 10-19 (物种B 10列) + pi_b (col 21)
```

无匹配位点的 Pi 默认为 0.0。

## 脚本文件

| 文件 | 位置 | 说明 |
|------|------|------|
| `add_pi.py` | 本地 `scripts/202606/add_pi.py` | 单对处理器 |
| `run_add_pi.sh` | 本地 `scripts/202606/run_add_pi.sh` | 批量处理器 |

脚本路径: `scripts/202606/`

## VCF 文件结构

- 路径模式: `$DATA_DIR/<species>/vcf/<species>.vcf.gz`
- 50 个物种有单个压缩 VCF（正常）
- 3 个物种需跳过:
  - **Brassica_rapa**: 3 个拆分 VCF
  - **Cucurbita_pepo**: 0 个 VCF（缺失）
  - **Secale_cereale**: 0 个 VCF（缺失）
- 染色体命名已验证与 result.tsv 一致（如 Fragaria 用 Fvb1, Arabis_alpina 用纯数字）

## MKtester.py 输入格式

22 列，列索引如下:

| 列 | 内容 | result.tsv 来源 |
|---|------|----------------|
| 0 | gene_a | col 0 |
| 1 | chr_a | col 1 |
| 2 | posAA_a | col 2 |
| 3 | AA_a | col 3 |
| 4 | posNT_a | col 4 |
| 5 | NT_a | col 5 |
| 6 | strand_a | col 6 |
| 7 | coord_a | col 7 |
| 8 | NT_chr_a | col 8 |
| 9 | deg_a (4d) | col 9 |
| **10** | **pi_a** | **新增** |
| 11 | gene_b | col 10 |
| 12 | chr_b | col 11 |
| 13 | posAA_b | col 12 |
| 14 | AA_b | col 13 |
| 15 | posNT_b | col 14 |
| 16 | NT_b | col 15 |
| 17 | strand_b | col 16 |
| 18 | coord_b | col 17 |
| 19 | NT_chr_b | col 18 |
| 20 | deg_b (4d) | col 19 |
| **21** | **pi_b** | **新增** |

MKtester.py 路径: 本地微信文件目录，用法: `python MKtester.py <input_file> gene1 gene2`

## 测试结果

Fragaria_spp vs Arabis_alpina (2.2G result.tsv):

| 步骤 | 耗时 | 备注 |
|------|------|------|
| awk 提取位点 | ~3 min | sort -u 去重 |
| vcftools Fragaria (9.6M 位点) | ~8 min | |
| vcftools Arabis_alpina (10.9M 位点) | ~7 min | |
| 合并回 result.tsv | ~10 min | |
| **总计** | **~28 min** | |

产出: `result_with_pi.tsv` (2.4G, 22 列)

### 待验证

Pi 值分布——前几行都是 0.0，需确认非零 Pi 的比例:

```bash
awk -F'\t' 'NR>1 && $11>0' output/Fragaria_spp_vs_Arabis_alpina/result_with_pi.tsv | wc -l
awk -F'\t' 'NR>1 && $22>0' output/Fragaria_spp_vs_Arabis_alpina/result_with_pi.tsv | wc -l
wc -l output/Fragaria_spp_vs_Arabis_alpina/result_with_pi.tsv
```

## 下一步

1. 验证 Pi 分布是否合理
2. 批量处理所有已完成的对（`run_add_pi.sh`）
3. 添加 Pi 后运行 MKtester.py

## 已知问题

- pos_B.txt 会出现 `1\t-` 等无效行（chr_pos 为 `-`），vcftools 会忽略
- 大文件（cotton 对 15-32G）处理时间预估 30-60 分钟/对
- 服务器负载高时 SSH 响应慢，建议用 nohup 跑批处理
