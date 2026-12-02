# Tools 算法与复现指南

[Tools 页面](../frontend/src/components/ToolsGrid.vue)提供六个入口。下表的命令行入口均支持 `--help`。后面的示例从仓库根目录执行，使用调用者自己的植物参考序列、注释和群体变异数据。

| 网页工具 | 命令行入口 | 网页实际使用的输入、方法与输出 |
| --- | --- | --- |
| Variations Map · `/tool/variation` | [variations.py](tools/variations.py) | 按物种和基因 ID 从 SQLite 取基因坐标、链方向与注释，网页和本脚本均向两端各扩展 3,000 bp（直接调用 API 而不传 padding 时为 1,000 bp），从 VCF 查询已有变异。输出区间、REF/ALT、VCF 提供的 AF，以及命中 CDS 时的序列偏移；可按位点关联样本基因型、地理记录，或按样本数最多的两类基因型比较表型。[查询入口](../backend/app/routers/snp.py) · [VCF 读取](../backend/app/infra/vcf.py) · [CDS 偏移](../backend/app/services/snp_service.py) |
| Ortholog Identification · `/tool/ortholog` | [ortholog.py](tools/ortholog.py) | 输入查询物种和基因 ID，或直接输入蛋白序列。MMseqs2 搜索目标物种的蛋白库，返回候选 ID、E 值、一致率、比对长度与查询覆盖率。默认灵敏度 6.5、查询覆盖率 0.6、最低一致率 0.3，`--max-seqs 5`。这里得到的是单向同源候选。[算法](../backend/app/infra/mmseqs.py) |
| Sequence Alignment · `/tool/alignment` | [alignment.py](tools/alignment.py) | 网页选取同源候选，用两端 GFF 与基因组重建 CDS，翻译蛋白后按全长做双序列比对，再将氨基酸位点映射回密码子及染色体坐标。输出 20 列，每行一个对齐的核苷酸位置。[在线调用](../backend/app/infra/alignment.py) · [比对和坐标换算](align_coords_from_blast.py) |
| Nucleotide Diversity · `/tool/diversity` | [diversity.py](tools/diversity.py) | 以同一基因对的 20 列对齐表为底表，分别从两个物种的群体 VCF 提取区间，用 `vcftools --site-pi` 算每个位点的 π，再按染色体和位置回填 A、B 两列，输出 22 列。[计算和回填](../backend/app/infra/diversity.py) · [页面汇总](../frontend/src/views/compare/NucleotideDiversity.vue) |
| MK and HKA test · `/tool/compare` | [mktest.py](tools/mktest.py) | 按 E 值升序、序列一致率降序选出一个最佳候选，将 22 列 π 表汇总为该基因对的 14 列 MK/MKA 结果。变异浏览器里的 Cross-Species Comparison 单独读取 SQLite 中已导入的同方向比较，可返回多个候选。[实时算法](../backend/app/infra/mktest.py) · [页面选择逻辑](../frontend/src/views/compare/MkMkaTest.vue) · [预计算查询](../backend/app/services/compare_service.py) |
| JBrowse Web · `/jbrowse` | [jbrowse.py](tools/jbrowse.py) | 从物种清单和静态配置生成组装及轨道，通过索引按区间读取 FASTA 和 VCF。动态参考轨道需要 FASTA 与 `.fai`；有样本及 VCF 文件的物种使用清单中的第一份 VCF 和 `.csi` 建变异轨道。页面显示输入数据内已有的序列与变异。[配置生成逻辑](../frontend/src/views/JBrowse.vue) · [内置轨道](../frontend/public/jbrowse/config.json) |

## 单基因命令行示例

在项目根目录激活 Python 3.11 环境，运行 `python -m pip install -r requirements.txt`。六个脚本直接写 JSON 到标准输出，可以用 `> result.json` 保存。分析命令直接读取本地数据，无需启动 FastAPI、Redis 或 Celery。JBrowse 配置由浏览器通过 HTTP(S) 加载。

以下示例使用 Bash。把物种目录名、基因 ID、位点和性状改为自己数据里的值。`DATA_DIR` 下需要与基因注释同一组装的参考序列，两侧群体 VCF 应事先压缩并索引。数据导入方法见[中文安装指南](../README_CN.md)。

```bash
export DATA_DIR="$PWD/data"
export DB_PATH="$PWD/backend/plantsnpdb.sqlite"
export MMSEQS_DB_DIR="$DATA_DIR/mmseqs2_db"
export PIPELINE_IO_DIR="$PWD/.local/pipeline-io"
A=Species_A
B=Species_B
GENE=Gene_A
pair=(--query-species "$A" --query-gene "$GENE" --target-species "$B")
```

