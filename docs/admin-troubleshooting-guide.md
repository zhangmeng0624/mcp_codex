# xclaw 管理平台问题定位指南

面向开发、测试和维护人员，按「哪里看 → 哪里定界 → 哪里配」完成排障。以 2026-09-30 仓库提交 `4d80e3ec` 的页面和实现为依据；线上版本可能不同，先核对部署版本。本文是操作导航，能力及生产契约以 [平台运维文档](features/platform-operations-and-governance.md) 为准。

## 1. 快速开始：拿到一个问题后怎么查

1. **固定问题范围**：记录发生时间及时区、访问环境、正式/灰度版本、租户、用户、任务链接或 `task_id`、现象和预期。能取得时补充 `turn_id`、`trace_id`、`attempt_id`、`instance_id`。
2. **看是否为普遍故障**：平台管理 → 运行监控，查看 DB/Redis、创建等待、Turn 排队、模型调用等待和近一小时趋势。记录当前实例和采样时间。
3. **找具体失败轮次**：问题诊断 → 任务查询，用 `task_id` 查询；没有任务 ID 时按用户、时间、状态缩小范围。分别记录任务当前状态和问题轮次状态。
4. **找首次异常边界**：问题诊断 → Trace 时间线，按任务并尽量限定轮次；结合异常事件、LLM 调用与节点日志，找最后成功环节和第一个异常环节。
5. **确认归属再改配置**：按第 4 节选择配置入口，记录原值、目标范围及生效方式。修复后用新的执行验证，并检查正式/灰度相关实例，按第 6 节交接。

不要把当前任务成功当成历史轮次全部成功，也不要把查不到记录当成没有故障。

## 2. 哪里看：入口与证据

### 2.1 先选对管理范围

- 平台管理入口：`/admin/platform`，当前页面要求 `super_admin`，提供运行监控、问题诊断及跨租户管理。
- 租户管理入口：`/admin/tenant`，管理本租户资源；当前页面没有运行监控、问题诊断页签，需要平台维护人员协助排障。`/admin` 是角色分流入口。
- 平台页顶部「查看租户」用于目标租户；问题诊断内还要确认「当前租户 / 全局（所有租户）」。跨租户目标使用 `target_app_id`，不能只按用户名猜归属。
- 模型配置、积分管理另有自己的管理范围，修改前再次确认。运行监控是平台级观测，指标仍各有执行域、配额范围或本进程口径，**不能把顶部所选租户解释成监控过滤条件**。
- 记录列表、调用内容、导出和原始节点日志的权限不同。列表可见而详情 403 时先核对权限，不将其判为数据丢失。

### 2.2 管理页面查什么

| 哪里看 | 重点证据 | 适合回答的问题 |
|---|---|---|
| 运行监控 → 集群状态 | 当前实例、Scheduler Leader、DB/Redis 状态、更新时间 | 当前接入实例的依赖是否异常？调度 leader 是否存在？ |
| 运行监控 → 创建请求等待数、活跃 Turn、Turn 排队 | 当前数量、限额、趋势、创建等待 p50 和样本数 | 慢在创建准入还是轮次调度？ |
| 运行监控 → 模型调用与 RPM / TPM | 调用并发、等待、RPM、TPM、耗时 p50/p95、样本质量 | 慢在模型配额等待还是已发出的调用？ |
| 问题诊断 → 任务查询 | 任务与轮次状态、执行耗时、用户、任务 ID | 哪个任务的哪一轮失败或仍未结束？ |
| 问题诊断 → 异常事件 | 错误类型、摘要、时间、节点、Trace；进入详情看上下文 | 错误集中在哪一类、哪个节点、哪个时间段？ |
| 问题诊断 → 异常事件 → 风控失败记录 | 内容拒绝、审核服务异常或未知原因 | 生图失败是业务拒绝还是审核链路故障？ |
| 问题诊断 → LLM 调用 | 模型、状态、耗时、输入/输出 Token；「查看调用内容」内的上游原始响应 | 请求是否发到模型？供应商返回了什么？ |
| 问题诊断 → Trace 时间线 | Turn、AgentArts 提交、首次回调、attempt 终态、模型开始/结束 | 最后成功点和第一个异常点在哪两个服务之间？ |
| 详情 → 原始日志 / 拉取日志 | 指定节点，按请求、任务或轮次查询；「仅错误 / 全部」切换 | 页面摘要之外的前后文是什么？ |
| 用户反馈、用量统计、积分管理 | 复现描述、用量及积分记录 | 用户侧现象与调用、扣费记录是否对应？ |

