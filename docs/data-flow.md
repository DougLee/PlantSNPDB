# PlantSNPDB 数据流程完整梳理

## 一、系统架构总览

```
┌─────────────────────────────────────────────────────────────┐
│                    用户浏览器 (Vue 3 SPA)                      │
│  Home / Tool / Data / SpeciesDetail / Phenotype / JBrowse    │
└──────────────┬──────────────────────────────┬────────────────┘
               │ API 请求                      │ 静态文件
               ▼                              ▼
┌──────────────────────────┐    ┌─────────────────────┐
│   Nginx (端口 18080)      │    │   JBrowse 2          │
│   /api/ → backend:8000   │    │   基因组浏览器         │
│   /data/ → backend:8000  │    └─────────────────────┘
└──────────┬───────────────┘
           │
           ▼
┌─────────────────────────────────────────────────────┐
│   FastAPI Backend (uvicorn, 端口 8000)               │
│   11 个 API 端点                                      │
│   ┌────────────┐  ┌─────────────┐  ┌──────────────┐ │
│   │ SQLite DB  │  │ VCF 文件     │  │ MK 测试结果   │ │
│   │ (8.96 GB)  │  │ (实时查询)   │  │ (TSV 文件)   │ │
│   └────────────┘  └─────────────┘  └──────────────┘ │
└─────────────────────────────────────────────────────┘
```

### 部署架构 (Docker Compose)

| 容器 | 镜像 | 端口 | 挂载 |
|------|------|------|------|
| backend | FastAPI + uvicorn | 8000 | `$DATA_DIR` → `/app/data` (只读), `plantsnpdb.sqlite` (只读) |
| frontend | nginx:alpine | **18080** | `frontend/dist` 静态文件, `/api/` 和 `/data/` 代理到 backend |

---

## 二、数据源与存储结构

### 2.1 原始数据位置

| 路径 | 内容 | 大小 |
|------|------|------|
| `$DATA_DIR/{species}/` | 57 个物种的标准数据 | ~2.2 TB |
| `$OUTPUT_DIR/` | 1283 对物种比较结果 | ~数 TB |
| `$DATA_DIR/comparisons/` | 89 对旧版比较结果 | ~1.8 GB |
| `$SRC_BASE/` | 原始 VCF 存储 (125+ 物种) | ~数十 TB |
| `$ANNOTATION_DIR/` | 原始 GFF/GTF 压缩文件 | - |

### 2.2 单个物种标准目录结构 (`$DATA_DIR/{species}/`)

```
$DATA_DIR/cotton/
├── 01_ZM113_T2T_V2.genome.fa          # 参考基因组 FASTA (2.2G)
├── 01_ZM113_T2T_V2.genome.fa.fai      # 基因组索引
├── 01_ZM113_T2T_V2.genome.fa.pickle   # Pickle 缓存 (加速读取)
├── 02_ZM113_T2T_V2.genome.gff         # 基因注释 GFF (120M)
├── 03_ZM113_T2T_V2.CDS.fa             # CDS 序列 (98M)
├── 03_ZM113_T2T_V2.CDS.fa.pickle      # CDS Pickle 缓存
├── 04_ZM113_T2T_V2.pep.fa             # 蛋白质序列 (34M)
├── 06_biaoxing.csv                     # 表型数据 (仅部分物种)
├── sample.list                         # 样本名列表
└── vcf/                                # VCF 变异文件
    ├── *.vcf.gz                        # 压缩 VCF
    ├── *.vcf.gz.tbi                    # tabix 索引
    └── *.vcf.gz.csi                    # CSI 索引
```

### 2.3 SQLite 数据库 (`plantsnpdb.sqlite`, 8.96 GB)

| 表名 | 行数 | 用途 | 来源 |
|------|------|------|------|
| `species` | 53 | 物种元信息 | `import_species.py` |
| `genes` | 2,179,023 | 基因坐标 | GFF 解析 |
| `features` | 28,457,133 | 基因特征 (CDS/exon/UTR) | GFF 解析 |
| `proteins` | 2,508,569 | 蛋白质序列 | pep.fa 解析 |
| `cds_sequences` | 2,536,422 | CDS DNA 序列 | CDS.fa 解析 |
| `phenotypes` | 69,973 | 表型数据 | CSV 解析 |
| `geo_samples` | 34,784 | 地理样本 | geo_data.csv |

