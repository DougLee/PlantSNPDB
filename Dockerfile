FROM python:3.11-slim

RUN apt-get update && apt-get install -y --no-install-recommends \
    bcftools \
    tabix \
    vcftools \
    curl \
    tar \
    && rm -rf /var/lib/apt/lists/*

# MMseqs2(同源查询工具用;服务器 CPU 支持 AVX2,版本对齐服务器 18.8cc5c)
# --retry: github releases 下载偶发 SSL 断流,加重试避免重建镜像失败
RUN curl -L --retry 5 --retry-delay 3 --retry-all-errors \
    https://github.com/soedinglab/MMseqs2/releases/download/18-8cc5c/mmseqs-linux-avx2.tar.gz -o /tmp/m.tar.gz \
    && mkdir -p /tmp/m && tar xzf /tmp/m.tar.gz -C /tmp/m \
    && cp /tmp/m/*/bin/mmseqs /usr/local/bin/mmseqs && chmod +x /usr/local/bin/mmseqs \
    && rm -rf /tmp/m /tmp/m.tar.gz \
    && mmseqs version

WORKDIR /app

# 先装依赖(利用 docker 层缓存:代码变不重装)
COPY requirements.txt requirements.txt
RUN pip install --no-cache-dir -i https://pypi.tuna.tsinghua.edu.cn/simple \
    -r requirements.txt

# MK 测试脚本(Slice3;worker 调用)
COPY scripts/202606/batch_mk_test.py scripts/202606/batch_mk_test.py

# 序列比对脚本(Gitee IJX2M9;同步 alignment API 调用)
COPY scripts/align_coords_from_blast.py scripts/align_coords_from_blast.py

COPY backend/ backend/

WORKDIR /app/backend
# 同一镜像服务两用:backend 用默认 CMD(uvicorn);
# worker 在 docker-compose 里 command override 成 celery。
EXPOSE 8000
CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000"]