任务查询默认近 24 小时，任务/风控查询窗口最多 30 天；先检查窗口再扩大检索。时间线打点每页 200 条，模型/异常节点各有最多 200 条的读取边界；出现截断提示时缩小到具体轮次并继续分页。

### 2.3 指标的正确读法

- **创建等待 p50**：近一小时成功获得创建槽位的等待样本，不包含等待失败或取消，不能代表全部请求体验。
- **模型耗时 p50/p95**：近一小时已结束调用的观测值，包含失败；不含首次槽位等待。异步生图从提交到终态观测，含轮询/恢复等待，不等于 GPU 执行时间。
- **调用并发 ≠ 活跃 Turn**：一次轮次可以有多次模型调用；模型配额范围也不一定等于当前执行域。
- **RPM** 包含发送失败与重试；**TPM** 使用供应商上报用量。未提供、未知、降级或 `—` 不应当作零。
- 历史趋势不增长时检查 `RUNTIME_MONITOR_ENABLED`；关闭采样仍可能有实时快照。旧版本未打点、采集失败或样本超过查询预算都会影响完整性。
- 首次回调是**控制面收到回调的时间**，不能证明执行面恰好此刻启动；Trace 缺一段也不能直接证明该段没有执行。

### 2.4 管理台不够时，到哪里查日志

| 位置 | 日志来源 | 注意事项 |
|---|---|---|
| 浏览器开发者工具 | Network 请求/响应、SSE、Console | 保留 URL、方法、状态、耗时、错误码和关联 ID；分享前去除 Cookie、Authorization、token 和业务敏感正文 |
| 网关/反向代理 | 访问日志、上游地址、超时/连接错误 | 与浏览器和后端同一请求对齐，判断是否真正到达控制面 |
| 控制面 backend | `LOG_DIR`；`koospace_workclaw_all.YYYY-MM-DD.log`、`koospace_workclaw_error.YYYY-MM-DD.log` 及轮转文件 | 另有 access、model_perf、model_io、tool_fs 分类；按实际节点、日期、关联 ID 查找 |
| 执行面 DocAgentRunService | 默认控制台 stderr / 容器日志 | `AGENTARTS_LOG_TO_FILE=true` 才额外落盘到 `AGENTARTS_LOG_DIR`，文件为 `docagentrunservice_all.log`、`docagentrunservice_error.log` |
| 外部依赖 | 模型供应商、MCP、插件宿主、DB、Redis、OBS、执行平台日志 | 用供应商请求 ID、attempt、对象引用和同一时间窗口关联 |

管理台节点日志查询的是所记录控制面节点的日志，不能替代执行面日志。无 `instance_id`、节点下线、保留期到期或文件未持久化时，改查部署平台的历史日志。只查「仅错误」看不到排队及正常阶段，必要时切换「全部」。

跨节点拉取失败时核对唯一 `WORKCLAW_INSTANCE_ID`、节点注册及 `WORKCLAW_INTERNAL_URL` 的节点间可达性；多机环境中的 `127.0.0.1` 指向调用节点本身，不能当作另一节点地址。

## 3. 哪里定界：找到最后成功点与第一个异常点

诊断顺序：浏览器/网关 → 控制面准入与调度 → AgentArts 提交与执行面 → 模型/工具 → 回调、文件提交与业务终态 → SSE/页面。实际执行中模型和工具可能多次交替，按本轮时间线判断。

