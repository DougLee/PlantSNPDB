# 新物种增量处理流程

本流程使用公开仓库内的脚本。先按[新物种导入清单](new-species-sop.md)设置 `DATA_DIR`、`WORK_DIR`、`OUTPUT_DIR` 和 `SRC_BASE`。以下命令中，`PROJECT_DIR` 为项目根目录的绝对路径。

## Stage 0：提取 CDS / PEP

**目标**：从 genome + gff 提取 CDS 和蛋白序列。详细方法见 [`new-species-cds-pep.md`](./new-species-cds-pep.md)（含 9 物种实例 + 各种 genome/gff 不匹配的修法）。

**命令**（gffread 路径，规范物种）：

```bash
cd "$PROJECT_DIR/scripts/202606"
bash "$PROJECT_DIR/scripts/extract_cds_pep.sh" 新物种名
```

**验证（必须做）**：

```bash
sp=新物种名
echo "cds=$(grep -c '>' $DATA_DIR/$sp/${sp}_cds.fa)"
echo "pep=$(grep -c '>' $DATA_DIR/$sp/${sp}_pep.fa)"
```

- **cds 和 pep 数应接近相等**（每个 CDS 翻译一个 PEP）。pep/cds < 70% 说明提取有问题。
- cds=0 → genome 和 gff 的染色体 ID 不匹配，看 [`new-species-cds-pep.md`](./new-species-cds-pep.md) 的修法。

**最大的坑：genome 和 gff 必须是同一个组装版本**。

- 反例（本次 Glycyrrhiza）：genome 是 NCBI 染色体级组装（CM051130.1 = 23.4M），gff 是另一个草图组装的注释（坐标到 52.3M），两者差 2 倍 → gffread 翻译时坐标越界，pep 只提到 19%。
- 排查：对比 genome `.fai` 里某染色体的长度 vs gff 里该染色体的最大坐标，对不上就是版本不一致 → 换匹配的 genome 或 gff。

---

## Stage 1：建 MMseqs2 库

**命令**：

```bash
cd "$PROJECT_DIR/scripts/202606"
bash run_all_v2.sh --build-only 新物种名
```

**验证（库完整性，必须做）**：

```bash
sp=新物种名
src=$(grep -c '^>' $WORK_DIR/cleaned_pep/${sp}_pep.fa)
db=$(wc -l < $WORK_DIR/mmseqs2_db/${sp}_db.lookup)
echo "src=$src db=$db"
```

- **db 行数应 ≥ src 的 95%**。差太多 = 残缺库（见坑）。
- 脚本已自带校验（`build_mmseqs2_dbs` 会查 lookup ≥ src 95%，不达标自动重建），但建议手动复核。

**坑：残缺库**（本次 cotton 的惨痛教训）。

- cotton 库曾经只建了 3369/84102 序列（4%），因为早期 createdb 中断留下的残缺库 + dbtype 文件存在被当"已建好"跳过。
- 结果：cotton 和所有物种的 mmseqs2 搜不到同源 → 全部空跑（result.tsv 不生成）。
- 现在 `run_all_v2.sh` 的 `build_mmseqs2_dbs` 已加 lookup 校验，残缺库会自动重建。但若发现某物种 vs 所有人都"0 同源"，第一个怀疑就是它的库残缺，用上面的验证命令查 lookup 行数。

---

## Stage 2：同源比对 + 坐标对齐（最耗时、坑最多）

**目标**：对新物种跑它和所有已上线物种的两两比对，产出 `result.tsv`。

**命令**（推荐方式：用 `NEW_SPECIES` 只跑新物种相关对，跳过旧-旧）：

```bash
cd "$PROJECT_DIR/scripts/202606"
NEW_SPECIES='新物种1 新物种2' PARALLEL=6 nohup bash run_all_v2.sh > run_new.log 2>&1 &
echo $!  # 记下 PID
```

**关键参数**（环境变量）：
| 变量 | 作用 | 建议 |
|---|---|---|
| `NEW_SPECIES` | 空格分隔，只跑涉及这些物种的对（跳过旧-旧，因主库已有）| 新物种名列表 |
| `SKIP_SPECIES` | 跳过涉及这些物种的对（数据待修）| 默认 `Glycyrrhiza_uralensis` |
| `PARALLEL` | 同时跑几对 | **6**（cotton 等大基因组物种 IO 重，别超 8，否则磁盘 IO 雪崩连 SSH 都卡死）|
| `MMSEQS_THREADS` | 每对 mmseqs2 线程 | 16 |
| `TOPOS_WORKERS` | 每对 topos 对齐 worker | 12 |
| `DRY_RUN` | =1 只统计待跑对数不实际跑 | 先跑一次看对数 |