| 操作 | 运行命令 |
| --- | --- |
| 查基因、两侧各 3 kb 的变异、CDS 和蛋白 | `python scripts/tools/variations.py --species "$A" --gene "$GENE"` |
| 查该基因窗口中某一位点的样本基因型及表型分组 | `python scripts/tools/variations.py --species "$A" --gene "$GENE" --position 12345 --trait height`，加 `--geo` 可关联取样地 |
| 搜目标物种的候选蛋白 | `python scripts/tools/ortholog.py "${pair[@]}"`；从外部蛋白文件查询可用 `python scripts/tools/ortholog.py --protein-file query.pep.fa --target-species "$B"` |
| 计算最佳候选的 20 列逐位点比对 | `python scripts/tools/alignment.py "${pair[@]}"` |
| 输出两侧逐位点 π 及缺数据提示 | `python scripts/tools/diversity.py "${pair[@]}"` |
| 对同一基因对实时计算 MK/MKA | `python scripts/tools/mktest.py "${pair[@]}"` |
| 从已有的 `mk_results` 库查询该方向的所有匹配 | `python scripts/tools/mktest.py "${pair[@]}" --precomputed` |

比对、π 和实时 MK 命令可附加 `--target-gene Gene_B` 来直接指定目标基因，跳过同源搜索。预计算查询使用同一选项时仅返回该目标 ID 的记录。自动选择目标需要 `mmseqs` 以及 `$MMSEQS_DB_DIR/${B}_db`；若还没有该库，针对标准命名的蛋白文件可先运行下面两行。π 与实时 MK 还需要 `bcftools`、`tabix` 和 `vcftools`。

```bash
mkdir -p "$MMSEQS_DB_DIR"
mmseqs createdb "$DATA_DIR/$B/${B}_pep.fa" "$MMSEQS_DB_DIR/${B}_db"
```

**生成浏览器轨道配置。** 以下示例读取未压缩 FASTA 及其 `.fai`，并自动查找 VCF 的 `.tbi` 或 `.csi`。也可用 `--fai`、`--vcf-index` 指定索引。把文件名替换为实际名称，配置和数据应能通过示例所用的 Web 地址访问。

```bash
python scripts/tools/jbrowse.py --assembly "$A" \
  --data-root "$DATA_DIR/$A" --base-url "http://localhost:5173/data/$A/" \
  --fasta "$A.fa" --vcf "vcf/$A.vcf.gz" > "$DATA_DIR/$A/jbrowse.json"
```

启动网页后打开 `http://localhost:5173/jbrowse/index.html?config=/data/Species_A/jbrowse.json`，把 `Species_A` 换成实际目录名。轨道服务器需支持 HTTP Range；如果数据与浏览器不同源，还需要相应的 CORS 配置。只有 FASTA 时可省略 `--vcf`，只生成参考轨道。

## 复现一个物种对的批处理结果

以下批处理示例使用 GitHub 公开版的可配置目录。V2 以整套蛋白组为单位搜索，适合生成可重复查询的物种对结果。Python 依赖列在 [requirements.txt](../requirements.txt)。并行坐标映射依赖 fork 继承父进程内存，推荐使用 Linux 与 Python 3.11。批处理还使用 Bash、GNU awk/sort、MMseqs2、bcftools 和 vcftools；从原始注释提取 CDS/蛋白时需要 gffread。以下 `A` 和 `B` 是物种目录名，替换为本地数据的实际名称。

```bash
export DATA_DIR="$PWD/data"
export WORK_DIR="$PWD/.local/pipeline-work"
export OUTPUT_DIR="$DATA_DIR/comparisons"
export MMSEQS_DB_DIR="$WORK_DIR/mmseqs2_db"
A=Species_A
B=Species_B
pair_dir="$OUTPUT_DIR/${A}_vs_${B}"
```

**1. 准备参考和种群数据。** 对常规命名的物种 `A`，批处理读取 `$DATA_DIR/$A/$A.fa`、`$A.gff`、`${A}_cds.fa`、`${A}_pep.fa`，以及同一物种目录下的 `vcf/$A.vcf.gz`。两个物种各自的 FASTA、GFF、VCF 应匹配组装版本与染色体命名。棉花等物种在脚本中有专用文件名。已有标准化数据可直接进入下一步。原始基因组和注释放在 `$SRC_BASE/物种名/` 时，可运行以下提取命令。[提取脚本](extract_cds_pep.sh) · [目录与输入示例](../docs/new-species-sop.md)

```bash
export SRC_BASE="/path/to/source-assemblies"
bash scripts/extract_cds_pep.sh "$A" "$B"
```