| 现象 | 先看哪里 | 定界需要的证据及下一步 | 对应负责方 |
|---|---|---|---|
| 登录失败、页面无权限、接口 401/403 | Network 的错误码；控制面鉴权日志 | 区分 JWT 缺失/失效、CSRF 缺失/失效、角色或跨租户权限；保留响应 `detail.code`。不要仅凭 401 判成模型凭据问题 | 前端接入、认证/权限 |
| 页面 502/504 或请求没有任务 ID | 网关日志、backend access/error | 网关是否转发、控制面是否收到、是否已创建任务；请求超时不代表任务未创建，确认后再重试 | 部署网络、控制面 |
| 创建任务慢、提交后长时间排队 | 创建等待、Turn 排队、任务查询 | 区分创建槽位等待、Turn 等待及已经提交到执行平台；结合限额与依赖状态，不能只凭排队就增加并发 | 控制面调度、容量维护 |
| AgentArts 提交失败 | Trace 提交开始/返回、控制面出站错误 | 检查目标 URL、状态码、网关凭据、DNS/TLS；未收到成功返回不等于远端一定未接受 | 控制面集成、执行平台 |
| 提交后迟迟没有首次回调 | attempt、执行面启动/资源准备日志、回调 HTTP 结果 | 依次核对是否接收 invocation、资源是否准备完成、回调是否可达/鉴权成功；仅凭缺节点不能判为 Worker 未启动 | 执行面、网络、回调接入 |
| 模型报错或回答中断 | LLM 调用详情、上游原始响应、模型等待指标 | 401/403 查渠道凭据/权限，429 查供应商返回与配额，超时查阶段；平台等待与上游拒绝需要分别取证 | 模型接入、供应商、容量维护 |
| 工具、MCP、插件调用失败 | 异常事件、执行面日志、对应服务日志 | 模型成功不代表工具成功；确认工具名、输入限制、网络、权限、进程退出和依赖是否存在 | 工具/MCP/插件、执行面 |
| 任务显示运行中但其实在等用户 | 任务/轮次状态、审批记录 | `waiting_input` 先核对待确认事项与截止时间，不能当成模型卡死 | 业务流程、人工确认 |
| 生图失败、图片被拦截 | 风控失败记录、LLM 调用、逐图错误 | 内容拒绝、审核服务故障、生成失败分别处理；同批其他图片成功不能覆盖失败图片证据 | 图片服务、审核服务 |
| 正文已出，但附件缺失或任务收尾失败 | 轮次状态、workspace 提交及 OBS 日志 | 关注 `finalizing`、`workspace_sync_failed`；核对已提交对象与 DB 引用/head，执行面临时文件存在不代表已经持久化 | 文件/OBS、执行面回传 |
| 后端已经完成但页面一直转圈 | 本轮持久状态、SSE Network、浏览器 Console | 确认该轮终态，再查事件发布/订阅、代理缓冲或断流、重连与前端处理 | SSE、网关、前端 |
| 定时任务未触发或重复触发 | `/scheduled-tasks`、计划执行记录、leader/调度日志 | 核对启用、时区、下一次触发、执行域、leader 与幂等记录；条带内 leader 不等于全平台唯一 leader | 调度服务、发布维护 |
| 只有某租户、实例或灰度有问题 | 相同时间窗的对照样本 | 比较目标租户覆盖、实际版本、执行域、实例配置与已冻结执行快照；不要只重启入口实例就认定修复 | 配置维护、发布、对应模块 |

以上是定界路径，不是按状态码自动判定根因。交接时提供「最后成功点 + 第一个失败点 + 两端证据」。

### 3.1 多实例与正式/灰度特别检查

生产按正式 N / 灰度 N+1、每条带多个实例、共享 Redis/PostgreSQL/OBS 定位：

| 要确认的事实 | 去哪里核实 | 不应混淆的概念 |
|---|---|---|
| 租户、任务、轮次、attempt 归属 | 业务记录、诊断详情、部署版本 | `domain_id` 是租户；`runtime_domain` 是执行域；pro/gray 是发布角色 |
| task owner、队列、事件、租约 | 对应执行域 Redis 与运行日志 | 当前收到 HTTP 的实例不一定是任务 owner；scheduler leader 也不等于 owner |
| 业务终态和用量 | 共享关系库及业务查询 | 单进程缓存、页面最后一帧不能替代持久事实 |
| 文件已提交状态 | OBS 对象及关系库引用/head | 本机 workspace/执行面临时目录不是跨实例真相源 |
| 全局模型额度、共享锁 | 实际共同前缀及键、两条带配置 | 共享 Redis 地址不代表使用了同一配额或锁键 |

晋升不重命名 `REDIS_KEY_PREFIX` 或改写历史执行归属。已有任务的回调、取消和恢复需要尊重原归属；不要清 Redis、删租约或改 task owner 来试探问题。需要跨条带切换时遵循 [生产契约](../rules/production-contract.md) 的停派发、排空、交接与回退流程。

