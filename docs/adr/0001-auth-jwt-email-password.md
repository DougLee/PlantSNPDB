# 1. 在线工具认证:邮箱+密码 + JWT(短 access + refresh)

**Status**: Accepted — 2026-06-24

## 背景

在线比对工具(Slice2 起)需要区分"谁能提交在线计算任务",防止公网匿名滥用。
初版(Slice2)用"邮箱注册即拿永久 API key":无密码、无登录概念、无邮箱验证、
key 永久存 localStorage。此方案缺少标准注册和登录流程，key 泄露后
永久有效,且语义不清。

## 决策

采用**邮箱 + 密码**注册/登录,会话用 **JWT 双令牌**(短 access + 长 refresh):

- **注册**:邮箱 + 密码 → 密码 bcrypt 哈希存库 → 注册即登录(不验证邮箱,无需 SMTP),
  直接颁发 access + refresh。
- **登录**:邮箱 + 密码校验 → 颁发 access(15 分钟)+ refresh(7 天)。
- **刷新**:access 过期,前端用 refresh 调 `/auth/refresh` 换新 access。
- **登出**:前端删除 access + refresh。**服务端不撤销 refresh**——接受 refresh 在
  到期前理论上仍可用的风险,换实现简单(无黑名单/不查库)。
- **Access 不撤销**(15 分钟短,过期快)。
- **前端**:全局登录/注册弹窗(navbar 触发),令牌存 localStorage,axios 拦截器自动
  附 Authorization,401 时自动 refresh。

只读端点保持公开;`/api/pipeline/*` 必须携带有效 access。

## 备选方案与权衡

- **Magic link(无密码)**:否决——需配 SMTP 邮件服务,服务器当前没有,邮件易进垃圾箱。
- **JWT 无状态 + 仅前端登出 vs refresh 可撤销**:选了不撤销(简单)。代价是 refresh
  被盗后到 7 天内可换 access;access 15 分钟过期限制单次窗口。若未来风险升高,可加
  redis 黑名单(带 TTL)而不改前端。
- **密码模式不验证邮箱**:否决验证——确认邮箱真实需 SMTP,且科研工具门槛要低。
  代价:可用假邮箱注册(但提交在线任务仍受 nginx 限流 + 任务并发上限约束)。

## 后果

- 新增依赖:PyJWT、bcrypt(或 passlib[bcrypt])。
- users 表 schema 变:`password_hash` 取代 `api_key`;Slice2 的测试注册数据丢弃(重建)。
- 登出非服务端真失效——已知限制,记录在此供未来评估。
