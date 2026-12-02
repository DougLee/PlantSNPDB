"""Centralized configuration. All paths read from env with sensible defaults."""
import os
import secrets

_HERE = os.path.dirname(__file__)            # backend/app
_BACKEND = os.path.dirname(_HERE)            # backend
_REPO = os.path.dirname(_BACKEND)            # PlantSNPDB

DATA_DIR = os.environ.get("DATA_DIR", os.path.join(_REPO, "data"))
DB_PATH = os.environ.get("DB_PATH", os.path.join(_BACKEND, "plantsnpdb.sqlite"))
COMPARISONS_DIR = os.path.join(DATA_DIR, "comparisons")

# Pipeline(在线工具异步任务,Slice1+)。pipeline.db 独立于主 sqlite,存任务/用户,
# 不污染只读主库。PIPELINE_IO_DIR 是 worker 读写中间/最终产物的工作目录(rw)。
PIPELINE_DB_PATH = os.environ.get("PIPELINE_DB_PATH", os.path.join(_BACKEND, "pipeline.db"))
PIPELINE_IO_DIR = os.environ.get("PIPELINE_IO_DIR", os.path.join(_REPO, ".local", "pipeline-io"))
REDIS_URL = os.environ.get("REDIS_URL", "redis://localhost:6379/0")

# 认证(Slice1+):JWT 签名密钥 + access token 有效期。生产必须用强随机 secret 覆盖。
JWT_SECRET = os.environ.get("JWT_SECRET") or secrets.token_urlsafe(32)
ACCESS_TOKEN_EXPIRE_DAYS = int(os.environ.get("ACCESS_TOKEN_EXPIRE_DAYS", "7"))

# MMseqs2 预建数据库目录 (Gitee IJWZBJ 同源查询)。每个 target_species 的库
# 部署侧预建为 {MMSEQS_DB_DIR}/{species}_db，本服务只做 search。
MMSEQS_DB_DIR = os.environ.get(
    "MMSEQS_DB_DIR",
    os.path.join(DATA_DIR, "mmseqs2_db"),
)