**2. 计算同源关系和 20 列位点表。** 下面的驱动按指定的两个物种准备蛋白库，运行单向搜索，然后为命中的基因对计算坐标。成功时，`$pair_dir` 中依次产生 `gene.relation.txt`（A、B 基因 ID）、`seq.table_aligned.tsv`（两端 ID 与比对蛋白序列）、`result.tsv`（两端各 10 个位点字段）。[V2 驱动](202606/run_all_v2.sh) · [搜索及中间文件生成](202606/run_pipeline_v2.py) · [并行坐标映射](202606/topos_algn_parallel.py)

```bash
bash scripts/202606/run_all_v2.sh "$A" "$B"
head -n 2 "$pair_dir/result.tsv"
```

**3. 补充两个物种的 π。** 批量脚本扫描 `$OUTPUT_DIR/*/result.tsv`，合并同一物种在不同基因对中需要查询的位置，调用 vcftools 后把值写回各自的 `result_with_pi.tsv`。输入应有可用的群体 VCF，并核对脚本的特殊命名及跳过物种列表。更换输入数据时使用新的 `WORK_DIR` 和输出目录，以区分已有的位置/π 缓存。[批量 π](202606/add_pi_batch_v2.py)

```bash
python3 scripts/202606/add_pi_batch_v2.py
head -n 2 "$pair_dir/result_with_pi.tsv"
```

**4. 按基因对计算 MK/MKA。** 脚本按相邻行的基因对分组，因此同一基因对的位点需连续。批量入口逐个处理物种对目录，写出 `mk_results_batch.tsv`。若只复算一个文件，下方第二条命令直接输出到终端。[批量入口](202606/run_all_mk.sh) · [统计实现](202606/batch_mk_test.py)

```bash
bash scripts/202606/run_all_mk.sh
python3 scripts/202606/batch_mk_test.py "$pair_dir/result_with_pi.tsv"
```

**5. 导入供网页查询。** 导入器从目录名 `A_vs_B` 读取方向，从 TSV 读取每对基因的 14 个字段，并为基因和物种建索引。它会重建目标库的 `mk_results` 全表。示例写入独立的复现库；部署时应使用包含全部待保留结果的目录。[SQLite 导入器](import_mk_results.py)

```bash
python3 scripts/import_mk_results.py "$WORK_DIR/mk-reproduction.sqlite" "$OUTPUT_DIR"
```

## 在线与离线使用的比对方法

| 路径 | 寻找候选 | 获得对齐序列 |
| --- | --- | --- |
| 网页单基因 | MMseqs2 搜索一个查询蛋白；下游工具从候选中选一对。 | 用 Biopython `PairwiseAligner` 全局比对所选蛋白，匹配 +2、错配 −1、开缺口 −2、延伸 −1。`align_coords_from_blast.py` 从输入表取 `query`、`target` 两列来定位基因。[在线算法](align_coords_from_blast.py) |
| V2 整个物种对 | 用已有的两个 `物种_db` 执行 MMseqs2 `search -a`，默认灵敏度 5.7、E 值上限 `1e-5`、覆盖率 0.8，每个查询最多接受 5 个结果。 | `convertalis` 直接导出 `qaln`、`taln`，再并行做坐标映射。单独调用的必填参数可用 `python3 scripts/202606/run_pipeline_v2.py --help` 查看。[V2 搜索与比对](202606/run_pipeline_v2.py) |
| 旧版整个物种对 | BLASTp 对目标蛋白库搜索，默认 E 值上限 `1e-5`、每个查询最多 5 个目标。 | MUSCLE 对各对蛋白重新比对，再进行坐标映射。复现旧版时使用下方命令和单独的输出目录。[旧版驱动](run_pipeline_fast.py) · [MUSCLE 调用](toseq_table_fast.sh) · [坐标映射](topos_algn_fast.py) |

旧版还依赖 BLAST+、MUSCLE 5、SeqKit 和 gffread。坐标脚本从当前目录读取 `物种.genome.fa.pickle`、从输出目录读取 `物种.tran.fa.pickle`。以下示例在同一个新目录提供这两种命名，生成的 BLAST 库及 pickle 也写在该目录。