---

## 三、数据处理流程

### 流程 1: 原始数据准备 → 物种标准目录

```
原始下载文件                    处理脚本                    输出
──────────────                ─────────                  ──────

基因组 FASTA (.fa)         ──→ 直接放入                    01_*.genome.fa
GFF 注释文件 (.gff/.gff3)  ──→ 直接放入                    02_*.genome.gff
VCF 变异文件 (.vcf.gz)     ──→ bgzip + tabix 索引          vcf/*.vcf.gz + .tbi/.csi
表型 CSV                    ──→ 直接放入                    *.csv

基因组 FASTA 索引           ──→ samtools faidx             01_*.genome.fa.fai
CDS + 蛋白质序列            ──→ gffread (见下方)           03_*.CDS.fa + 04_*.pep.fa
样本列表                    ──→ 从 VCF header 提取          sample.list
```

**gffread 提取 CDS/蛋白质:**
```bash
conda install -c bioconda gffread
gffread annotation.gff -g genome.fa -x cds.fa        # 提取 CDS
gffread annotation.gff -g genome.fa -y pep.fa         # 提取蛋白质
```

**Pickle 缓存生成** (由比对流水线使用):
```python
# run_pipeline_v2.py 自动生成
pickle.dump(fasta_dict, open("genome.fa.pickle", "wb"))
```

---

### 流程 2: 物种数据 → SQLite 数据库

```
脚本: import_species.py
输入: data/{species}/ 目录
输出: plantsnpdb.sqlite

┌─────────────────────────────────────────────────────────────────┐
│                  import_species.py --data-dir ../data/           │
│                                                                  │
│  data/{species}/                                                 │
│  ├── *.genome.gff  ──解析──→ genes 表 + features 表             │
│  │   (GFF3 解析: gene/mRNA/CDS/exon/UTR 层级提取)               │
│  ├── *CDS*.fa      ──解析──→ cds_sequences 表                   │
│  │   (FASTA ID 去版本号: split('.')[0])                          │
│  ├── *pep*.fa      ──解析──→ proteins 表                        │
│  │   (FASTA ID 去版本号: split('.')[0])                          │
│  ├── *biaoxing*.csv ──解析──→ phenotypes 表                     │
│  │   (CSV 列名 → trait_key, 值 → trait_value)                   │
│  └── vcf/*.vcf.gz  ──头解析──→ species.sample_count             │
│       (bcftools view -h 提取样本列表)                            │
└─────────────────────────────────────────────────────────────────┘
```

**GFF 解析逻辑:**
- 只提取 `gene` 行 → `genes` 表 (id, chrom, start, end, strand)
- `gene` 的子特征 (mRNA, CDS, exon, UTR) → `features` 表
- 基因 ID 规范化: 取 `ID=` 属性值，去版本号 (split('.')[0])

**地理数据导入:**
```
geo_data.csv ──import_geo_csv.py──→ geo_samples 表
    (species_latin, sample_name, lat, lon, country, elevation, bio1, bio12)
```

---

### 流程 3: 物种间比较 (同源基因比对 + MK 测试)

```
脚本目录: scripts/202606/
输出目录: $OUTPUT_DIR/{A}_vs_{B}/

Step 0: 同源基因比对 (MMseqs2)
═══════════════════════════════
  run_pipeline_v2.py (由 run_all_v2.sh 调度)

  输入:
    - species_A: genome.fa + GFF + pep.fa
    - species_B: genome.fa + GFF + pep.fa
    - pi_cache/{species}.sites.pi (vcftools 预计算的 Pi 值)

  处理:
    1. GFF 清洗 → cleaned_gff/ (标准化基因结构)
    2. Pickle 缓存 → genome.fa.pickle (加速 FASTA 读取)
    3. MMseqs2 比对 → mmseqs2_result.* (BLASTp 同源搜索)
    4. topos 坐标对齐 → gene.relation.txt (基因对应关系)
    5. 序列表生成 → result.tsv (20 列)

  输出:
    result.tsv (20列: 基因对 + 基因组坐标 + 对齐坐标)

Step 1: 添加 Pi 值 (v4 管道流中内嵌)
═════════════════════════════════════
  mawk 脚本合并 vcftools 预计算的 Pi 值

  输入:
    - result.tsv (20列)
    - pi_cache/species_A.sites.pi
    - pi_cache/species_B.sites.pi

  处理: mawk 按染色体+位置关联 Pi 值

  输出: (v4 版本通过管道直接传给 Step 2，不写中间文件)

Step 2: MK 测试
═══════════════
  batch_mk_test.py

  输入: 带有 Pi 值的比对结果 (22列)

  处理:
    - 逐基因对计算 MK test (Fisher exact test)
    - 计算 MKA test (含 Pi 值校正)
    - Dn, Ds, Pn, Ps 统计

  输出: mk_results_batch.tsv (14列)
    gene1, gene2, Dn, Ds, Pn, Ps,
    num_test_div, num_ref_div,
    pi_test_mean, pi_ref_mean,
    NI_MK, p_val_MK, NI_MKA, p_val_MKA
```