**先 dry-run 看要跑多少对**：

```bash
DRY_RUN=1 NEW_SPECIES='新物种1' bash run_all_v2.sh 2>&1 | grep 过滤后
```

**验证**：

```bash
# 该新物种完成了多少对(应有 ~已上线物种数 个)
find $DATA_DIR/comparisons -maxdepth 2 -name result.tsv | grep -c 新物种名
# 抽查一对的 result.tsv 有没有内容 + 同源数
tail -2 $DATA_DIR/comparisons/新物种_vs_Xxx/result.tsv
grep 同源 $WORK_DIR/logs/新物种_vs_Xxx.log
# 看失败列表
cat $WORK_DIR/failed.txt
```

**进度监控**（nohup 的 stdout 有缓冲，`grep '[OK]'` 会延迟，用 result.tsv 数才准）：

```bash
find $DATA_DIR/comparisons -maxdepth 2 -name result.tsv -newermt "启动日期 时:分" | wc -l
```

### Stage 2 的坑（全部踩过，逐条记）

1. **slot 残留卡死**：`WORK/.semaphore/slot.*` 是并发信号量文件。如果上次 batch 异常退出没清理，残留 slot ≥ PARALLEL → `acquire_slot` 一直 sleep，run_all 空转不跑任何对（看起来 proc 在但 python=0）。**修法**：`rm -f WORK/.semaphore/slot.*`。脚本已加启动时自动清理。
2. **空跑误报 OK**：topos 输出空（同源为 0，如库残缺）时不生成 result.tsv，但旧版 run_pair 照样打 `[OK]`。**已修**：现在 run_pair 会检查 result.tsv 存在且非空，空跑标 `[FAIL]` 写进 failed.txt。所以**看 failed.txt 而不是 log 的 [OK]**。
3. **磁盘 IO 雪崩**：PARALLEL 太高 + 多个大基因组物种对同时写 result.tsv（cotton 2.3G，单对 result.tsv 可达 4-7GB）→ 磁盘队列爆满 → load 飙到几百 → 连 SSH 都连不上（`Connection closed by port 22`）。**PARALLEL 保持 6，cotton 这种大物种单独低并发跑**。
4. **主库已有的旧-旧对不要重跑**：旧物种之间的比对早期已入主库 mk_results。用 `NEW_SPECIES` 过滤只跑新相关对，省大量时间（cotton vs 旧物种主库已有 606 万行，重跑要很久且无意义）。
5. **大物种对极慢**：cotton（2.3G genome）/ Saccharum / Panicum_virgatum 的对，单对 mmseqs+topos 可能 30-60 分钟，正常，别误判卡死（看 result.tsv 的 mtime 在不在涨）。

---

## Stage 3：Pi 计算

**前置**：每个物种要有 VCF（`$DATA_DIR/{sp}/vcf/{name}.vcf.gz`）。无 VCF 的物种（Brassica_rapa / Cucurbita_pepo / Secale_cereale）自动跳过。

**命令**：

```bash
cd "$PROJECT_DIR/scripts/202606"
nohup /usr/bin/python3 add_pi_batch_v2.py > pi_run.log 2>&1 &
```

脚本自动扫 `comparisons/`，找有 `result.tsv` 但没 `result_with_pi.tsv` 的对，三阶段处理（提位置 → vcftools 算 pi → awk 合并）。

**验证**：

```bash
ls $DATA_DIR/comparisons/新物种_vs_Xxx/result_with_pi.tsv
tail -1 pi_run.log  # "All done."
```

**坑：VCF 异常巨大**。Panicum_virgatum 的 VCF 曾 877G（正常几十 G），疑损坏/未过滤，zcat 查 header 都超时。Pi 前先 `du -sh $DATA_DIR/{sp}/vcf/` 看大小异常。

---

## MK 计算、入库与验证

运行 `bash "$PROJECT_DIR/scripts/202606/run_all_mk.sh"`，每个物种对输出 `mk_results_batch.tsv`。检查结果行数后，按[导入清单](new-species-sop.md)执行全表导入并登记物种。

批处理入口 `stage34_cn_pipeline.py` 支持自定义逐对入库。使用该入口时，`MK_IMPORTER` 必须指向用户提供的 Python 脚本，并依序接收 TSV 路径、物种 A、物种 B。仓库提供的 `import_mk_results.py` 用于整表重建，请按清单单独调用。