## 4. 哪里配：按配置的实际所有者修改

### 4.1 配置入口速查

| 配什么 | 在哪里配 | 核对与生效方式 |
|---|---|---|
| 平台模型、渠道、默认模型、图片模型与用途 | 管理台 → 模型配置 | 确认模型管理范围、渠道/模型启用与模型引用，点击「保存配置」后重新读取；用新调用验证 |
| 用户自定义模型 | `/me/models`；平台「自定义模型渠道」管理模板 | 先识别失败调用的实际来源，不能假设修改平台默认会改变用户已选模型 |
| LLM 读取/首内容/内容间隔超时 | 系统配置中搜索 `LLM_HTTP_READ_TIMEOUT_SEC`、`LLM_STREAM_FIRST_CHUNK_TIMEOUT_SEC`、`LLM_STREAM_IDLE_TIMEOUT_SEC` | 检查租户覆盖；已有 attempt 的冻结配置不会因保存而改变 |
| 创建与 Turn 并发 | 系统配置搜索 `TASK_MAX_CONCURRENT_CREATES`、`TASK_MAX_CONCURRENT_TURNS` | 以 getter 的实际读取范围为准；结合模型等待、DB/Redis/执行面容量验证，不按实例数直接推算额度 |
| 观测记录保留期 | 系统配置 `OBSERVABILITY_RETENTION_DAYS` | 默认 30 天，影响后续保留/清理，不能找回已删除记录；文件日志保留另管 |
| 专家、技能、MCP、插件 | 平台专家、平台技能、系统 MCP、插件管理 | 确认全局/租户范围、可见性、启用状态、租户屏蔽及任务实际采用的资源版本 |
| 角色、租户、积分/用量 | 用户与权限、租户注册表、积分管理、用量统计 | 区分角色不足、租户停用、额度不足和模型限流 |
| DB、Redis、OBS、执行域、实例身份 | 部署环境/安全配置注入；字段参考 `backend/.env.template` | 包括 `DATABASE_URL` 或 `POSTGRES_*`、`TASK_QUEUE_BACKEND`、`REDIS_*`、`OBS_*`、`WORKCLAW_INSTANCE_ID`；按部署流程更新并逐实例核对 |
| 执行平台地址及调用凭据 | 控制面部署配置 | `WORKCLAW_AGENTARTS_RUNTIME_URL` 为完整 invocation 地址；`WORKCLAW_AGENTARTS_API_KEY`、可选 Host Header 参见部署文档 |
| 控制面日志 | 控制面部署配置 | `LOG_DIR`、`WORKCLAW_LOG_LEVEL`、`WORKCLAW_LOG_RETENTION_DAYS`；确认目录挂载、权限与日志采集 |
| 执行面日志与进程默认策略 | DocAgentRunService 部署配置 | `AGENTARTS_LOG_LEVEL`、`AGENTARTS_LOG_TO_FILE`、`AGENTARTS_LOG_DIR`；任务实际策略还需对照 ContextBundle |

模板是字段说明，不是线上生效证明；不要将仓库中的本地 `.env` 当成生产配置来源。部署配置通常在进程启动时读取，调整后按发布流程使相关进程重新加载。具体重启/热更新能力以对应读取实现为准。

### 4.2 「已经改了，为什么没生效」按此顺序查

1. **范围**：是否改到了目标租户/全局？模型页是否另选了管理范围？租户覆盖是否仍存在？系统配置需要继承全局时使用「恢复继承全局」。
2. **来源**：系统配置以数据库配置服务为入口，具体 key 的 getter 决定覆盖及回退。模型检查 `MODEL_CONFIG_SOURCE`：`auto` 在数据库持久化开启时优先 DB；`file` 读取文件/内联配置，`MODEL_CONFIG_JSON` 优先于 `MODEL_CONFIG_PATH`。
3. **持久化**：保存是否报错、是否仍提示未保存、重新读取是否得到预期值？不要把前端编辑值当成已写入。
4. **缓存**：system config 写入有失效广播，本地 TTL 为 60 秒；广播不是全实例原子生效。核对相关实例/条带是否收敛，直接改 SQL 不等同于经配置 API 更新。
5. **执行快照**：新配置是否只作用于新 attempt？使用新执行验证，不以正在运行的旧快照判断保存失败。
6. **版本与接线**：部署版本是否真的读取此 key？`STREAM_CHUNK_TIMEOUT_SEC` 是遗留项，当前无运行时读取，改它不会调整模型流式超时。

