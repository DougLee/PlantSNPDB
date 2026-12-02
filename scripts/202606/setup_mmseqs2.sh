#!/bin/bash
# 安装 MMseqs2 到当前激活的 conda 环境
set -eo pipefail


echo "=== 安装 MMseqs2 ==="
conda install -y -c conda-forge -c bioconda mmseqs2

echo "=== 验证安装 ==="
which mmseqs
mmseqs version

echo "=== 安装完成 ==="