**最终输出目录结构:**
```
$OUTPUT_DIR/{speciesA}_vs_{speciesB}/
├── cleaned_gff/               # 清洗后的 GFF
├── gene.relation.txt          # 基因对应关系
├── mmseqs2_result.*           # MMseqs2 比对结果
├── result.tsv                 # 比对结果 (20列)
└── mk_results_batch.tsv       # MK 测试结果 (14列) ← 被 API 读取
```

---

### 流程 4: API 运行时数据查询

```
SQLite 数据库 (预加载)              运行时查询
═════════════════════              ═══════════

species 表      ──→ /api/species              (列出所有物种)
genes 表        ──→ /api/snp/search           (基因搜索)
features 表     ──→ /api/snp/search           (CDS/exon/UTR 特征)
proteins 表     ──→ /api/gene/protein/{sp}/{gene}
cds_sequences 表 ──→ /api/gene/cds/{sp}/{gene}
phenotypes 表   ──→ /api/phenotypes/traits/{sp}
                 ──→ /api/phenotypes/raw/{sp}/{trait}
geo_samples 表  ──→ /api/geo/{sp}
                 ──→ /api/snp/geo-genotypes/{sp}/{chrom}/{pos}

VCF 文件 (实时扫描)              运行时查询
═══════════════════              ═══════════

bcftools view -r region         ──→ /api/snp/search (SNP 提取)
VCF FORMAT/GT 解析              ──→ /api/snp/genotypes/{sp}/{chrom}/{pos}
                                 ──→ /api/snp/geo-genotypes/{sp}/{chrom}/{pos}

MK 结果 TSV (缓存读取)           运行时查询
═════════════════════            ═══════════

data/comparisons/*/             ──→ /api/compare/available
  mk_results_batch.tsv          ──→ /api/compare/results
```

**SNP 查询流程 (核心):**
```
用户输入 gene_id + species
        │
        ▼
┌─ SQLite: genes 表 ─→ 获取基因坐标 (chrom, start, end, strand)
│
├─ SQLite: features 表 ─→ 获取 CDS/exon/UTR 层级结构
│
├─ bcftools: VCF 文件 ─→ 扫描基因 ± padding 区域的 SNP
│   region = chrom : (start-padding) - (end+padding)
│
└─ 计算: CDS 位置映射
    遍历 CDS features，计算 SNP 在拼接 CDS 序列中的偏移量
    正链: offset = cumulative + (snp_pos - cds_start)
    负链: offset = cumulative + (cds_end - snp_pos)
    protein_pos = cds_pos // 3
```

---

## 四、前端页面与功能

| 页面 | 路由 | 功能 | API 调用 |
|------|------|------|----------|
| 首页 | `/` | 物种浏览、资源入口 | `/api/species` |
| 基因分析工具 | `/tool` | 基因搜索、SNP 可视化、序列浏览、跨物种比较 | `/api/snp/search`, `/api/gene/cds`, `/api/gene/protein`, `/api/compare/*` |
| 物种数据 | `/data` | 物种卡片列表 | `/api/species` |
| 物种详情 | `/species/:id` | 世界地图、地理分布、基因搜索入口 | `/api/geo/{id}` |
| 表型分析 | `/phenotype` | 直方图、统计量 | `/api/phenotypes/traits`, `/api/phenotypes/raw` |
| 基因组浏览器 | `/jbrowse` | JBrowse 2 嵌入 | 静态文件 |
| 关于 | `/about` | 静态页面 | 无 |