当前模型超时默认 read=600 秒、first=1200 秒、idle=600 秒，读取时约束 `read >= idle`、`first >= read + idle`。显式租户/全局值不会自动被新默认覆盖。这些是模型等待预算，不是任务总时限；网关、执行平台、回调仍有各自超时。

### 4.3 配置修改后的最小验证

记录「原值 → 新值、范围、原因、操作者、时间、回退值」。重新读取配置，用相同输入的新任务验证首次失败点已通过，检查终态、制品及用量；同时观察排队、延迟、错误率和共享依赖负载。

正式/灰度共享业务配置，修改全局值可能同时影响两条带。涉及执行身份、配额协议或版本切换时按部署 runbook 排空并验证；不要把增加超时或并发当成不需要评估的修复。

### 4.4 文生图专项配置与排障

文生图按「图片能力与用途路由 → 模型协议/渠道 → 张数预算与日限额 → 审核 → 积分 → 下载与文件提交」逐层核对。以下默认值是代码/初始化种子，不能替代线上实际配置，也不是生产容量承诺。详细能力与发布约束见 [图片协议与存储](features/image-protocols-and-storage.md)。

#### A. 先让请求走到正确的图片模型

入口：**平台管理 → 模型配置 → 图片模型及图片用途设置**，先确认「管理范围」。

| 配置项 / 页面字段 | 核对内容 | 常见误区 |
|---|---|---|
| 图片配置来源 | 租户选择「继承全局（整组）」或「当前租户自定义」；检查实际生效来源 | 图片配置为整组继承，不能假设只改一个模型后其余用途仍逐项继承全局 |
| 启用图片能力 | 生效配置的 `enabled` 开启 | 只启用某个模型，没有开启图片能力 |
| 图片生成模型 | `generation` 指向已配置模型；模型启用且具有「图片生成」能力，所属渠道也启用 | 「图片理解模型」和「参考图编辑模型」不能代替文生图路由 |
| 图片调用协议、模型名称 | 按供应商实际 HTTP 契约选择 adapter；`model_name` 为上游接受的名称/版本 | 显示名称或模型 ID 不是上游模型名称；同步与异步协议不能混用 |
| 渠道接口地址、API Key、鉴权格式 | 核对协议如何拼接路径，以及 Bearer / Token / 无前缀格式；凭据不贴入故障单 | 根地址填成完整业务路径导致重复拼接；同一 Key 未必有目标模型权限 |
| 高级设置 → 默认尺寸、水印、随机种子 | 仅配置所选协议支持的参数及取值；通用协议同时核对「上游支持的可选参数」「可选参数默认值」 | 本地字段可填不代表供应商接受；尺寸报错先看协议校验及上游响应 |
| Prompt 计数模式、长度上限 | 区分字符与 Token 估算；协议硬限制仍有效 | Token 估算不是供应商精确计数；留空不代表取消协议硬限制 |
| 通用协议 → 响应格式、允许下载的图片域名 | URL/Base64 与供应商一致；有该字段的协议按实际结果域名配置允许下载范围 | 生成成功但下载被拒绝时应查下载阶段，不要重复生成；域名允许不绕过 HTTPS/地址/大小校验 |

例如 `maas_images_async` 会在渠道根地址后追加 `/v1/images/generations`，渠道不要再填末尾 `/v1` 或完整生成路径；它与 `vidu_images_async`、同步 `huawei_maas` 的路径和状态契约不同。具体填法以所选协议说明为准。保存弹窗后还要完成页面「保存配置」，重新读取并用新执行验证。

#### B. 张数、并发和每日额度分别在哪里配

**模型高级设置**控制供应商请求；**系统配置**控制工具调用/轮次预算及租户准入。两者独立，不是调大任意一项就能放开全部限制。

