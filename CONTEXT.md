# PlantSNPDB 在线比对分析

在线跨物种基因比对分析工具的领域语言。给"比对流水线 4 阶段在线化"这套功能用。

## Language

**比对流水线 (Comparison Pipeline)**:
4 阶段串联的跨物种基因分析流程:同源鉴定 → 序列比对 → 核苷酸多样性 → 选择压力检验。
_Avoid_: 比对流程、分析流程

**同源鉴定 (Ortholog Identification, 阶段 1)**:
用 MMseqs2 在两物种间找同源基因对,产出**同源表**。

**同源查询 (Ortholog Query)**:
在线工具——用户选(物种A + 基因 + 物种B),用 MMseqs2 找**该基因**在物种B 的同源(≤5 个,6 列统计:evalue/pident/alnlen/qcov),秒级返回供查看。区别于离线"同源鉴定":同源查询是**单基因按需**,后者是**全物种对批量预计算**。query 来源两种:**库内基因ID**(speciesA+gene 定位 pep.fa)或**用户直接输入蛋白序列**(序列模式,跳过库内,POST body 传)。序列模式只同源查询支持——比对/多样性/MK 依赖 query 侧 genome(gff+genome 做坐标映射),序列无法提供。
target 均从库内(物种B 的预建 MMseqs2 db)取。

**序列比对 (Sequence Alignment, 阶段 2)**:
对同源基因对比对并映射到基因组坐标、标记 4D 简并位点,产出**比对表**。

**核苷酸多样性 (Nucleotide Diversity / Pi, 阶段 3)**:
用 vcftools 算每位点 Pi,产出**带 Pi 的比对表**。

**选择压力检验 (MK-MKA Test, 阶段 4)**:
用 scipy 做 MK/MKA 检验,产出选择压力指标(NI、p-value)。

**分析任务 (Analysis Task)**:
一次 (物种 A + 基因 X + 物种 B) 的分析实例,有唯一 `task_id` 和工作目录 `data/pipeline_tasks/{task_id}/`。

**原始序列 (Raw Sequence)**:
物种的 genome / cds / pep / vcf 数据。**只从库内取,不接受用户上传。**

**中间结果 (Intermediate Result)**:
阶段间产物(同源表 / 比对表 / Pi 表,均为 tsv)。**用户可上传**(分步模式衔接前置阶段)。

**一键模式 / 分步模式**:
一键 = chain 跑 1→4;分步 = 单跑某阶段(前置阶段的中间结果由用户上传)。

**用户 (User)**:
使用在线工具的邮箱身份。**注册时设密码**,凭邮箱+密码登录。只读浏览不需登录;提交在线任务必须登录。
_Avoid_: 账号(用"用户")、访客(未登录的浏览者,不是用户)。

**访问令牌 (Access Token) / 刷新令牌 (Refresh Token)**:
登录后颁发的 JWT 凭证。Access 短时(15 分钟)每次请求携带;Refresh 长时(7 天)用于 Access 过期后换新。**登出 = 前端删除令牌**(服务端不撤销,Refresh 到期前自然失效)。

## Relationships

- **比对流水线** 由 4 阶段串联(上一步的**中间结果** = 下一步输入)
- **分析任务** 跑**比对流水线**(一键或分步)
- 阶段 N 的输入 = 阶段 N-1 的**中间结果**;一键模式系统在工作目录自动衔接,分步模式由用户上传

## 上传边界(resolved)

- **原始序列**:只库内,不上传(防止文件上传/安全/存储那套复杂度)
- **中间结果**:可上传(分步模式衔接前置阶段)
- 一键模式:中间结果系统自动衔接,无需上传

## Flagged ambiguities

- "上传"曾混淆"原始序列上传"与"中间结果上传"—— resolved: 原始序列不上传,中间结果可上传(2026-06-18)

## 技术决策(详见 docs/adr/)

- 异步任务用 **Celery + Redis**(非轻量自建)
- 每阶段是独立 Celery task;一键用 `chain` 串联,分步单独调用
