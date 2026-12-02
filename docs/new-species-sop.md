# 新物种导入与比对清单

命令从项目根目录运行。把 `sp` 设为数据目录中使用的物种名。提取需要 gffread，比对需要 MMseqs2 及脚本列出的外部程序，Pi 计算需要 vcftools。先在当前 shell 激活装有相应程序的环境。

```bash
export PROJECT_DIR="$PWD"
sp=Beta_vulgaris
export DATA_DIR="$PWD/data"
export SRC_BASE="/path/to/source-assemblies"
export WORK_DIR="$PROJECT_DIR/.local/pipeline-work"
export OUTPUT_DIR="$DATA_DIR/comparisons"
export DB_PATH="$PWD/backend/plantsnpdb.sqlite"
```

| 阶段 | 操作 | 核对 |
| --- | --- | --- |
| 准备参考数据 | 按 `$SRC_BASE/物种名/` 放置同一组装的基因组和 GFF 注释 | 染色体名及 GFF 坐标范围与参考序列相符 |
| 提取 CDS 和蛋白 | `bash scripts/extract_cds_pep.sh "$sp"` | `$DATA_DIR/$sp/` 下有非空的 CDS 和蛋白 FASTA |
| 建搜索库 | `bash scripts/202606/run_all_v2.sh --build-only "$sp"` | 库条目数和清理后的蛋白序列条数相符 |
| 运行比对 | 将目标物种加入脚本物种表，再运行 `NEW_SPECIES="$sp" bash scripts/202606/run_all_v2.sh` | 每个成功的物种对产生含数据行的 `result.tsv` |
| 添加 Pi | `python3 scripts/202606/add_pi_batch_v2.py` | VCF 与所用组装匹配，各物种对产生 `result_with_pi.tsv` |
| 计算 MK | `bash scripts/202606/run_all_mk.sh` | 检查 `mk_results_batch.tsv` 的列名和数据行 |
| 登记物种 | `python3 backend/import_species.py --data-dir "$DATA_DIR" --db "$DB_PATH" --only "$sp"` | `species` 表中有对应的物种 ID |

`scripts/import_mk_results.py` 以整个输入目录重建 `mk_results` 表。准备含**全部待保留物种对**的结果目录和主库备份后，运行 `python3 scripts/import_mk_results.py "$DB_PATH" "$OUTPUT_DIR"`。如果部署已缓存物种列表，移走任务目录中的 `species_list_cache.json` 并重启 API 服务，通过 `/api/species`、物种详情页和比较页面核对导入结果。

[完整处理流程](new-species-pipeline.md) · [组装与注释适配案例](new-species-cds-pep.md)