| 入口 / 配置键 | 默认/种子 | 含义与作用范围 |
|---|---|---|
| 模型高级设置 → 最大并发 `concurrency`、每分钟请求数 `rpm` | 读取模型实际配置 | 上游模型调用配额；异步生图在生成期间持续占用调用并发。由渠道所属域维护，引用共享渠道时不能在租户侧任意改写 |
| 模型高级设置 → `max_generation_outputs` | 新模型 1 | 单次供应商生成请求支持的最大输出张数，用于拆批；必须符合协议/厂商上限，不是用户总张数限制 |
| `IMAGE_GENERATION_BATCH_ENABLED` | `false` | 是否允许批量生图 `count` 参数；租户覆盖全局。关闭时显式传 `count` 会被拒绝，省略仍按单图处理 |
| `IMAGE_GENERATION_MAX_IMAGES_PER_CALL` | `8` | 开启批量后，每次生图工具调用张数上限，正整数 |
| `IMAGE_GENERATION_MAX_IMAGES_PER_TURN` | `8` | 同一消息/Turn 内所有文生图调用累计受理张数上限，正整数；拆成多次工具调用不能绕过 |
| `IMAGE_GENERATION_QUOTA_MODE` | `off` | `off` 关闭该套日额度准入；`observe` 计量并记录超限；`enforce` 拒绝超限。租户可覆盖全局模式 |
| `IMAGE_GENERATION_DAILY_TURN_LIMIT` | `20` | 当前租户内每用户每日生图 Turn 数 |
| `IMAGE_GENERATION_DAILY_LIMIT` | `50` | 当前租户内每用户每日成功图片数 |
| `IMAGE_USER_CONCURRENT_LIMIT` | `3` | 当前租户内每用户在途生图 Turn 数，不是模型 HTTP 调用并发 |
| `IMAGE_SYSTEM_DAILY_TURN_LIMIT` | `5000` | 当前租户所有用户共享的每日生图 Turn 数，**不是全平台总量** |
| `IMAGE_SYSTEM_DAILY_IMAGE_LIMIT` | `20000` | 当前租户所有用户共享的每日成功图片数，**不是全平台总量** |

例：工具请求 8 张，单调用/单轮预算均允许 8 张，而模型 `max_generation_outputs=4`，通常拆成 4+4 两个供应商请求；若单轮预算仅 4 张，这次请求会在预算校验阶段被拒绝，不会因为可拆批就自动放行。

日额度数值必须为非负 `int`，**0 表示禁止，不表示无限制**；在 `enforce` 模式下拒绝超限。每日按北京时间计量，日额度的 `resets_at` 为下一北京时间 00:00。租户额度跨正式/灰度共享，同名用户在不同租户分别统计。普通聊天、图片理解和图片编辑不纳入这套文生图日额度。

**生效例外**：日额度准入在事务中直接读取当前租户/全局原始配置，不依赖普通 system config 的 60 秒 TTL；开启后缺项、非法值或数据库失败会返回 `IMAGE_QUOTA_UNAVAILABLE`，不能用默认阈值解释为已放行。批量/单轮策略则需要核对执行快照，同轮已受理的张数预算不会因中途改配置而重新起算；失败/退款也不能作为拆分绕过单轮预算的手段。

`off` 不关闭批量张数限制、模型配额、审核或积分；切换模式不清空既有账本，已准入轮次继续结算。日成功图片额度与严格预占的单轮张数预算口径不同，不要把日额度理解为已对所有在途图片完成逐张预留。

#### C. 图片审核：只在全局系统配置维护

入口：**平台管理 → 查看租户选择默认/全局 → 系统配置**。审核配置读取全局数据库快照，不读取租户覆盖、执行面环境变量或 Worker 中的同名配置。