```bash
scripts_dir="$PWD/scripts"
mkdir -p "$WORK_DIR/legacy"
legacy_dir=$(mktemp -d "$WORK_DIR/legacy/${A}_vs_${B}.XXXXXX")
(
  set -e
  cd "$legacy_dir"
  for sp in "$A" "$B"; do
    ln -s "$DATA_DIR/$sp/$sp.fa" "$sp.genome.fa"
    ln -s "$DATA_DIR/$sp/${sp}_cds.fa" "$sp.tran.fa"
    ln -s "$DATA_DIR/$sp/${sp}_pep.fa" "$sp.pep.fa"
  done
  python3 "$scripts_dir/run_pipeline_fast.py" \
    --speciesA_name "$A" --speciesB_name "$B" \
    --genomeA "$A.genome.fa" --genomeB "$B.genome.fa" \
    --gffA "$DATA_DIR/$A/$A.gff" --gffB "$DATA_DIR/$B/$B.gff" \
    --proteinA "$A.pep.fa" --proteinB "$B.pep.fa" \
    --cdsA "$A.tran.fa" --cdsB "$B.tran.fa" \
    --toseq_script "$scripts_dir/toseq_table_fast.sh" \
    --align_script "$scripts_dir/topos_algn_fast.py" --outdir .
)
```

## 其他已有脚本

| 场景 | 脚本 |
| --- | --- |
| 查阅分阶段历史实现 | [阶段 1–2 的坐标映射](steps/step1-2-同源+比对.py)、[阶段 3 的 π 回填](steps/step3-PI.py)、[阶段 4 的 MK 汇总](steps/step4-MKtest.py)。上文列出了 V2 驱动实际调用的版本。 |
| 对大量基因对降低坐标映射的内存占用 | [共享内存实现](202606/topos_algn_parallel_shm.py)、[分批流式写出实现](202606/topos_algn_parallel_stream.py) |
| 检查原有画图参考代码 | [单个位点的表型箱线图](../reference/plot_snp_pheno.py)、[基因区间变异图](../reference/plot_gene_snp.R)。前者执行独立样本 t 检验，网页表型面板使用 F 统计量与固定阈值。 |

## 如何读数值

- **`_4d` 列。** 代码按氨基酸查三位简并度表，每个密码子位置可标记为 1、2、3、4，缺口等可标为 `-`。统计脚本以查询侧 `_4d == 4` 定义四重简并参考组。在线对齐和 π 页的着色条件却是任一侧 `_4d == 1`。提取参考位点时应按列值筛选。[编码表与映射](align_coords_from_blast.py) · [页面着色](../frontend/src/views/compare/SequenceAlignment.vue)
- **π 的分母与缺失值。** Nucleotide Diversity 页均值按各物种所有有效数值位置计算，包含零，分布图使用 π 大于零的位置。缺失 VCF 会引发在线提示并将对应物种 π 回填为零，未匹配到坐标也可能得到零。解释固定差异前需区分测得零和缺数据。[位点回填](../backend/app/infra/diversity.py) · [汇总代码](../frontend/src/views/compare/NucleotideDiversity.vue)
- **MK 的四格和 NI。** 两侧 π 都为零且两侧碱基不同，按氨基酸是否改变累计 Dn 或 Ds；查询侧 π 大于零且两侧碱基不同，累计 Pn 或 Ps。四格各从 1 起算，计算双侧 Fisher 精确检验。实现返回 `NI_MK = (Dn/Ds)/(Pn/Ps)`；网页将 `NI<1` 标为正选择、`NI>1` 标为净化选择。此处公式与标签的方向相反，复核结果应保留四格计数与公式。[计数与 Fisher 检验](../backend/app/infra/mktest.py) · [仪表图标签](../frontend/src/views/compare/MkMkaTest.vue)
- **页面 HKA 与数据 MKA。** 实现以查询侧四重简并位点为参考组，其余位点为检验组，两组分别累加查询物种的 π。每组 π 的和从 0.001 起算，位点数、分歧数各从 1 起算。`NI_MKA = (π检验组/π参考组)/(分歧数检验组/分歧数参考组)`，其中 π 为组内均值。卡方检验比较两组均值的归一化比例与分歧数的归一化比例。网页以 HKA 展示此项目定义的 MKA 统计量；结果卡的 `Pi(A)` 和 `Pi(B)` 实际对应查询物种的检验组、参考组。MK 和 MKA 达到原始 `p < 0.05` 会高亮，表格仍显示全部结果。[计算公式](../backend/app/infra/mktest.py) · [显示字段](../frontend/src/components/compare/MkResultsTable.vue)

预计算查询使用物种 A、物种 B、A 侧基因的基础 ID 作为条件，基础 ID 取第一个 `.` 前的部分。交换物种后会查询另一方向的记录；同一个基因可能返回多条目标记录。比较某个线上数值和离线结果时，应同时记录物种方向、基因或转录本 ID、参考组装、VCF 版本及上表中的比对路径。[查询实现](../backend/app/services/compare_service.py)
