# 部署与数据导入

以下命令从项目根目录运行。准备 Python、Node.js、npm、Docker Compose，以及具有使用权限的植物数据。每个物种使用一个目录，参考基因组、GFF 注释和压缩 VCF 应来自相匹配的组装版本。

```bash
export DATA_DIR="$PWD/data"
export DB_PATH="$PWD/backend/plantsnpdb.sqlite"
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python backend/import_species.py --data-dir "$DATA_DIR" --db "$DB_PATH" --only cotton
```

示例导入 `cotton`，可替换为自己的物种目录名。导入后，可以用 `sqlite3 "$DB_PATH" "SELECT COUNT(*) FROM species;"` 核对物种数。根据查询工具的需要，用 `bcftools index` 为 BGZF 压缩的 VCF 建立索引。

### Docker Compose

```bash
(cd frontend && npm ci && npm run build)
export PLANTSNPDB_DATA_DIR="$DATA_DIR"
export PLANTSNPDB_DB_FILE="$DB_PATH"
# 首次部署时生成并保存密钥，重启时加载同一个值。
export JWT_SECRET="$(openssl rand -hex 32)"
docker compose up -d --build
curl -fsS http://localhost:18080/api/species
```

浏览器访问 `http://localhost:18080`。如果已有 MMseqs2 索引，设置 `PLANTSNPDB_MMSEQS_DIR` 指向索引目录。完整服务与挂载配置见[部署架构](deploy-architecture.md)。

### 本地开发

激活已安装依赖的 Python 环境后，在一个终端运行 `(cd backend && uvicorn main:app --reload --port 8000)`。在另一个终端运行 `(cd frontend && npm ci && npm run dev)`，使用 Vite 显示的地址。在线计算任务还需要 Redis 和 Celery worker。