| 配置键 | 默认/范围 | 定位用途 |
|---|---|---|
| `IMAGE_MODERATION_ENABLED` | `false` | 审核总开关，仅影响新受理操作；历史操作沿用冻结策略 |
| `MODERATION_ENDPOINT`、`MODERATION_PROJECT_ID` | 地址/项目需按部署填写 | 审核服务 HTTPS Origin 与项目；地址不能带业务路径、查询参数或账号 |
| `MODERATION_IAM_ENDPOINT`、`MODERATION_IAM_DOMAIN_NAME`、`MODERATION_IAM_USERNAME`、`MODERATION_IAM_PASSWORD` | 按审核服务身份填写 | IAM 获取 Token 的地址与账号；密码读取不回显，按部署 SCC 约定处理 |
| `MODERATION_IAM_PROJECT_NAME` | 空 | 非空时按项目名称获取 Token，否则使用项目 ID；与实际项目核对 |
| `MODERATION_SOURCE_SIGNATURE` | 按审核服务接入约定 | 完整 Source-Signature 请求头值，敏感字段，不放入文档或日志 |
| `IMAGE_MODERATION_EVENT_TYPE` | `album` | 审核场景，必须是支持的枚举 |
| `IMAGE_MODERATION_CATEGORIES` | `["porn","terrorism","politics","image_text"]` | 非空、不重复的 JSON 数组；用于核对拒绝类别 |
| `IMAGE_MODERATION_TIMEOUT_SEC` | `8` 秒，范围 1–60 | 审核总超时 |
| `MODERATION_IAM_TIMEOUT_SEC` | `5` 秒，范围 1–60 | 获取 Token 超时，同时受审核总超时约束 |
| `MODERATION_TOKEN_REFRESH_SKEW_SEC` | `60` 秒，范围 0–3600 | Token 提前刷新窗口 |
| `IMAGE_MODERATION_MAX_INFLIGHT` | `2`，范围 1–32 | **每进程**审核并发，不是租户或全平台 QPS 配额；扩实例会改变总并发 |

问题诊断 → 异常事件 → 风控失败记录，先区分内容拒绝、审核服务异常和未知原因。生成已成功但审核失败，应继续查审核/IAM 链路；不应通过更换模型或重复生成来判断审核是否恢复。

#### D. 积分、用量和错误码对应关系

图片费率在 **积分管理 → 图片计费** 维护，生成与编辑按张分别定价；模型配置页维护协议和用途，不再维护价格。价格按「租户覆盖 → 全局 → 免费」解析，显式零表示免费，删除覆盖才恢复继承。图片理解使用 Token 费率。

`IMAGE_CREDIT_WRITERS_READY` 是受控发布就绪状态，`IMAGE_CREDIT_RATE_AUTHORITY`、`MODEL_CREDIT_RATE_REVISION` 是系统维护状态；出现「图片收费待就绪」时按图片费率迁移/发布流程检查全部相关写者，不能手动伪造就绪状态。费率缓存最迟 60 秒回源，已有操作的冻结费率及历史账单不因新价格重算。

| 错误/现象 | 哪里定界、哪里配 |
|---|---|
| `IMAGE_DAILY_TURN_QUOTA_EXCEEDED` / `IMAGE_DAILY_QUOTA_EXCEEDED` | 用户日 Turn / 日图片限额；核对对应 key 及 `used`、`limit`、`resets_at` |
| `IMAGE_CONCURRENT_LIMIT_EXCEEDED` | 用户在途生图 Turn 数；检查未终结轮次，不能仅调模型 `concurrency` |
| `IMAGE_SYSTEM_DAILY_QUOTA_EXCEEDED` | 当前租户共享日额度；用 `quota_dimension` 区分 Turn/图片。沿用 503，不代表一定是服务宕机 |
| `IMAGE_QUOTA_UNAVAILABLE` | 配额配置缺失/非法、数据库或归属不可用；先修复配置/依赖，不是简单增加日额度 |
| 「本条消息最多生成…」「未开启批量生图」 | 单轮张数预算或批量开关；与日额度模式分开检查 |
| 上游 401/403/429 | LLM 调用的原始响应及渠道身份；区分供应商鉴权/限流和本地日额度错误 |
| 已受理但结果未知、没有全部图片 | 按 `generation_request_id`、`operation_id`、上游任务 ID 追查提交、轮询、审核、下载、OBS/workspace 提交；未知提交不能直接重发生成 POST |

「用量统计 → 生图模型」按实际供应商生成 POST 计数，拆成两个批次计两次，不含轮询或工具调用次数。图片数为实际接受产出，未知/进行中不能算失败；该统计不是日额度账本。页签是否显示还取决于所选范围生效的图片能力开关，关闭能力不会删除旧记录。

