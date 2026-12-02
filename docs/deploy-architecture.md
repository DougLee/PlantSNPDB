# 部署架构

从项目根目录使用 `docker compose`。Nginx 提供 `frontend/dist` 和前端页面，将 `/api/` 与 `/data/` 转发给 FastAPI。在线任务通过 Redis 排队，由 Celery worker 处理。

| 服务 | 访问方式 | 存储和用途 |
| --- | --- | --- |
| frontend | `http://localhost:18080` | 挂载前端构建产物和 `nginx.conf` |
| backend | Compose 网络内 `backend:8000` | 只读访问物种目录和主数据库，接收 API 请求 |
| redis | Compose 网络内 `redis:6379` | 在线任务队列 |
| worker | 通过队列接收任务 | 和 backend 共享任务数据库及任务工作目录 |

### 宿主机路径

| Compose 变量 | 默认值 | 用途 |
| --- | --- | --- |
| `PLANTSNPDB_DATA_DIR` | `./data` | 各物种的参考数据与比对结果 |
| `PLANTSNPDB_DB_FILE` | `./backend/plantsnpdb.sqlite` | 由物种导入脚本生成的 SQLite 文件 |
| `PLANTSNPDB_PIPELINE_DIR` | `./.local/pipeline-io` | 可写的任务工作目录 |
| `PLANTSNPDB_MMSEQS_DIR` | `./mmseqs2_db` | MMseqs2 索引目录 |

启动前须设置 `JWT_SECRET`，各次启动使用同一个随机值。[部署与数据导入](deploy.md)说明首次运行步骤。

### 更新与备份

前端更新后，在 `frontend` 下运行 `npm ci && npm run build`。更新后端代码后，在项目根目录运行 `docker compose up -d --build backend worker`。

`scripts/backup_sqlite.py` 使用 SQLite 在线备份和 `pigz`，默认从 `backend/plantsnpdb.sqlite` 读取并将归档存入 `.local/backups`。宿主机可通过 `DB_PATH`、`PLANTSNP_BACKUP_DIR` 和 `PLANTSNP_BACKUP_KEEP` 设置源库、归档目录与保留份数。
