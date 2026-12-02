# PlantSNPDB 植物基因组变异数据库

[English](README.md)

PlantSNPDB 用于查询植物基因组变异。选定一个物种和基因，可以查看基因结构及其范围内的 SNP。再选一个物种，可以比较两者的同源基因。仓库包含 Vue 前端、FastAPI 后端、JBrowse 2 浏览器和数据处理脚本。物种数据需另行准备。

## 可以查询什么

| 研究问题 | 工具 |
| --- | --- |
| 变异落在基因的哪个位置？ | 查看外显子、编码序列、蛋白质和 SNP 位置，也可在 JBrowse 2 中浏览相应区间。 |
| 某个性状在样本间有何差异？ | 查看性状分布，按基因型比较表型。有采样位置记录时，还可查看样本的地理分布。 |
| 两个物种在同一基因座上有何差异？ | 查找同源基因，比对基因对，计算核苷酸多样性（π），查看选择压力统计结果。 |

## 本地启动

使用 Python 3.11 和 Node.js 22.12 或更高版本。在刚克隆的仓库根目录执行以下命令，创建虚拟环境并初始化空的物种目录表。命令适用于 macOS 和 Linux。

```sh
python3.11 -m venv venv
. venv/bin/activate
python -m pip install -r requirements.txt
mkdir -p data
python backend/import_species.py --data-dir data --db backend/plantsnpdb.sqlite
export JWT_SECRET="$(openssl rand -hex 32)"
export PIPELINE_IO_DIR="$PWD/.local/pipeline-io"
python -m uvicorn main:app --app-dir backend --host 127.0.0.1 --port 8000
```

另开一个终端，在仓库根目录执行以下命令启动前端。

```sh
cd frontend
npm ci
npm run dev
```

打开[本地网站](http://localhost:5173)或[交互式 API 文档](http://127.0.0.1:8000/docs)。也可用下面的请求验证后端。健康检查会返回 SQLite 连接状态，以及服务能否找到 `bcftools`。导入数据前，物种列表应为 `[]`。

```sh
curl -fsS http://127.0.0.1:8000/api/health
curl -fsS http://127.0.0.1:8000/api/species
```

在已激活的虚拟环境中运行后端测试。测试会创建临时数据库和示例工作簿。

```sh
python -m pip install pytest httpx
python -m pytest backend/test_geo_api.py -q
```

在 `frontend/` 下运行 `npm run build` 可验证前端生产构建。

## 导入一个物种

在 `data/` 下为每个物种建一个目录。以目录名 `tomato` 为例，可按以下结构放置数据。

```text
data/tomato/
├── tomato.fa                 # 参考基因组
├── tomato.fa.fai             # 基因组浏览器使用的 FASTA 索引
├── tomato.gff3               # 基因注释
├── tomato_CDS.fa             # 编码序列
├── tomato_pep.fa             # 蛋白质序列
├── phenotype.csv             # 可选，第一列为样本 ID，后续为性状值
└── vcf/
    ├── variants.vcf.gz       # BGZF 压缩的变异文件
    └── variants.vcf.gz.csi   # CSI 变异索引
```

在已激活虚拟环境的仓库根目录执行以下命令。重复导入会替换该物种的已导入的基因、注释和表型记录。若 `PIPELINE_IO_DIR` 中存在生成的 `species_list_cache.json`，导入后清除该缓存并重启 API，即可刷新物种列表。

```sh
python backend/import_species.py --data-dir data --db backend/plantsnpdb.sqlite --only tomato
```

带索引的变异查询使用 **BCFtools**，核苷酸多样性计算使用 **VCFtools**。同源基因查询需要在服务器安装 **MMseqs2**，并将目标物种的预建数据库放在 `$MMSEQS_DB_DIR/<species>_db`。异步任务还需 Redis 和 Celery worker。Dockerfile 和 Compose 配置给出了后端、worker、Redis 和 Nginx 的部署方式。

## 项目导航

- [后端接口](backend/app/routers/)与[前端视图](frontend/src/views/)
- [数据目录与处理流程](docs/data-flow.md)和[物种清单](docs/species_list.md)
- [批量基因比对流程](docs/pipeline-flow.md)与[分析脚本](scripts/)