补充交接：记录配置来源/租户、渠道所属域、模型引用、协议、请求张数、拆批数、`generation_request_id`、`operation_id` 和上游任务 ID。修改后核对新执行的实际输出、审核结果、用量与积分，并观察正式/灰度共享额度和审核并发。图片异步轮询及协议超时有独立实现，不能假设调整 `LLM_STREAM_*` 会改变生图等待时间。

已废弃的 `IMAGE_GENERIC_PROTOCOLS_READY`、`IMAGE_SYSTEM_CONCURRENT_LIMIT` 不再作为有效配置；不要用它们排障。具体实现可查 [日额度策略](../backend/app/services/image_generation_quota/policy.py)、[批量策略](../backend/app/services/multimodal/batch_policy.py)、[审核配置](../backend/app/services/multimodal/moderation_config.py)、[图片模型表单](../frontend/src/components/Admin/ImageModelModal.tsx)。

## 5. 给开发的代码与接口导航

诊断 API 前缀为 `/v1/workclaw/admin`。通过浏览器 Network 核对实际请求；参数、权限及响应以部署实例 `/docs` 和源码为准。

| 场景 | 只读 API 路径（接前缀） | 实现入口 |
|---|---|---|
| 运行监控 | `/runtime/snapshot`、`/runtime/history` | [admin.py](../backend/app/api/admin.py)、[RuntimeMonitorTab](../frontend/src/components/Admin/RuntimeMonitorTab.tsx) |
| 任务/风控查询 | `/diagnostics/tasks`、`/diagnostics/moderation` | [admin_observability.py](../backend/app/api/admin_observability.py) |
| 异常事件 | `/errors`、`/errors/stats`、`/errors/{event_id}` | [error_event_service.py](../backend/app/services/error_event_service.py) |
| LLM 调用 | `/llm-traces`、`/llm-traces/{trace_row_id}/content` | [llm_trace_service.py](../backend/app/services/llm_trace_service.py) |
| 时间线 | `/diagnostics/timeline` | [admin.py](../backend/app/api/admin.py)；需完整打点时核对 `include_events`，并限定 task/turn |
| 节点与日志 | `/nodes`、`/nodes/{instance_id}/logs` | [LogQueryBlock](../frontend/src/components/Admin/LogQueryBlock.tsx)、error_event_service |
| 系统配置 | `/system-configs` | [system_config_service.py](../backend/app/services/system_config_service.py)、[config.py](../backend/app/config.py) |
| 模型配置 | 以模型页实际请求为准 | [ModelConfigTab](../frontend/src/components/Admin/ModelConfigTab.tsx)、[configuration_service.py](../backend/app/services/model_config/configuration_service.py) |

执行面入口、网络/TLS、回调凭据与沙箱配置参见 [DocAgentRunService 部署](docagentrunservice-deployment.md)。新增 Trace 能力的迁移和历史样本限制参见 [运行监控与统一 Trace 打点](features/platform-operations-and-governance.md#运行监控与统一-trace-打点)；菜单存在不代表数据库迁移或采集部署已经完成。

## 6. 故障交接模板与结束标准

```text
现象/预期：
首次发生时间、时区、复现步骤：
影响范围：租户 / 用户 / 正式或灰度 / 实例数量
部署信息：控制面版本、执行面版本、runtime_domain、instance_id
关联信息：task_id、turn_id、trace_id、attempt_id、供应商请求 ID（如有）
最后成功点：时间、环节、证据
第一个异常点：时间、环节、错误码、证据
当前定界：负责模块；已排除项；仍需确认项
已采取措施：配置范围、原值、新值、生效方式、回退方式
验证结果：新任务/轮次、终态、制品、用量、性能与相关实例结果
证据附件：脱敏后的请求结果、诊断详情、两端日志、监控时间窗
```

结束标准：原问题可复现条件下已通过验证，相关任务状态、制品与用量一致；涉及跨实例/条带的问题有对应拓扑证据；未确认的未知结果与恢复事项有明确负责人。页面恢复、单机通过或重启后暂未复现，不能单独证明根因已解决。

## 7. 本文校核边界

本文仅新增排障导航，不修改 API、配置默认值、数据库结构、运行协议或 Redis/OBS 数据，无运行时性能开销，不需要迁移或任务排空。已对照当前仓库页面、接口、配置和日志实现；未连接生产环境，未执行正式/灰度多实例演练，不能据本文认定现网相关能力已经验收。