### 基因分析工具 (`/tool`) 功能详情

```
┌──────────────────────────────────────────────────┐
│ 1. 基因搜索                                        │
│    输入 gene_id + 选择 species                     │
├──────────────────────────────────────────────────┤
│ 2. D3 基因结构 Track                               │
│    展示 exon/CDS/UTR/intron + SNP 标记             │
├──────────────────────────────────────────────────┤
│ 3. Genomic Summary 卡片                            │
│    Gene ID / Chromosome / Variants / Locus Range  │
├──────────────────────────────────────────────────┤
│ 4. Variant Table                                   │
│    每个SNP的 Position/Ref/Alt/Qual + Analyze 按钮  │
│    ├── [Analyze] → GenoPhenoAssoc (表型关联)       │
│    │   D3 Boxplot + ANOVA 显著性检验               │
│    └── [Analyze] → GenoGeoAssoc (地理分布)         │
│        ECharts 世界地图 + 基因型着色                │
├──────────────────────────────────────────────────┤
│ 5. CDS Sequence (DNA)                              │
│    带SNP高亮的核苷酸序列 (SequenceHighlighter)     │
├──────────────────────────────────────────────────┤
│ 6. Protein Sequence                                │
│    带SNP高亮的氨基酸序列 (SequenceHighlighter)     │
├──────────────────────────────────────────────────┤
│ 7. Cross-Species Comparison (SpeciesComparison)    │
│    选择对比物种 → MK/MKA 测试结果                   │
│    D3 双基因 Track + CDS 连线 + 统计表              │
└──────────────────────────────────────────────────┘
```

---

## 五、数据统计

### 5.1 物种规模

| 指标 | 数量 |
|------|------|
| 数据库物种 | 53 |
| geno_data 物种 | 57 |
| 有 VCF 的物种 | 53 (数据库中) |
| 有表型的物种 | cotton (主要) |
| 有地理数据的物种 | 部分物种 |

### 5.2 数据量级

| 指标 | 数值 |
|------|------|
| 基因总数 | 2,179,023 |
| 特征总数 | 28,457,133 |
| CDS 序列 | 2,536,422 |
| 蛋白质序列 | 2,508,569 |
| 表型记录 | 69,973 |
| 地理样本 | 34,784 |
| MK 比较对数 | 1281 (路径2) + 89 (旧) |
| SQLite 大小 | 8.96 GB |

### 5.3 VCF 文件

| 物种 | VCF 大小 | 样本数 |
|------|----------|--------|
| cotton | 2.8 GB | 419 |
| Arachis_hypogaea | 27 GB | 48 |
| Brassica_rapa | ~101 GB (多文件) | 1818 |
| Citrus | 9.6 GB | - |

---

## 六、当前数据缺口与待处理项

### 6.1 SNP_database_4 中的 4 个物种

| 物种 | 问题 | 需要什么 |
|------|------|----------|
| 油菜 (Brassica_napus) | 文件完整 | 导入数据库 |
| 白菜 (Brassica_rapa CFv4) | GFF 缺 gene 层，CDS/PEP ID 不匹配 | 修复 GFF 或重新提取 |
| 大豆 (Glycine_max) | 缺 genome + GFF + CDS/PEP | 需下载基因组注释 |
| 谷子 (Setaria italica) | 缺 genome + GFF + CDS/PEP | 需从 Phytozome 下载 |

### 6.2 MK 测试

| 状态 | 数量 | 说明 |
|------|------|------|
| ✅ 已完成 | 1273 对 | 897 新增 + 376 跳过 |
| ❌ 失败 | 8 对 | Cucurbita_pepo/Secale_cereale 缺 pi cache |
| ⏳ 缺 result.tsv | 2 对 | Medicago_sativa 的 2 对未完成 topos 比对 |

### 6.3 数据库 vs 实际文件

- 数据库 53 个物种，geno_data 有 57 个物种目录
- 部分 SNP_database_1-3 的物种尚未导入数据库
- 比较结果分布在两个路径 (comparisons/ 和 202606/output/)
- API 当前只读取 `data/comparisons/` 下的比较结果
