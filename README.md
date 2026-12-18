<div align="center">

<!-- 项目 Logo / ASCII Art -->
<pre>
 ███████╗ ██████╗ ██████╗ ███████╗ █████╗ ████████╗
 ██╔════╝██╔═══██╗██╔══██╗██╔════╝██╔══██╗╚══██╔══╝
 █████╗  ██║   ██║██████╔╝█████╗  ███████║   ██║   
 ██╔══╝  ██║   ██║██╔═══╝ ██╔══╝  ██╔══██║   ██║   
 ██║     ╚██████╔╝██║     ███████╗██║  ██║   ██║   
 ╚═╝      ╚═════╝ ╚═╝     ╚══════╝╚═╝  ╚═╝   ╚═╝   
   ██████╗ ██╗   ██╗███████╗███████╗████████╗
  ██╔═══██╗██║   ██║██╔════╝██╔════╝╚══██╔══╝
  ██║   ██║██║   ██║█████╗  ███████╗   ██║   
  ██║▄▄ ██║██║   ██║██╔══╝  ╚════██║   ██║   
  ╚██████╔╝╚██████╔╝███████╗███████║   ██║   
   ╚══▀▀═╝  ╚═════╝ ╚══════╝╚══════╝   ╚═╝   
</pre>

<h1>Excel Database Query</h1>

<p><strong>企业级 Excel 数据库查询与导出平台</strong></p>
<p><em>Flask + Vue3 · 多数据库连接 · SSH隧道 · 智能匹配 · SQL模板 · 自动导出 · AI多Agent协作 · 代付流程编排</em></p>

<!-- 徽章 -->
<p>
  <img src="https://img.shields.io/badge/version-2.7.20-blue?style=flat-square" alt="version" />
  <img src="https://img.shields.io/badge/python-3.10+-yellow?style=flat-square&logo=python&logoColor=white" alt="python" />
  <img src="https://img.shields.io/badge/vue-3-green?style=flat-square&logo=vuedotjs&logoColor=white" alt="vue" />
  <img src="https://img.shields.io/badge/flask-black?style=flat-square&logo=flask&logoColor=white" alt="flask" />
  <img src="https://img.shields.io/badge/mysql-8.0-orange?style=flat-square&logo=mysql&logoColor=white" alt="mysql" />
  <img src="https://img.shields.io/badge/license-internal-red?style=flat-square" alt="license" />
</p>

<p>
  <a href="#-核心功能">核心功能</a> · 
  <a href="#-ai-功能">AI 功能</a> · 
  <a href="#-代付流程编排">代付流程</a> · 
  <a href="#-快速开始">快速开始</a> · 
  <a href="#-api-概览">API</a> · 
  <a href="#-技术栈">技术栈</a> · 
  <a href="#-变更日志">变更日志</a>
</p>

</div>

---

## ✨ 项目亮点

<table>
<tr>
<td width="50%">

### 🚀 核心能力
- **批量查询** — 上传 Excel，自动匹配 SQL 脚本，批量查询多库
- **数据导出** — 一键从数据库导出到 Excel
- **自动导出** — Cron 定时触发，支持邮件通知
- **SQL 模板** — Jinja2 语法，支持按月分表 UNION ALL

</td>
<td width="50%">

### 🛡️ 企业特性
- **多数据库** — MySQL / PostgreSQL / SQL Server
- **SSH 隧道** — 安全连接内网数据库
- **RBAC 权限** — 菜单 + 按钮级精细控制
- **智能匹配** — 文件名自动推荐查询选项

</td>
</tr>
<tr>
<td>

### 🤖 AI 智能
- 多 Agent 协作（执行者 + 监督者）
- Headroom 上下文压缩（节省 60-95% Token）
- AI 技能自动学习与保存
- 15+ 供应商 Logo 自动适配

</td>
<td>

### 💰 代付流程
- 可视化流程编排（拖拽节点）
- 条件流转 + 循环执行
- 失败即停（资金安全）
- 防重复执行 + 批次聚合

</td>
</tr>
</table>

---

## 🎯 核心功能

<details>
<summary><strong>📊 查询执行</strong> — 上传 Excel 文件，自动执行数据库查询</summary>

- 上传 Excel 文件，选择查询选项，自动匹配 SQL 脚本
- 三步流程：上传文件与选择查询任务 → 配置选项 → 执行查询；解析完成即可直接联动选择（标签 → 查询选项）
- 多文件上传：列一致的文件自动归为一组共同选择一次并合并为一个结果；列不一致时按列分组分别选择、逐文件独立执行
- 支持 `IN :value` 批量查询，自动分批执行
- 结果自动写回 Excel，支持多 Sheet
- 智能匹配：根据文件名自动推荐查询选项

</details>

<details>
<summary><strong>📤 导出任务</strong> — 直接从数据库导出数据到 Excel</summary>

- 基于导出选项配置参数，一键导出
- 支持多数据库联合查询合并结果
- 结果合并策略：合并 / 分离
- 支持列映射、主键更新

</details>

<details>
<summary><strong>⏰ 自动导出</strong> — Cron 定时触发导出任务</summary>

- Cron 表达式配置执行计划
- 支持邮件通知（附件 / 正文）
- 手动重发邮件功能
- 任务状态实时监控

</details>

<details>
<summary><strong>📝 SQL 模板</strong> — Jinja2 语法动态生成 SQL</summary>

- 按月分表场景：`SELECT * FROM transaction_{{ m }}`
- 支持日期范围、文本、数字变量类型
- 自动渲染并执行

</details>

<details>
<summary><strong>🧪 系统任务 API 占位符函数</strong> — 接口参数支持随机数、截取、哈希等函数</summary>

- 适用范围：系统任务「API 接口」类型的 API 地址、请求头、请求体、表单字段、加签密钥
- 生成类：`{{random(6)}}` 6 位随机数字（首位非 0）、`{{random(6, 'digits')}}` 允许前导 0、`{{random(8, 'alnum')}}` 字母数字、`{{random(8, 'hex')}}` 十六进制、`{{random_int(1000, 9999)}}`、`{{uuid()}}` / `{{uuid_hex()}}`、`{{timestamp()}}` / `{{timestamp_ms()}}`、`{{now('%Y%m%d%H%M%S')}}`
- 参数处理（管道 `{{param | 函数}}` 或调用 `{{函数(param, ...)}}`）：`left(6)` / `first(6)` / `take(6)` 前 N 位、`right(4)` / `last(4)` 后 N 位、`substr(0, 6)` 子串（起始可为负）、`upper` / `lower` / `trim` / `length`、`md5` / `sha256` / `base64` / `urlencode`、`default('x')`、`pad_left(6, '0')` / `pad_right(6, ' ')`、`replace('a', 'b')`
- 支持链式调用 `{{param | trim | left(6)}}` 与嵌套 `{{upper(substr(param, 0, 4))}}`；未知参数占位符保持原样，非法函数调用会明确报错
- 覆盖直连、SSH 跳板机、批量执行、AI 同步执行及混合工作流调用路径；前端参数配置区提供「查看全部函数」说明弹层

</details>

<details>
<summary><strong>🔗 系统任务动态参数来源</strong> — 执行前从 SQL 脚本或另一个 API 任务响应获取参数</summary>

- 适用：系统任务中的 API / 本地脚本类型，执行前先执行「参数来源」并注入动态参数；来源执行失败或无结果会中止主任务
- 两种来源类型：**SQL 脚本**（取查询结果第一行字段）或 **API 任务响应**（先执行所选 API 类型系统任务，可使用相同参数，再从其 JSON 响应中取字段）
- 字段映射：`直接映射` 或 `枚举映射`（来源值作为 key 匹配枚举选项，取实际值；未匹配时可设默认值）；API 响应字段支持点路径（如 `data.token`、`data.list.0.id`）
- 不配置映射时自动合并来源字段到同名任务参数；API 来源仅自动合并响应 JSON 第一层字段
- 来源 API 任务执行记录独立落库，可在执行历史中追溯；后端保存时校验来源任务存在且为 API 类型，并检测循环引用（A→B→A、自引用）
- **继续执行条件**：可为依赖 API 任务设置响应判断条件（如 `code == 0 and data.status == 'SUCCESS'`），支持点路径、`{{data.status}}`、比较符 `> >= == != < <= contains` 与 `and/or`（`&&/||`）；条件满足才继续执行当前任务，不满足则**不发送请求**，执行状态标记为「已跳过」（`skipped`）并记录条件表达式与响应字段当前值作为跳过原因（详情页、执行列表悬停、进度弹窗均可见，来源任务自身被跳过时也会链式传递跳过原因）
- **依赖 API 参数传递**：执行当前任务时传入的参数中，与来源任务同名的参数会自动传给来源任务；来源任务只接收它`参数配置`中声明的参数，以及其请求地址/请求头/请求体/表单字段/加签密钥/参数来源 SQL 中占位符或 `:param` 引用的参数，避免携带无关参数；来源任务自身配置的参数来源（SQL 脚本/API 任务）同样参与补全
- 列表「参数来源」列以「脚本获取 / API获取」标签区分，并提示对应来源名称

</details>

<details>
<summary><strong>⏯️ 系统任务批量执行断点续跑</strong> — 报错中断后从断点继续，不重跑已完成记录</summary>

- 逐行落盘断点：每处理完一行参数，先把该行的输入列、结果列与状态写入断点文件（JSONL，`batch.checkpoint_file`），再推进批次已处理行数并提交
- 失败/中断/进程重启后：在「批量任务」列表或详情中点击「续跑 / 从第 N 行续跑」，从 `processed_rows + 1` 行继续执行，已完成行**不会重新请求**，其执行记录与结果保持原样
- 结果完整性：续跑前先从断点重建前面已完成行的输出与结果列，全部行处理完后统一生成最终 Excel，前面已完成行的结果不会丢失
- 跳过与失败行保留：已完成行中的失败/跳过状态与原因会原样保留在最终结果中；本次中断所在行会重新执行
- 断点安全：读取断点时自动截断上次异常遗留的未提交尾行，校验断点行数与已处理行数一致；断点缺失/损坏/不完整时拒绝续跑并给出明确原因
- 状态识别：进程重启后遗留的「执行中」批次不再被误判为仍在运行，可直接续跑；真正运行中的批次拒绝重复续跑；成功后自动清理断点文件，删除批次时同步清理结果与断点文件

</details>

<details>
<summary><strong>🧩 个性插件</strong> — 右侧插件坞，管理员授权 + 个人自由配置</summary>

- 内置插件：时钟、黄历、天气、支付圈新闻、系统待办、自定义贴图、自选股行情
- 管理员在「角色管理」按角色授权，用户在「个人中心 → 个性插件」勾选、排序、配置参数
- 未授权的插件不会出现在个人中心与右侧插件坞（切换账号/权限变更后自动重新校验）
- 支付圈新闻默认聚合移动支付网，覆盖支付牌照公司动态、银联/央行政策披露与支付上下游资讯；新闻源仅管理员可在「系统配置 → 个性插件」调整，普通用户不可修改
- 天气走 Open-Meteo、新闻走后端支付行业源聚合、行情走腾讯接口，统一由后端代理并缓存
- 插件坞可折叠且记忆状态；新增插件只需在后端 `WIDGETS` 与前端 `widgetRegistry` 各注册一次

</details>

<details>
<summary><strong>🔀 混合工作流</strong> — 画布拖拽编排任意任务，一键运行并动画展示流程</summary>

- 节点即能力：查询任务、导出任务、系统任务、信息查询、邮件通知、查询日志、生成文件、审批、条件判断、延时、开始/结束
- 画布编排：左侧节点面板拖拽/点击添加，拖动节点移动位置，拖拽端口连线，支持缩放、删除
- 画布交互：空白处左键拖拽平移画布（未拖动视为点击空白清空选中）、`Ctrl/Shift + 左键拖拽` 框选节点、`Alt + 左键` 或中键平移、滚轮缩放
- 上下文流转：`{{节点ID.字段}}` / `{{inputs.参数名}}` 在节点间传递参数与结果
- 条件分支：`> < >= <= == != contains` 与 `and/or`，条件节点按 `true/false` 走不同分支
- 审批节点：指定审批人（人工暂停 `waiting_approval`，审批后恢复）或 AI 督查员（按提示词与上下文自动判定通过/拒绝）
- 运行可视化：节点实时状态（执行中/成功/失败/待审批）、连线高亮、进度与执行记录详情
- AI 直接生成：AI 对话/Agent 可挂配 `list_workflow_resources` 与 `create_workflow` 工具，用自然语言直接生成可编辑的工作流
- 节点自循环：业务任务节点（查询/导出/系统任务/信息查询/邮件/日志/生成文件）可配置 `config.loop`——启用开关、最大循环次数（1-100）、循环跳出条件（与条件节点同语法）与每次间隔秒数（0-60）；开始/结束/条件/延时/审批等控制类节点不支持。节点执行完成后判断跳出条件：为真或达到最大次数则继续后续节点，否则重复执行本节点，画布上以虚线自循环弧与「循环 ≤N」标签展示，次数按本次运行累计

</details>

---

## 🤖 AI 功能

<table>
<tr>
<td width="25%">

**🧠 多 Agent 协作**

执行者负责执行工单任务，监督者审查结果并打分（0-100），循环协作直到验收通过。

- 最大协作轮数可配置（1-20 轮）
- 监督者可授权「确认执行」
- 协作日志时间线展示
- 裁决 fail-closed：空输出/解析失败/未知文本一律「待人工」，不会默认通过；风险工具门禁解析失败默认不执行；轮次耗尽的强制结束不等于验收通过

</td>
<td width="25%">

**🔀 大小模型协作路由**

路由策略支持开启"大小模型协作"：大模型负责推理分析（查询、多步推理），小模型负责整理最终输出；简单问答（问候、闲聊）由小模型一步完成，无需调用大模型。支持自定义大/小模型列表，留空自动按模型名（mini/flash/lite等）分类。

</td>
<td width="25%">

**🗜️ Headroom 上下文压缩**

智能识别内容类型，应用针对性压缩策略：

| 内容类型 | 策略 | 节省率 |
|---------|------|--------|
| JSON 数组 | SmartCrusher | 70-90% |
| 日志 | LogCompressor | 85-95% |
| 代码 | CodeCompressor | 40-70% |
| 文本 | TextCrusher | 30-60% |

</td>
<td width="25%">

**🎨 AI 模型 Logo 自动适配**

内置 15+ 主流供应商 Logo：

OpenAI · Anthropic · Google · Azure · DeepSeek · Moonshot · Zhipu · 百度 · 阿里 · 腾讯 · 商汤 · OpenRouter · Poolside · Nemotron · ox-alpha

未知品牌自动通过 DuckDuckGo Favicon 获取。

</td>
</tr>
</table>

### 💬 AI 对话特性

| 特性 | 说明 |
|------|------|
| **大小模型协作** | 大模型负责推理分析（查询/多步推理），小模型负责整理输出；简单问答小模型一步完成 |
| **插话/排队** | 🛑 立即停止并采纳 · ⚡ 插话发送 · 🕐 排队发送 |
| **技能保存** | AI 自动保存用户要求的 SKILLS/规则 |
| **用户感知** | AI 感知用户角色，区别尊称 |
| **排队编辑** | 排队中消息支持行内编辑 |
| **后续操作建议** | 监督者复核通过后，输入框下方以置灰胶囊展示 2-4 条后续操作建议，点击直接发起下一轮对话 |

---

## 💰 代付流程编排

```
┌─────────┐    ┌─────────┐    ┌─────────┐    ┌─────────┐
│  节点A   │───▶│  节点B   │───▶│  节点C   │───▶│  完成   │
│  代付    │    │  验证    │    │  通知    │    │  ✅    │
└─────────┘    └─────────┘    └─────────┘    └─────────┘
                    │
                    ▼ 失败
               ┌─────────┐
               │  停止   │
               │  ❌    │
               └─────────┘
```

- **流程模板管理** — 卡片式节点配置，支持拖拽排序
- **条件流转** — 基于节点响应字段值判断（eq/neq/contains/gt/lt/success/fail）
- **循环执行** — 支持多退出条件（AND/OR 逻辑）
- **失败即停** — 资金安全保障，节点失败立即停止
- **防重复执行** — 多重安全检查（状态/时间/运行记录/调度防重入）
- **通知模板** — 统一管理，流程编排时下拉选择
- **可视化走势** — 横向排列展示流程节点，实时查看执行进度

---

## 📁 项目结构

```
excel-database-query/
├── backend/                    # Flask 后端
│   ├── app/
│   │   ├── models/            # 数据模型（33 张表）
│   │   ├── routes/            # API 路由（30+ 模块）
│   │   ├── services/          # 业务服务
│   │   └── utils/             # 工具类
│   ├── config.yaml            # 应用配置
│   └── requirements.txt       # Python 依赖
├── frontend/                   # Vue3 前端
│   ├── src/
│   │   ├── views/             # 页面（30+ 页面）
│   │   ├── components/        # 公共组件
│   │   ├── stores/            # Pinia 状态管理
│   │   └── utils/             # 工具函数
│   └── package.json
├── database/
│   └── init.sql               # 数据库初始化脚本
└── docs/                       # 项目文档
```

---

## 🚀 快速开始

### 环境要求

| 依赖 | 版本 | 说明 |
|------|------|------|
| Python | 3.10+ | 后端运行环境 |
| Node.js | 18+ | 前端构建环境 |
| MySQL | 8.0+ | 元数据存储 |

### 1️⃣ 后端启动

```bash
cd backend

# 创建虚拟环境
python -m venv .venv
# Windows
.venv\Scripts\activate
# Linux/Mac
source .venv/bin/activate

# 安装依赖
pip install -r requirements.txt

# 修改配置
# 编辑 config.yaml，配置数据库连接、密钥等

# 启动服务
python run.py
```

### 2️⃣ 前端启动

```bash
cd frontend

# 安装依赖
npm install

# 开发模式
npm run dev

# 生产构建
npm run build
```

### 3️⃣ 默认账号

| 用户名 | 密码 | 角色 |
|--------|------|------|
| `admin` | `admin123` | 超级管理员 |

---

## ⚙️ 配置说明

```yaml
# config.yaml
server:
  host: "0.0.0.0"
  port: 5000
  debug: true

database:
  host: "localhost"
  port: 3306
  name: "excel_query_db"
  username: "root"
  password: "123456"

security:
  secret_key: "your-secret-key"
  jwt_secret_key: "your-jwt-secret-key"
  encryption_key: "your-encryption-key-32-bytes-long!"

smart_match:
  enabled: true
  direct: false  # true 时匹配到直接执行并下载
```

---

## 📡 API 概览

| 模块 | 路径 | 说明 |
|------|------|------|
| 认证 | `/api/auth/*` | 登录、验证码 |
| 数据库 | `/api/databases/*` | 数据库连接 CRUD、测试连接 |
| SSH | `/api/ssh/*` | SSH 配置 CRUD |
| 查询选项 | `/api/scripts/*` | 查询/导出选项 CRUD、模板渲染 |
| 查询执行 | `/api/query/*` | 查询执行、智能匹配、SSE 状态 |
| 导出执行 | `/api/export/*` | 导出执行 |
| 自动导出 | `/api/auto-export/*` | 自动导出任务 CRUD |
| 用户 | `/api/users/*` | 用户 CRUD、管理员设置用户头像 |
| 角色 | `/api/roles/*` | 角色 CRUD、权限分配 |
| 日志 | `/api/logs/*` | 登录日志、操作日志查询与清空 |
| AI | `/api/ai/*` | AI 模型、技能、对话 |
| Agent | `/api/agents/*` | AI Agent 管理 |
| 开放 API | `/api/open-api/*` | OpenAI 兼容端点 |
| 代付流程 | `/api/pay-flow/*` | 流程模板、执行记录 |
| 工单 | `/api/tickets/*` | 工单管理 |
| 个性插件 | `/api/widgets/*` | 插件清单、用户配置、天气/RSS/行情/待办/贴图 |
| 混合工作流 | `/api/workflows/*` | 工作流 CRUD、能力清单、一键运行、执行记录、审批/取消 |

---

## 🛠️ 技术栈

<div align="center">

| 层级 | 技术 | 说明 |
|------|------|------|
| **前端** | ![Vue](https://img.shields.io/badge/Vue-3-42b883?style=flat-square&logo=vuedotjs&logoColor=white) ![Vite](https://img.shields.io/badge/Vite-5-646CFF?style=flat-square&logo=vite&logoColor=white) ![Element+](https://img.shields.io/badge/Element+Plus-2.x-409EFF?style=flat-square) | 响应式管理界面 |
| **后端** | ![Flask](https://img.shields.io/badge/Flask-3.x-000000?style=flat-square&logo=flask&logoColor=white) ![SQLAlchemy](https://img.shields.io/badge/SQLAlchemy-2.x-D71F00?style=flat-square) | RESTful API 服务 |
| **数据库** | ![MySQL](https://img.shields.io/badge/MySQL-8.0-4479A1?style=flat-square&logo=mysql&logoColor=white) | 元数据存储 |
| **AI** | ![OpenAI](https://img.shields.io/badge/OpenAI-兼容-412991?style=flat-square&logo=openai&logoColor=white) | 多模型支持 |
| **部署** | ![Docker](https://img.shields.io/badge/Docker-2496ED?style=flat-square&logo=docker&logoColor=white) ![Nginx](https://img.shields.io/badge/Nginx-009639?style=flat-square&logo=nginx&logoColor=white) | 容器化部署 |

</div>

---

## 📋 SQL 模板功能

查询选项和导出选项支持 SQL 模板模式，使用 Jinja2 语法动态生成 SQL。

### 使用场景

按月分表的场景，需要查询最近 12 个月的数据并 UNION ALL：

```jinja2
{% for m in months %}
SELECT * FROM transaction_{{ m }}
WHERE merchant_id = :value
{% if not loop.last %} UNION ALL {% endif %}
{% endfor %}
```

### 模板变量类型

| 类型 | 说明 | 配置项 |
|------|------|--------|
| `date_range` | 生成日期列表 | period(month/year/day), count, direction(past/future), format, offset |
| `date` | 日期参数 | default(today/now/yesterday/first_day_of_month/last_day_of_month), format |
| `text` | 文本参数 | default |
| `number` | 数字参数 | default |

### 变量来源

每个模板变量可设置「变量来源」，来源为 `param` 时可直接复用脚本「参数配置」中已定义的导出参数，由用户在查询/导出执行页填写参数值后自动注入模板变量：

| 来源 | 说明 |
|------|------|
| `auto`（配置参数生成） | 按变量类型与配置自动生成取值（如按周期生成日期列表、按默认值填充文本/数字），无需用户输入 |
| `param`（取自执行参数） | 复用脚本「参数配置」中已定义的参数：选择参数，范围参数（range）可进一步指定取「整体值 / 起始值 / 结束值」，执行时以用户填写的参数值渲染模板 |

模板变量通过 `param`（绑定的参数名）与 `param_part`（`start` / `end`，仅范围参数按起始/结束拆分时才需要）两个字段绑定参数：

- 普通参数：直接取该参数值；
- 范围参数拆分为两个变量（如「起始时间」+「结束时间」）：分别绑定同一参数的 `start` / `end`，执行时自动取日期范围拆分后的 `{参数名}_start` / `{参数名}_end` 值，
  也兼容参数值为数组或 `"开始,结束"` 字符串的形态。

执行流程为：先完成参数归一化（含日期范围拆分）→ 再用归一化后的参数渲染 Jinja2 模板 → 最后进行 `{{param}}` / `:param` 占位替换。脚本管理中预览模板时，会为「取自执行参数」的变量注入占位值，便于查看 SQL 结构。

> 信息查询（lookup）脚本同样支持 SQL 模板模式：启用模板后执行时取 `sql_template`（而非 `sql_text`），"来源=参数"的模板变量直接引用用户在参数对话框中填写的值。若某个 `text` / `number` 变量绑定的参数未填写，引擎**不会**回退使用变量的默认值（默认值多为预览示例，回退会让空参数变成固定过滤条件），而是交由模板自身的 `{% if %}` 或 `default` 过滤器处理——因此模板中建议写成 `{% if id_card %}AND mi.id_card = '{{ id_card }}'{% endif %}` 这类可选条件。

---

## 📝 变更日志

<details>
<summary><strong>📦 v2.6.x — 多Agent协作增强</strong></summary>

| 日期 | 版本 | 内容 |
|------|------|------|
| 2026-12-18 | v2.7.20 | 系统任务**批量执行支持断点续跑**：① **模型** `system_task_batches` 新增 `checkpoint_file`（String(500)），记录该批次断点文件路径；② **逐行断点** 每行处理完先把该行的输入列、结果列、执行状态与错误信息整理为输出行并追加写入 JSONL 断点文件（flush + fsync），再更新 `processed_rows/success_count/failure_count/progress` 并提交，异常中断后可精确恢复已完成行；③ **断点恢复** 新增 `_load_checkpoint`：读取前 `processed_rows` 行重建输出行、结果列顺序与成功/失败计数，自动截断异常遗留的未提交尾行，断点文件缺失/损坏/不完整时拒绝续跑；新执行自动清理旧断点，全部完成后统一写结果 Excel 并清理断点文件；④ **续跑接口** 新增 `POST /api/system-tasks/batch/<batch_id>/resume`：校验权限/参数文件/断点文件，拒绝已完成与真正运行中的批次，将批次置为 pending 后异步从断点继续；列表与详情返回 `can_resume`；列表/详情/删除相关接口补齐断点信息与断点文件清理；⑤ **卡片/列表** 列表与详情显示「续跑 / 从第 N 行续跑」按钮（带确认提示与进度流重连）；⑥ **中断定位** 失败时保留当前进度并在错误信息前标注「第 N 行处理中断」，不再把进度强行置为 100%；新增进程内 `_running_batches` 集合识别进程重启后遗留的“假运行中”批次并允许续跑，同时阻止真实运行中批次被重复启动；⑦ 失败/跳过行的状态与原因原样保留在最终结果，续跑从 `processed_rows + 1` 行继续，已完成行不重跑。后端 `py_compile`、前端 `vite build` 通过；断点加载/截断遗留尾行/不完整与缺失报错用例通过 |
| 2026-12-18 | v2.7.19 | 系统任务依赖 API 参数来源支持**继续执行条件与跳过**，并明确**依赖任务参数传递**：① **模型** `system_tasks` 新增 `param_source_condition`（TEXT，自动迁移加列），`to_dict()` 输出；② **条件判断** 新增 `backend/app/utils/response_condition.py`（与工作流条件同语法，手写解析不使用 eval）：支持响应字段点路径（`code`、`data.status`、`data.list.0.id`）与 `{{data.status}}`、比较符 `> >= == != < <= contains`、逻辑 `and/or`（`&&/||`）、字面量与真值判断；上下文为来源 API 的原始 JSON 响应并附加 `status_code`；条件不满足时当前任务不发请求，`_execute_api` / `execute_api_sync` 将其执行记录标记为 `skipped`，写入 `result_data.skip_reason` 与 `error_message`，日志记录表达式及引用字段当前值（如 `data.status=FAILED`），来源任务自身被跳过时链式传递原因；③ **参数传递** 新增 `_build_api_source_input_params`：来源任务只接收其 `params_config` 声明的参数及请求模板/参数来源 SQL 中 `{{param}}`、`:param` 引用的参数，同名从当前任务执行参数取值传递，避免把无关参数发送给来源 API；④ **状态贯通** SSE 终态包含 `skipped`；工作流等待系统任务、工单批量执行、任务面板终态均识别 `skipped`；AI 同步执行结果返回 `skipped` 与 `skip_reason`；批量执行结果行「执行状态」对跳过行写「跳过」并附原因；前端执行列表/详情/进度弹窗新增「已跳过」标签、跳过原因提示与悬停原因，任务徽标/通知中心状态映射补充；⑤ **配置与校验** 路由保存校验并持久化 `param_source_condition`（仅 API 来源保留，切回 SQL 自动清空），编辑页新增「继续执行条件」输入框与语法说明。后端 `py_compile`、前端 `vite build` 通过；条件表达式 27 组用例、依赖参数过滤、条件跳过原因、条件满足映射、跳过状态落库用例全部通过 |
| 2026-12-18 | v2.7.18 | 系统任务**参数来源支持 API 任务响应**：① **模型** `system_tasks` 新增 `param_source_type`（`sql`/`api`）与 `param_source_api_task_id`（自引用外键），启动自动迁移加列；`to_dict()` 输出来源类型；② **执行链路** `_resolve_param_source` 按来源类型分流——SQL 分支保持原逻辑，新增 `_resolve_param_source_from_api`：先创建并执行来源 API 任务的执行记录（可传入当前任务参数，支持 SSH 跳板机/签名/占位符/枚举映射等既有能力），再从其原始 JSON 响应用点路径（如 `data.token`、`data.list.0.id`）提取字段映射到目标参数；未配置映射时自动合并响应第一层字段；来源失败或无结果时中止主任务；③ **循环保护** 执行时携带已访问任务 ID 链路，接口保存时同样校验来源任务为启用/API 类型且禁止自引用与循环引用；④ **公共逻辑** 抽取 `_extract_source_field`、`_stringify_source_value`、`_apply_source_mapping_item` 供 SQL/API 两种来源共用（枚举映射、默认值、dict/list 转 JSON、bool 转 true/false、None 转空串）；⑤ **路由** 新增 `_resolve_param_source_payload` 统一校验 create/update，列表与详情返回 `param_source_api_task_name`；⑥ **前端** 参数来源区新增「SQL脚本 / API任务响应」类型切换与 API 任务下拉（排除当前编辑任务自身），映射输入提示与文案随类型切换，列表标签区分「脚本获取 / API获取」，执行对话框提示同步区分。后端 `py_compile`、前端 `vite build` 通过；字段提取/映射/自动合并/循环检测/失败传播/路由分流用例全部通过 |
| 2026-12-18 | v2.7.17 | 系统任务 **API 类型参数占位符支持函数**：新增 `backend/app/utils/placeholder_functions.py` 安全渲染器（手写解析器，不使用 eval），支持在 API 地址、请求头、请求体、表单字段、加签密钥中使用 `{{函数}}` 与 `{{param | 函数}}` 两种写法。① **生成类**：`random(n)` / `random_num(n)` 生成 n 位随机数字（首位非 0），`random(n, 'digits' | 'alnum' | 'alpha' | 'alpha_lower' | 'alpha_upper' | 'hex' | 'hex_upper')`、`random_digits(n)`、`random_str(n)`、`random_int(min, max)`、`uuid()`、`uuid_hex()`、`timestamp()`、`timestamp_ms()`、`now(fmt)`；② **参数处理**：`substr(start, length?)`、`left/first/take(n)`、`right/last(n)`、`upper`、`lower`、`trim`、`length`、`md5`、`sha256`、`base64`、`urlencode`、`default(fallback)`、`pad_left/pad_right(width, fill)`、`replace(old, new)`，支持链式 `|` 与嵌套调用；③ **兼容与安全**：普通 `{{param}}` 行为不变，未知参数占位符保持原样，参数名含点/横线/中文时优先精确匹配，非法函数调用抛出明确错误；④ **接入范围**：`_prepare_api_request`（直连/SSH/批量）、`execute_api_sync`（AI 同步执行）、`_resolve_sign_secret`（加签密钥）统一走渲染器，请求头也支持占位符替换并正确从 query 参数中去重；无参数时生成类占位符仍可渲染。⑤ **前端**：系统任务参数配置区新增占位符函数提示与「查看全部函数」弹层。渲染器用例（随机数/截取/哈希/链式/嵌套/未知占位符保留/非法函数报错）与 `_prepare_api_request` 集成用例全部通过，后端 `py_compile`、前端 `vite build` 均通过 |
| 2026-11-25 | v2.7.16 | AI 对话**最大工具调用轮次改为按 Agent 配置**：原先 `ai_routes.py` 中硬编码 `MAX_TOOL_ROUNDS = 8`，现新增 `ai_agents.max_tool_rounds` 字段（默认 8，范围 1-50，启动时自动加列并回填默认值），流式对话创建工具循环时读取当前 Agent 配置（未指定 Agent 时回退默认 Agent，再回退 8）；Agent 管理界面新增「最大工具调用轮次」输入项（1-50，仅整数），创建/更新接口校验该字段，非法或越界回退默认 8。后端 `py_compile`、前端 `vite build` 均通过 |
| 2026-11-25 | v2.7.15 | 监督者裁决全面改为 fail-closed，修复误批路径：① 新增 `_extract_first_json_object` 花括号配平扫描替代贪婪正则 `\{[\s\S]*\}`（贪婪会从首个 `{` 吞到最后一个 `}`，遇多段 JSON/正文花括号直接解析失败），截断或解析失败返回 None；② 对话复核 `_parse_verdict` 默认值由 approved 改为 flag_human，空输出/截断 JSON/未知文本/格式错误均转人工，approved 只能来自合法 JSON 的 verdict 字段，关键词兜底仅保留转人工与返工方向；③ 风险门禁 `_parse_tool_eval` 只接受布尔 `approved`，修复 `bool("false")==True` 及裸 `approved` 关键词命中截断串 `{"approved": false` 导致误放行的问题，解析失败默认不执行；④ 复核调用异常不再「按通过处理」，改为写 flag_human 复核记录并发 flagged 事件；⑤ 工单文本验收改为「开头标记优先 + 否定优先」（修复"未通过验收"命中"通过验收"被自动关闭），无有效裁决保持原状态转人工；⑥ 强制收尾语义修正：`_finalize_processed(force=True)` 不再写"已通过监督者验收"，轮次耗尽强制结束追加 `【未验收·轮次耗尽】` 标记并改发"待核实"通知；⑦ 前置评估由子串包含改为开头标记匹配，避免"尚未执行完成，需要验收"被误判。后端 `py_compile` 通过，解析器契约用例全部通过 |
| 2026-11-24 | v2.7.14 | 查询任务**去掉独立的「选择查询选项」步骤**，流程由 4 步精简为 3 步：① 上传文件与选择查询任务 → ② 配置选项 → ③ 执行查询。文件解析完成后即在上传区下方显示「选择查询任务」，无需再点下一步；同时支持**同列文件按组合共用一次选择**——按已勾选工作表的列签名（忽略大小写/空格/顺序）自动分组，列一致的文件归为一组只选一次，列不一致时每组分别选择，组内选择自动同步到全部文件；切换标签自动清理不属于新标签的已选项，提供「全选 / 全不选」；勾选工作表变化导致分组变化时自动重新预填智能匹配结果，减少上传后的一次额外点击。前端 `vite build` 通过，后端未改动 |
| 2026-11-24 | v2.7.13 | 查询任务逐文件模式下，选择查询选项改为**「标签 → 查询选项」二级联动**：每个文件先在左侧单选查询任务标签（来自当前用户可见查询选项的 `tag`，无标签的归入「未分类」），再在右侧多选该标签下的查询选项，并提供「全选 / 全不选」；未选标签时查询选项下拉禁用；切换标签会自动移除不属于新标签的已选项；智能匹配预填时会自动定位到匹配脚本所属标签并选中该脚本。单文件与统一模式流程不变。前端 `vite build` 通过，后端未改动 |
| 2026-11-24 | v2.7.12 | 查询任务新增**逐文件独立查询模式**：当上传多个文件且解析到的列不一致时，流程自动切换——① 步骤二不再统一选择查询选项，而是为每个文件单独下拉选择要执行的查询选项（默认预填智能匹配结果，可多选）；② 步骤三按文件分别配置参数列、是否自动新建工作表及列映射（每个文件使用自己解析到的列，独立自动映射）；③ 执行时每个文件独立提交一个查询任务并行执行，进度区按文件展示状态、进度与「下载结果」，每个文件各产出一个结果文件，无匹配数据时提示未生成文件，支持「终止全部任务」与「重新执行」。单文件，或多个文件列一致（列签名忽略大小写/空格/顺序）时保持原流程：统一选择查询选项、统一配置，最后合并为一个结果文件。前端 `vite build` 通过 |
| 2026-11-24 | v2.7.11 | 修复多文件上传的两处体验问题：① **解析状态卡住**——查询任务解析完成后仍是「解析中」，需点击页面才刷新；原因是解析过程中修改的是原始对象，未触发 Vue 响应式更新，现改为 `reactive()` 包装文件条目，解析中/工作表列表/已选数量实时更新；② **重复文件去重**——查询任务按「文件名 + 大小」拒绝重复添加，AI 对话附件与工单附件同样去重（含同一批多选中正在上传的文件，用 pending 集合避免并发绕过）。前端 `vite build` 通过 |
| 2026-11-24 | v2.7.10 | 查询任务与 AI 对话支持**多文件上传、多文件解析**：① **查询任务** 上传区改为多选（`.xlsx/.xls`），每个文件独立调用 `upload-info` 解析，解析结果按文件折叠展示（文件名、大小、工作表数量/已选数量、解析状态），文件多时解析区限高滚动并可一键全部展开/收起；每个文件内可勾选参与任务的工作表（支持全选/取消全选），并可单独移除某个已上传文件或清空全部；参数列与列映射的可选列改为所有已选工作表的列名并集；② **后端多文件合并** 新增 `ExcelService.merge_workbooks()`，`POST /api/query/execute` 支持 `files` 多文件与 `file_selected_sheets`（按文件序号提交勾选的工作表），执行前仅把勾选的工作表合并为一个工作簿再走既有查询流程，未勾选时使用文件内全部工作表，单文件流程保持兼容；③ **AI 对话** 附件按钮支持多选，附件区以列表展示多个已上传文件（行数/列数或类型/大小），可单独移除；发送消息时逐个文件生成解析描述与文件气泡，非表格文件仍走 `parse_uploaded_file`，智能匹配仅在单个表格附件时触发；④ **工单附件** 保持多选上传并按附件逐条关联，无改动。后端 `py_compile`、前端 `vite build` 均通过 |
| 2026-11-23 | v2.7.08 | 修复系统任务**批量执行进度条不更新、执行完成后弹窗卡死**：① **根因** 批量执行进度 SSE 流（`/api/system-tasks/batch/<batch_id>/stream`）在同一只读事务中循环轮询，而 MySQL 默认隔离级别为 `REPEATABLE READ`，整个流始终读取开始时的快照，导致进度与状态永不更新，前端进度条停在 0%、永远收不到终态事件；现改为每次轮询前 `db.session.rollback()` 结束上一轮事务，单任务执行流（`/executions/<id>/stream`）同步修复；② **长任务适配** 取消「空闲 300 秒推送 timeout」的强制中断逻辑，改为每 10 秒发送心跳事件（`type=ping`），长任务可持续观察进度；③ **前端弹窗重做** 进度弹窗始终显示关闭按钮，新增「已耗时」计时、连接状态标签（新增 `timeout/disconnected` 文案）、运行提示条；运行中提供「后台运行（关闭窗口）」按钮，关闭后任务继续在后台执行并提示可到「批量任务」列表查看；④ **断线自愈** 增加 45 秒无消息的看门狗与 3 秒自动重连（最多 60 次），重连失败才标记「连接中断」并允许关闭；执行完成后自动刷新列表、更新标题为「批量执行完成/失败/已取消」并展示下载按钮；⑤ 「批量任务」列表为 `pending/running` 批次新增「进度」按钮，刷新页面后可重新打开进度弹窗。后端 `py_compile`、前端 `vite build` 均通过 |
| 2026-11-20 | v2.7.07 | 修复批量执行**枚举参数固定值下拉未生效**：上一版仅读取参数自带的 `options`，而引用全局枚举（`enum_ref`）的参数在保存时 `options` 会被清空，导致条件不成立仍显示文本框。新增 `resolveEnumOptions(p)`，按「`enum_ref` 从全局枚举取选项 → 参数自带 `options`」的顺序解析，`handleBatchTaskChange` 改用它；枚举参数现在能正确渲染为下拉选择 |
| 2026-11-20 | v2.7.06 | 系统任务批量执行**枚举参数固定值改为下拉选择**：批量执行对话框的字段映射表中，`type=enum` 且未配置 `enum_source_param`（非自动映射）的参数，在「映射文件列」未选择时，「固定值」列改为下拉框，选项直接取自参数配置里的 `options`（`label/value`），支持清空与检索；已选择映射列时下拉框禁用并提示「已使用映射列」，自动映射（`enum_source_param`）与无枚举选项的参数仍保持文本输入。枚举参数默认值不再强制转字符串，避免数字型选项与下拉值类型不匹配；必填校验改为显式判空，允许 `0` 这类合法值。前端 `vite build` 通过 |
| 2026-11-19 | v2.7.05 | 系统任务新增**批量任务管理页**（查看进度/详细情况、下载结果文件、管理批量记录）：① **列表接口** `GET /api/system-tasks/batches` 支持 `page/page_size（1~100）/status/keyword/system_task_id` 查询，`keyword` 模糊匹配批次ID与参数文件名，非管理员仅能查看自己创建的批次；返回 `system_task_name`、`created_by_name`、`output_file_name`、`output_exists`，列表不返回完整日志以减小响应体；② **删除接口** `POST /api/system-tasks/batches/delete` 接收 `batch_ids`，非管理员只能删除自己的记录，`pending/running` 状态拒绝删除并计入 `skipped`，删除记录时同步清理结果文件，返回 `deleted/skipped`；③ **前端新标签页** 系统任务页新增「批量任务」标签：关键字/状态筛选、刷新、批量删除（权限 `system_task:delete_log`）、批次ID/任务名/状态/进度条（已处理/总行数·成功·失败）/创建人/创建时间/操作列；有 `pending/running` 批次时每 3 秒自动刷新列表并显示提示，离开页面自动清理定时器；④ **详情抽屉** 展示批次信息、行数统计、参数文件、时间线与错误信息，字段映射表合并 `param_mapping` 与 `params_defaults` 展示「文件列/固定值」，并渲染带级别着色的执行日志（`info/warning/error/success`），底部提供结果文件下载（无输出文件时禁用）；⑤ **下载复用** 列表/详情/进度对话框统一走 `GET /api/system-tasks/batch/<batch_id>/download`。后端 `py_compile` 与 `create_app()`（确认 `/batches`、`/batches/delete` 路由注册）、前端 `vite build` 均通过 |
| 2026-11-19 | v2.7.04 | 系统任务批量执行 **SSH 远程 API 任务性能优化**：配置了跳板机的 API 任务不再逐行建立 SSH 连接，而是先在本地为每行构造 curl 命令（复用既有签名/请求构造逻辑，敏感头脱敏预览写入执行日志），按「单批 ≤10 条且总命令字符数 ≤2000」分批打包，一次 SSH 连接内通过跳板机在目标机批量执行；每条 curl 用随机 token 的起止标记包裹并回传退出码，按标记切分后逐条解析状态码/耗时/响应体，再复用 `_finalize_api_response` 完成字段映射与落库，每行仍生成独立执行记录并可追溯；单条失败不影响同批其他行，整批 SSH 失败会将该批所有行标记失败并记录原因；进度对话框、日志与 Excel 汇总输出保持不变。前端批量对话框在选中远程 API 任务时展示「远程执行」提示。后端 `py_compile` 与 `create_app()`、前端 `vite build` 均通过 |
| 2026-11-19 | v2.7.03 | 系统任务新增**批量执行入口**（上传 Excel/CSV → 字段映射参数 → 一次批量执行 → 汇总结果写回 Excel 下载）：① **新表 `system_task_batches`** 记录批次 ID、任务、状态、进度、总行数/已处理/成功/失败、输入文件、字段映射、固定值、输出文件、日志与创建人，支持进度轮询与权限隔离（仅管理员或创建人可查看/下载）；② **文件解析** `POST /api/system-tasks/batch/upload` 接收 `.xlsx/.xls/.csv`（复用 50MB 上限），CSV 按 `utf-8-sig/utf-8/gbk/gb18030` 依次尝试编码，Excel 以字符串读取避免长数字/前导零丢失，返回列名与行数；③ **批量执行** `POST /api/system-tasks/<id>/batch-execute` 校验任务启用/权限/文件路径在 `uploads` 内/映射列存在/必填参数已映射或给定固定值，同步创建批次记录后由后台线程逐行执行——参数优先级「映射列 > 固定值 > 参数默认值」，`list` 类型按中英文逗号/分号/换行拆分，SQL/API/脚本三类任务复用既有同步执行内核并按行落一条执行记录；④ **结果汇总** 结果列按类型展开（SQL 单查询直接取列名、多查询加 `db.语句N.` 前缀；API 递归展开 JSON 深度 ≤3、列表转 JSON、追加状态码；脚本展开 stdout 并追加返回码/标准错误），输入列与结果列重名时结果列加 `结果.` 前缀，并追加 `执行状态`/`错误信息`（冲突时加 `(系统)` 后缀），最终写入 `outputs/system_task_batch_<任务ID>_<时间>_<批次>.xlsx`；⑤ **进度与下载** `GET /api/system-tasks/batch/<batch_id>` 与 `/stream`（SSE，终态返回 `output_file`/`no_data`）、`GET /api/system-tasks/batch/<batch_id>/download`；无有效数据时明确返回 `no_data` 不生成空文件；⑥ **前端** 系统任务页新增「批量执行」按钮与对话框（选择任务、拖拽上传并展示行列数、SQL 多库时选择数据库、按任务参数生成字段映射表支持自动映射与固定值），执行进度对话框新增汇总统计、无数据警告与结果下载按钮。后端 `py_compile`、前端 `vite build` 通过，`create_app()` 确认 5 个批量路由注册成功 |
| 2026-11-19 | v2.7.02 | AI 解析 Excel **取消 1000 行/值上限**：① `parse_uploaded_file` 的 `values_column` 提取不再受 `max_values ≤ 1000` 的硬限制，不传 `max_values` 或传 0 时返回该列**全部非空值**，并照常返回 `total_non_empty` 与 `truncated`；② 同步调整 `file_reader._read_table_with_pandas`、`file_reader._read_table`、`ExcelService.parse_file`、`ExcelReader.get_column_values` 的 `max_values/limit` 语义（`<=0` 表示不限制），显式传值时仍按值截断；③ AI 工具描述更新为「默认不限制，传 0 也表示不限制」。冒烟：1500 行测试表读取终端SN列返回 1500 个值、`truncated=false`，传 `max_values=10` 时返回 10 个且 `truncated=true`；后端 `py_compile` 通过 |
| 2026-11-19 | v2.7.01 | 系统任务 API 类型**远程跳板机执行 curl 失败修复**：① **根因** API 地址字段保存了前导空格（` https://...`），本机 `requests` 会自动规范化 URL 所以直连正常，但目标机 curl 把 `" https"` 当作协议名解析，直接以 exit=1 退出并报 `curl: (1) Protocol  https not supported or disabled in libcurl`（错误信息里 `Protocol` 与协议名之间的双空格即证据）；② **修复** `_prepare_api_request` 与 `execute_api_sync` 统一对 `api_url` 做 `strip()`，`_build_curl_arguments` 生成命令前再兜底 `strip()`，避免任务配置或参数占位符渲染带入首尾空白/换行；③ **错误可定位** 出现 `not supported or disabled in libcurl` 时在失败原因后追加提示（检查地址是否含前导空格/换行；若地址正常则在目标机执行 `curl -V` 确认 `Protocols` 是否包含 https）。后端 `py_compile` 通过，命令生成冒烟：含前导空格的地址生成 `... -w '...' https://channel.icardpay.com/...`（不再带空格） |
| 2026-11-18 | v2.7.00 | 条件判断节点支持**快捷设置判断条件**：① **取值来源** 属性面板新增「快捷条件」，可选择「上游节点输出」或「流程变量」作为左值，上游节点仅列出沿连线反向可达的节点，字段下拉复用多级路径展开（开始节点为 `inputs.<变量>`，查询类节点为 `results.0.<列名>`，支持手动输入路径）；② **操作符** 支持 `>`、`>=`、`==`、`!=`、`<`、`<=`、`contains`，比较值可填常量、`vars.变量名` 或 `nodes.节点.字段`；③ **组合方式** 可选择「并且(and)」「或者(or)」把新条件追加到已有表达式，生成如 `nodes.lookup1.row_count > 0 and vars.threshold >= 5` 的裸路径表达式，实时预览后再点击添加；④ **取值路径修复** 条件操作数解析允许节点 ID 含 `-`，避免 `nodes.cond-1.value` 之类路径取不到值。后端 `py_compile`、前端 `vite build` 通过 |
| 2026-11-18 | v2.6.99 | 混合工作流支持**通过 AI 指令触发执行**：① **两个新工具** AI 工具集新增 `list_workflows`（列出启用中的工作流、用途与运行变量，含变量名/中文标签/是否必填/是否有默认值）与 `run_workflow`（按名称精确或模糊匹配工作流并启动运行），AI 对话与 Agent 均可使用；② **参数自动解析** `run_workflow` 的 `params` 键支持变量名或中文标签（忽略大小写与 `_`、`-`、空格差异），从用户指令中解析出的参数自动映射到流程变量；③ **必填参数追问** 缺少必填变量时不启动流程，返回 `missing_params` 与提示，AI 据此用中文向用户说明参数用途并询问取值，用户补充后再调用一次即可执行，禁止编造参数或空值占位；④ **必填规则** 流程变量新增 `required` 字段（显式优先，未声明时无默认值即视为必填），变量编辑弹窗新增「必填」开关，AI 创建/修改工作流时同样支持 `label` 与 `required`；⑤ **执行返回** 启动成功返回运行 ID、状态与实际使用的参数值（自动合并默认值），并提示用户到「混合工作流 → 执行记录」查看进度；⑥ Agent 编辑页「启用工具」新增「列出可执行工作流」「执行混合工作流」两项。后端 `py_compile`、前端 `vite build` 通过 |
| 2026-11-18 | v2.6.98 | 混合工作流**脚本参数取值修复**：① **只列上游节点** 「上游节点输出」候选改为沿连线反向可达的真实上游节点（排除自身、下游、结束节点），不再把画布全部节点列出来；② **字段路径可取值** 字段下拉改为展开输出对象的多级路径（如开始节点展开为 `inputs.deviceSn`，查询/信息查询节点展开为 `results.0.<列名>`），选择节点时自动带出首个可用字段，避免生成 `{{nodes.<节点>}}` 这种取到整个对象、运行时取不到值的表达式；③ **流程变量独立命名空间** 流程变量新增 `{{vars.变量名}}` 引用，运行时把「变量默认值 + 本次运行输入」合并进 `vars`，与 `{{inputs.x}}`、裸名引用保持一致；④ **同名覆盖修复** 开始节点不再把其输出（`{inputs: ...}`）写入 `ctx[输出变量名]`，避免覆盖同名流程变量导致取到对象；⑤ **错误可定位** 脚本参数取到对象时直接报「参数 xxx 取到的是对象，请选择具体字段」，替代底层 `dict can not be used as parameter`。后端 `py_compile`、前端 `vite build` 通过 |
| 2026-11-18 | v2.6.97 | 混合工作流**脚本节点参数改为可视化映射**：① **取消手写 JSON** 原先脚本参数是一个裸 JSON 文本框，易被误改/改写丢失，现改为按脚本自身声明的参数（`params_config`）逐项生成映射行；② **映射来源** 每个参数可选择「上游节点输出」/「流程变量」/「固定值」——选节点输出时可再选具体输出字段（留空取整个输出，字段下拉来自该节点最近一次运行的输出，也支持手输多级路径），选流程变量时下拉工作流变量（可手输 `inputs.xxx`），固定值直接填文本；③ **存储方式** 映射结果写入节点 `param_values`，节点输出引用统一生成 `{{nodes.<节点ID>.<字段>}}`，与原有 `{{...}}` 模板渲染完全兼容，无需改动后端；④ **兜底** 脚本未声明参数时给出提示，并保留可折叠的「原始参数 JSON」用于特殊场景；⑤ 修正 `script_id` 数字/字符串混用导致脚本参数不回显的问题。前端 `vite build` 通过 |
| 2026-11-18 | v2.6.96 | 混合工作流**失败原因可视化**：① **失败节点提示** 节点执行失败时在节点下方直接展示红色错误浮层（悬停有完整提示，点击打开执行记录），画布缩放/移动时跟随节点；② **属性面板最近运行** 选中任意节点即可看到最近一次运行的执行状态、耗时与失败原因（含成功节点的输出预览），不再需要自行翻日志；③ **执行记录详情** 抽屉内点击任一执行记录，展示本次运行的节点执行明细（每个节点的状态、耗时、失败原因、可展开的输出）与完整执行日志（按 `info/warning/error` 着色）；④ **错误文案兜底** 异常无描述时统一回退为「异常类型（无详细信息）」或「节点执行失败（未返回错误信息）」，避免失败原因为空白；⑤ **节点级失败排查补齐** 系统脚本节点改为逐语句捕获并返回「数据库名 + 第 N 条 SQL」的失败原因，数据库连接缺失/连接失败也返回明确错误（不再静默跳过）；邮件节点在 SMTP 主机/用户未配置时直接报错，避免「假成功」。后端 `py_compile`、前端 `vite build` 通过 |
| 2026-11-18 | v2.6.95 | 混合工作流画布交互优化：① **框选多选** 在画布空白处按住左键拖拽即可框选，实时显示蓝色虚线选框，松开后选中与选框相交的全部节点；`Ctrl` / `Shift` 加选可累加或取消单个节点，空白处单击取消选择，多选后 `Delete` 批量删除节点及其关联连线；② **整体移动** 多选状态下拖拽任一选中节点，整组节点按相同位移一起移动（拖动时不会打散选区），右侧属性栏顶部显示「已选择 N 个节点」提示；③ **对齐基准线** 拖动节点时，按选区包围盒的左/中/右、上/中/下 6 条基准线与其它节点基准线比较，距离小于 6 屏幕像素即自动吸附对齐，并在画布上绘制红色虚线水平/垂直参考线；④ **平移方式调整** 空白处左键改为框选，画布平移改为 `Alt + 左键拖拽` 或鼠标中键拖拽，画布右下角增加操作提示；⑤ 加载/删除/取消运行等工作流切换时同步清空多选状态。前端 `vite build` 通过 |
| 2026-11-18 | v2.6.94 | 混合工作流「脚本执行」节点脚本选择改为**类型二级联动**：① 先选「脚本类型」（查询脚本 / 导出脚本 / 信息查询 / 系统脚本 / 看板脚本，仅展示脚本库中实际存在的类型）；② 再选该类型下的 SQL 脚本，未选类型时脚本下拉禁用并提示「请先选择脚本类型」；③ 切换类型会清空已选脚本，节点配置新增 `script_type` 字段（仅用于前端筛选，后端仍按脚本自身类型分发）；④ 旧流程仅存 `script_id` 时自动反查类型回显，保持兼容。前端 `vite build` 通过 |
| 2026-11-18 | v2.6.93 | 混合工作流「脚本执行」节点改为**执行脚本库中的 SQL 脚本**（不再执行本地命令脚本）：① **脚本来源** 节点配置改为 `script_id` 选择脚本库脚本（下拉展示 `脚本名 (类型)`），移除 Python / Shell / Bat / PowerShell / Node.js / 自定义解释器等本地命令执行能力及相关超时、路径、解释器配置；② **按类型分发** query → 查询服务（支持 `input_file` 参数 Excel、`database_ids`、`param_column`、`merge_strategy`）；export → 导出服务（支持 `output_format=sheets/zip`）；lookup → 信息查询服务（直接返回 `columns/rows/row_count`）；system → 新增 `_execute_system_script` 直接执行 SQL（DDL/DML）；③ **system 执行细节** 参数 `param_values` 支持模板渲染写入 SQL（`{{参数}}` 与 `:参数` 两种占位），列表/逗号分隔参数自动展开 `IN (:key_0, ...)`，多语句按 `_split_sql_statements` 拆分，`SQLValidator(allow_dml=True)` 预校验，数据库取节点配置或脚本绑定库，查询语句返回 `columns/rows/row_count`、命令语句提交并累计 `total_affected`，整体输出 `{script_id, script_name, script_type, total_affected, results}`；④ **兼容性** 旧的本地命令脚本节点配置不再生效，需改为选择 SQL 脚本；前端属性面板按脚本类型动态展示对应配置项，AI 侧 `node_config_help['script']` 同步更新为 `script_id/param_values/input_file/database_ids/param_column/merge_strategy/output_format` 字段说明。后端 `py_compile`、前端 `vite build` 通过；服务级冒烟：query/export/lookup 分发、未知类型报错、未选脚本报错、system 多语句+列表参数展开（`IN (:ids)` → `:ids_0..2`）、影响行数统计与空 SQL/未配库报错全部符合预期 |
| 2026-11-18 | v2.6.92 | 混合工作流新增**「智能AI」节点**，把邮件通知、查询日志、生成文件统一为 AI 节点：① **节点形态** 新节点类型 `ai`（画布调色板替代原「邮件通知/查询日志/生成文件」入口），配置项为「智能 Agent + 能力 + 白话文指令」，不再需要逐字段填写；② **Agent** `agent_id` 可指定已启用的智能 Agent（沿用其系统提示词与工具授权），留空则使用默认 AI（全部工具可用）；③ **能力预设** `capability` 支持 `auto` 自动判断 / `email` 发送邮件 / `log_query` 查询分析日志 / `file_generate` 生成文件 / `summary` 总结 / `custom` 自定义，预设会约束 AI 的行为（如邮件必须实际调用 `send_email`、生成文件必须调用 `create_file`、总结不调用工具）；④ **白话文指令** `instruction` 支持 `{{节点ID.字段}}` 等模板，可写「把上一步结果整理成邮件发给 ops@example.com 并说明异常」；⑤ **日志能力** `log_query` 先按 `log_type/keyword/action/limit` 取日志再交给 AI 分析，输出附带日志类型与条数；⑥ **上下文与工具循环** 可开关是否注入流程上下文并限制字符数，工具调用轮次 1-10 可配，达到上限后自动归总；输出写入 `content`（AI 结论文本）与 `agent_name/rounds/tool_calls`，后续节点可用 `{{节点ID.content}}` 引用；⑦ **兼容性** 旧工作流的 email/log_query/file_generate 节点仍可正常执行与展示，但不再可作为新节点添加；`ai` 纳入可自循环节点类型，AI 侧 `node_config_help` 与 `create_workflow` 节点类型说明同步更新，并新增可用 Agent 列表下发。后端 `py_compile`、前端 `vite build` 通过；服务级冒烟（summary 模板渲染、email 能力工具调用循环与 user_id 透传、capabilities 返回 Agent 列表）通过 |
| 2026-11-18 | v2.6.91 | 混合工作流新增**脚本执行节点**：① 节点类型 `script`，支持 Python / Shell(Bash) / Windows Bat / PowerShell / Node.js 以及自定义解释器（ruby、php、perl、`go run` 等，填写解释器命令即可），真正实现「任何类型脚本」；② 脚本来源支持**内联脚本**（直接填写代码，支持 `{{变量}}` 模板渲染）与**脚本文件**（服务器绝对路径）两种；③ 可配置超时时间（1-3600 秒，默认 300）与脚本参数 JSON，参数以 `--key value` 传入并同时注入 `SCRIPT_PARAM_KEY` 环境变量；④ stdout 若为 JSON 自动解析写入节点输出，返回码非 0 视为节点失败并走 `fail` 分支，stderr 摘要写入错误信息；内联脚本写入系统临时目录执行、执行结束自动清理；⑤ 脚本节点纳入可自循环节点类型，支持 `config.loop`；⑥ 前端画布节点面板新增「脚本执行」节点及配置面板（类型/解释器/来源/内容或路径/超时/参数），AI 侧 `list_workflow_resources` 的 `node_config_help` 补充 script 字段说明，`create_workflow` 可直接生成脚本节点。后端 `py_compile`、前端 `vite build` 通过；服务级冒烟：内联 Python 脚本携带参数执行成功、stdout JSON 正确解析、`SCRIPT_PARAM_CITY` 环境变量注入生效 |
| 2026-11-18 | v2.6.90 | API 类系统任务的**枚举参数支持由已有参数映射取值**：① **参数配置** 枚举类型参数新增「来源参数 key」下拉（仅列当前任务中已命名的其他非列表参数）与匹配方式（自动匹配 / 匹配选项值 / 匹配显示名，默认自动匹配），执行时取来源参数的值作为 key 匹配该枚举参数的选项，并使用选项的实际值（value）作为参数值；② **执行解析** 新增 `_apply_param_enum_mapping` 与统一入口 `_resolve_runtime_params`（先跑参数来源脚本、再做枚举映射），四条执行链路（本机直连、SSH 执行、脚本执行、Agent 工具执行）统一生效；映射失败或来源参数为空时保留原参数值并在执行日志告警，选项自动兼容引用全局枚举与自定义选项；③ **前端交互** 参数配置区新增来源参数与匹配方式选择，执行弹窗中被映射的枚举参数不再要求手动选择（展示「由参数 X 自动映射」提示），必填校验自动跳过；旧任务参数无对应字段时按未配置处理，行为不变。后端 `py_compile`、前端 `vite build` 通过 |
| 2026-11-17 | v2.6.89 | 修复**有执行记录的工作流无法删除**：`DELETE /api/workflows/<id>` 改为**级联物理删除**——先按工作流取出全部 `run_id`，删除其节点执行记录（`workflow_run_nodes`）与执行记录（`workflow_runs`），再删除工作流本身，返回「已删除（含执行记录）」，避免外键约束导致删除失败；同时增加运行中保护：存在 `pending` / `running` / `waiting_approval` 状态的执行记录时拒绝删除并返回 400「工作流存在进行中的执行记录（状态），请先取消运行后再删除」，防止后台执行线程写入已删除记录；前端删除确认文案改为「其全部执行记录也会一并删除，且不可恢复」。后端 `py_compile`、前端 `vite build` 通过；冒烟验证：带 2 条执行记录 + 3 条节点记录的工作流删除后 `runs=0`、`nodes=0`、工作流不存在，运行中工作流删除被正确拦截 |
| 2026-11-17 | v2.6.88 | 混合工作流新增**业务任务节点自循环**：① **可循环节点** 仅 `query` / `export` / `system_task` / `lookup` / `email` / `log_query` / `file_generate` 七类业务任务节点支持，开始/结束/条件/延时/审批等控制类节点不参与；② **配置项** 节点 `config.loop` 支持 `enabled`（启用开关）、`max_times`（最大循环次数 1-100）、`exit_condition`（循环跳出条件）、`interval`（每次间隔秒数 0-60）；③ **执行语义** 节点成功执行后判断跳出条件（复用条件节点表达式语法，可引用 `{{节点ID.字段}}`、`{{inputs.参数名}}` 等上下文）：条件为真或已达最大次数则离开循环继续后续节点，否则重复执行本节点；循环计数写入运行上下文 `loops` 按本次运行累计，跨审批暂停恢复不丢失；节点失败仍走 `fail` 分支不进入循环，全局 300 步上限兜底防死循环；④ **前端** 属性面板新增「自循环」区块（开关/最大次数/跳出条件/间隔 + 语义提示），画布为启用自循环的节点绘制虚线自循环弧与「循环 ≤N」标签，节点运行中弧线流动，旧工作流加载后自动补全 loop 默认配置；⑤ **AI 侧** `list_workflow_resources` 返回新增 `loop_help`，`create_workflow` 工具说明补充 loop 配置规则，AI 可直接生成带自循环的工作流。后端 `py_compile`、前端 `vite build` 通过；服务级冒烟：`max_times=3` 无跳出条件执行 3 次后继续（`loops={'fg':3}`），`exit_condition` 首次即为真仅执行 1 次（`loops={'fg':1}`），节点执行序列与循环日志均符合预期 |
| 2026-11-17 | v2.6.87 | 新增**混合工作流**（画布拖拽编排 + 一键运行 + 动画演示）并支持 **AI 对话直接生成工作流**：① **编排能力** 新增 `Workflow`/`WorkflowRun`/`WorkflowRunNode` 三张表与 `workflow_service.py` 执行引擎，节点覆盖 start/query/export/system_task/lookup/email/log_query/file_generate/approval/condition/delay/end，任意节点输出经 `{{节点ID.字段}}`、`{{inputs.参数名}}` 在上下文中流转；② **审批节点** 支持 `manual`（指定审批人，流程暂停为 `waiting_approval`，审批通过/拒绝后沿 `approved`/`rejected` 分支恢复）与 `ai`（AI 督查员按提示词与上下文自动判定）；③ **条件与容错** 条件表达式支持 `> < >= <= == != contains` 与 `and/or`（裸路径与 `{{}}` 两种写法），节点失败沿 `fail` 分支流转并可回退；④ **画布设计器** 新增 `WorkflowDesigner.vue`：拖拽/点击添加节点、端口拖拽连线、缩放平移、属性面板编辑、变量定义、一键运行对话框、运行状态动画（节点高亮/连线流动）与执行记录抽屉；⑤ **后端接口** 新增 `/api/workflows` CRUD、`/capabilities`、`/runs`、`/runs/<id>`、`/runs/<id>/approve`、`/runs/<id>/cancel`、`/<id>/run`，菜单新增「混合工作流」（权限 `workflows`）；⑥ **AI 生成工作流** 新增 `list_workflow_resources`（返回节点类型、各类型配置字段说明、可用脚本/数据库/系统任务/审批人）与 `create_workflow`（按 name/nodes/edges/variables 直接落库，自动补全节点 ID、坐标与开始节点连线，并返回 `workflow_id` 与画布路径）两个工具，AI 对话与 Agent 均可挂配，用自然语言即可生成可在画布中继续编辑的工作流。后端 `py_compile`、前端 `vite build` 通过，服务级端到端冒烟（顺序流转/条件分支/人工审批通过/拒绝）与 AI 工具构图自测通过 |
| 2026-11-17 | v2.6.86 | 同标签同类型优先级取值改为**按参数列去重**（修复「写入时仍未按优先级取值」）：① **去重键** 行不再只按整行内容判重（不同脚本列值天然不同，永远匹配不上），新增 `_normalize_cell` / `_param_values_of` / `_dedup_keys`——逐条模式直接取结果项 `params` 的参数值作键，IN 列表模式先匹配本次查询的参数值、再回退整表参数列扫描行内单元格，整行内容作兜底，任一键命中即判重；② **同参数唯一** IN 列表模式下同一参数在整组内只保留一行（同脚本多库返回的重复参数同样收敛），逐条模式仍保留单脚本 1:N 的多行结果，只与更高优先级脚本判重；③ **日志可诊断** 每个优先级组输出「按参数列去重 N 行，保留 M 行」，未形成同标签同类型分组时输出 warning（未设置标签 / 未发现多个同组脚本），便于确认是否生效；④ **写入安全** 去重发生在写回原表之前，避免低优先级脚本结果按 last-wins 覆盖高优先级结果。后端 `py_compile` 通过，跨脚本 IN 列表、同脚本多库、逐条 1:N、无标签四组断言全部通过 |
| 2026-11-16 | v2.6.85 | 脚本管理「标签管理」弹窗体验优化：① **带入外层筛选** 打开弹窗时自动继承脚本列表当前的「类型筛选」「标签筛选」，只展示对应范围的脚本；② **弹窗内筛选** 弹窗新增类型、标签两个筛选下拉，可随时切换，右侧显示当前筛选条件下的脚本数量，无匹配时展示空状态；③ **提示文案更新** 按逐行去重语义说明优先级取值规则（重复行取高优先级、低优先级独有行保留、IN 列表批量查询同样适用）。前端 `vite build` 通过 |
| 2026-11-16 | v2.6.84 | 同标签同类型优先级取值改为**逐行去重**（适配 IN 列表批量查询）：① **逐行取值** 查询任务中同时执行多个「同标签 + 同类型」脚本时，不再整脚本丢弃低优先级结果，而是按优先级从高到低逐行收敛——重复行取优先级最高脚本的结果，低优先级脚本独有的行仍然保留；② **行身份判定** 新增 `_normalize_cell` / `_row_key`，将行内容归一化（数值统一为 `g` 格式、Decimal 转 float、日期取 `isoformat`、None 转空串）后作为 tuple 行键跨脚本判重，因此 IN 列表批量查询（结果无法按参数归属）同样生效；③ **边界处理** 同一脚本内部重复行保持原样，只与更高优先级脚本的行判重；未打标签的脚本不参与收敛；执行日志输出去重行数与优先级顺序。后端 `py_compile` 通过 |
| 2026-11-16 | v2.6.83 | 脚本管理新增**标签管理与同标签同类型优先级**：① **优先级字段** 脚本新增 `priority`（数值越大越优先，默认 0），`_auto_migrate` 启动时自动补列，创建/更新/列表接口均支持；② **批量保存接口** 新增 `POST /api/scripts/tag-priorities`，一次提交多条 `{id, priority}`；③ **标签管理弹窗** 脚本管理页新增「标签管理」入口，按「标签 + 类型」排序展示所有带标签脚本，可逐条调整优先级并保存，主列表新增「优先级」列（无标签显示 `-`）；④ **任务取值按优先级收敛** 查询任务中同时执行多个「同标签 + 同类型」脚本时，按优先级从高到低选择第一个查询到数据的脚本结果，高优先级无数据时依次回退到下一个有数据的脚本，未打标签的脚本不参与收敛，执行日志输出本次采用的脚本与被忽略的脚本。后端 `py_compile`、前端 `vite build` 通过 |
| 2026-11-16 | v2.6.82 | 系统任务参数能力优化：① **加签密钥支持参数占位符**——`sign_key` 可填写 `{{参数名}}`（如 `{{app_secret}}`），执行时（本机直连与 SSH 两条链路）自动用参数值替换后再参与签名，占位参数视为已使用、不再重复附加到请求参数中，避免密钥外泄；密钥中残留未解析占位符时执行日志给出警告；前端加签密钥输入框补充占位符说明；② **参数映射支持枚举映射**——脚本字段映射新增「映射方式：直接映射 / 枚举映射」，枚举映射可选择目标枚举参数与「枚举 key（匹配选项值 / 匹配显示名 / 自动匹配）」，执行时以脚本返回字段值作为 key 匹配枚举参数中的某个选项，取该选项的实际值映射到目标参数（默认同枚举参数），支持配置未匹配时的默认值，未命中会在执行日志中告警并跳过；后端统一解析任务枚举参数（含引用全局枚举、自定义选项）并兼容旧映射数据（无 `mode` 视为直接映射）。后端 `py_compile`、前端 `vite build` 通过 |
| 2026-11-16 | v2.6.81 | AI 对话新增**监督者通过后的后续操作建议**：① **建议生成** 监督者的复核提示词扩展为同时输出 `suggestions`（2-4 条结合本次对话、具体可执行、以用户口吻表达的下一步操作，每条 ≤20 字；`retry`/`flag_human` 时为空），`_parse_verdict` 新增 `_parse_suggestions` 清洗（去列表符号、去空、截断 30 字、最多 4 条）；② **事件下发** 流式接口 `supervision=approved` 事件携带 `suggestions`，模型未返回时使用通用兜底建议（继续深入分析/更简洁总结/下一步行动建议）；③ **持久化** 复核记录写入消息 metadata 的 `follow_up_suggestions`，刷新或切换会话后仍可恢复；④ **前端交互** 输入框下方新增置灰虚线胶囊“接下来你可能想：”，加载中自动隐藏，点击直接以该建议发起下一轮对话（复用 `sendMessage`），仅展示最后一条 AI 文本回复的建议，工具卡片不干扰；⑤ **兜底与隔离** 未配置监督者或复核未通过时不展示。后端 `py_compile`、前端 `vite build` 通过 |
| 2026-11-16 | v2.6.80 | AI 对话/工单 Agent 新增**生成文件与图片的能力**：① **新增 `create_file` 工具**，把对话内容直接生成可下载的真实文件，支持 `xlsx`（可传 `sheets` 多工作表含表头/数据，或按 CSV/TSV 解析 `content`，自动加表头样式、冻结首行、按内容估算列宽）、`docx`（手写 OOXML zip，支持 `#/##/###` 标题、`-` 列表、表格行与正文）、`pdf`（reportlab + 内置 STSong 中文字体）、以及 `csv/json/html/xml/yaml/sql/md/txt` 和常见代码文件；文件名经 `safe_filename` 清洗（保留中文、去路径分隔与非法字符、`basename` 防穿越），统一落到输出目录并返回 `download_url`；② **新增 `generate_image` 工具**，调用 OpenAI 兼容 `/images/generations` 接口生成图片，模型来源为「环境变量 `IMAGE_GENERATION_API_BASE/KEY/MODEL` 优先，否则从已启用 AI 配置中按图片模型特征（cogview/dall-e/flux/seedream 等）自动挑选」，支持 `b64_json` 与 `url` 两种返回、按魔数识别 png/jpg/webp/gif/bmp/svg 并校正扩展名，未配置可用模型时返回明确错误提示而非伪造图片；③ **下载路由** 新增 `GET /api/download/generated/<filename>`（限定输出目录、`basename` 防路径穿越、`?inline=1` 内联预览供图片使用）；④ **前端** AI 对话新增「生成文件卡片」（`_type=generated_file`），展示文件类型/大小、图片内联预览（点击新标签看原图）与下载按钮，并持久化到消息 metadata 支持历史回看；`AgentManager` 工具勾选项加入「生成文件」「生成图片」；⑤ **依赖** `requirements.txt` 新增 `reportlab`。`py_compile`、`vite build` 通过，`create_file` 自测 xlsx(sheets/csv)/docx/pdf/md/json(非法报错)/不支持格式(报错)/路径穿越文件名(净化) 全部通过，生成的 docx 经 zip 结构校验为合法 OOXML |
| 2026-11-13 | v2.6.79 | 修复 AI 对话**任务已明确却仍弹确认框/任务选择框**：① **必填-only 判定** 前端 `handleToolResults` 与监督者路径 `confirmSystemTask` 由「所有参数齐全」改为「仅必填参数齐全」（`required === true/'true'`），可选参数留空不再阻塞执行；② **直接执行** 系统任务匹配唯一且必填参数齐全、数据库唯一时，不再生成「等待确认」卡片，直接构造执行卡片调用 `doExecuteSystemTask` 开始执行（SQL/API/本地脚本一致）；只有必填参数缺失或关联多库未指定时才弹参数对话框；③ **跨轮次收起选择卡片** 本轮已通过 `request_*` 确定具体任务时，自动把历史轮次遗留的同类 `select_options` 卡片标记 `_dismissed` 并持久化，避免任务已开始执行还挂着「让用户选择」的框（同批次跳过逻辑保留）；④ **工具描述约束** `list_system_tasks` 改为「仅在无法确定任务时调用，已能确定唯一任务时直接 `request_system_task`，不要先列出让用户重复选择」，`request_system_task` 同步取消「SQL/脚本需用户确认后执行」的旧表述；⑤ **后端兜底提示** `_build_missing_params_hint` 与 `all_params_filled` 改为必填-only，并在结果中返回 `_hint`「必填参数齐全，系统已直接开始执行该任务，不要再次询问是否确认」；⑥ **健壮性** `request_system_task` 的 `params` 取值改为 `args.get('params') or {}`，避免显式 `null` 触发 `in None` 异常。`vite build` 通过，`ast.parse` 语法校验通过，`_build_missing_params_hint` 断言符合预期（必填齐全返回空串、缺 SN 仅提示 SN、可选参数不再提示） |
| 2026-11-13 | v2.6.78 | API 类系统任务支持**Postman 风格的表单提交**（请求体不再只有一段文本）：① **请求体类型** 新增 `api_body_type`（`none` / `form_urlencoded` / `form_data` / `json` / `raw`），前端以单选按钮呈现，参考 Postman Body 面板；旧任务迁移后默认 `json`，行为不变；② **表单字段编辑** 新增 `api_body_params`（`[{key, value, enabled}]`），前端为可增删的 Key/Value 表格，行内复选框控制是否发送，Value 使用自动增高文本域（支持身份证 base64 等超长值），列表「关联对象」显示 `x-www-form-urlencoded (N 个字段)` / `form-data (N 个字段)` 摘要；③ **序列化与 Content-Type** `form_urlencoded` 自动设置 `Content-Type: application/x-www-form-urlencoded` 并以 `urlencode` 编码发送；`form_data` 交由发送端生成 multipart 边界（主动移除手写 Content-Type，避免缺 boundary）；`json` 解析为对象以 JSON 发送、解析失败按原始字符串发送；`raw` 原样发送；`none` 与 GET/HEAD/OPTIONS 不带请求体；④ **占位符** 表单每个字段值同样支持 `{{参数}}` 替换与参数来源脚本注入；⑤ **加签协同** 表单字段以**原始值**并入签名（排序在 URL 编码前），`sign_append_type=body` 时签名作为最后一个表单字段追加；⑥ **双执行链路一致** 直连用 requests `data` / `files`（multipart 用 `files=[(k,(None,v))]` 保证 boundary 且支持重复 key），SSH 跳板机用 curl `--data-urlencode "k=v"` / `-F "k=v"`；⑦ **长值防膨胀** 执行日志与结果落库对超长字段值截断（保留前 100 字符 + 总长度），curl 脱敏预览对 >200 字符值截断。新增 17 项断言（类型归一化与旧数据推断、字段过滤、Content-Type、占位符、表单加签对拍、requests/curl 双路径、json/raw/none 序列化）全部通过，`vite build` 通过 |
| 2026-11-13 | v2.6.77 | API 任务**签名算法对齐 buildCurl**（Java 风格签名）：① **参数排序** 由区分大小写 `sorted(keys)` 改为**键名不区分大小写排序** `key=lambda x: x[0].upper()`；② **拼接规则** 改为 `k1=v1&k2=v2&`（尾部带 `&`）+ `key={secret}`（带 `key=` 前缀），替代原先的 `k1=v1&k2=v2` + `{sign_key}`；③ **参数过滤** 签名前排除 None/空值/sign 参数本身；④ **body 并入签名** JSON body 字段（bool→`'true'/'false'`、dict/list→紧凑 JSON、None 跳过）与 Form/Raw 的 `k=v` 对合并到签名参数字典，替代原先的 `&body={body}` 字符串拼接；⑤ **输出统一全大写** hex（原先 md5/sha256 返回小写）；⑥ **签名参数名透传** `_compute_sign` 新增 `sign_param_name` 参数，用于过滤 sign 参数本身。6 组对比 buildCurl 原版算法的断言全部一致 |
| 2026-11-13 | v2.6.76 | **参考 buildCurl 项目重写堡垒机菜单交互**（GateShell 菜单式堡垒机适配）：① **GateShell 菜单解析** `_parse_jump_menu` 新增全屏 TUI 格式支持（`001: 名称(备注)   IP:port   proto   user`），用 `finditer` 在整段 ANSI 剥离后的文本上匹配（GateShell 用光标定位重绘无换行，逐行解析无效），同时保留普通逐行列表格式兼容；② **ANSI 剥离增强** `_strip_ansi` 扩展支持 OSC/CSI/Charset/单字符转义序列（参考 buildCurl `strip_ansi`）；③ **逐字符菜单输入** 新增 `_type_chars`，GateShell 菜单一次性发送会被吞必须逐字符输入；④ **`/{ip}` 搜索进入目标机** 改为「输入 `/{ip}` → 回车搜索 → 回车进入」（GateShell 交互方式），替代原先的序号跳转；⑤ **哨兵确认 shell 就绪** 进入目标机后用 `echo __BASTION_READY_xxx__` 独占一行的哨兵确认 shell 已可交互，排空欢迎语后再执行业务命令；⑥ **双哨兵+退出码执行** 命令执行改为 `echo START; cmd 2>&1; __ec=$?; echo; echo END$__ec`，以「独占一行」锚定 START/END 避免误命中终端回显，正确采集退出码；⑦ **`get_pty` 支持** 连接堡垒机改用 `open_session + get_pty(term=xterm) + invoke_shell`，GateShell 需要 pty 才能进入 TUI 菜单；⑧ **`_read_channel_until`** 新增正则匹配读取（参考 buildCurl `_pump`），在剥离 ANSI 且 `\r` 归一的文本上匹配。回归测试全部通过（含 GateShell 格式解析），`vite build` 通过 |
| 2026-11-13 | v2.6.75 | 修复堡垒机菜单**只返回一个 IP** 的问题：`_read_channel` 的静默超时（`quiet=1.5s`）过短，堡垒机菜单逐行输出时第一行到达后 1.5 秒内后续行尚未传完就提前返回，导致只捕获到第一行（一个 IP）；同时部分堡垒机需要用户输入才展示主机列表，单纯等待无法触发菜单。修复：① `_read_channel` 新增 `min_wait` 参数，确保在静默超时触发前至少已运行指定秒数，避免数据分批到达时过早截断；② `_capture_jump_login_banner` 连接后主动发 `\n` 触发菜单显示，`quiet` 从 1.5 提升到 3.0，`min_wait=3.0`，总等待从 8s 提升到 10s；③ `_run_command_via_bastion_menu` 读菜单与等目标机 shell 就绪同样提升 `quiet` 到 3.0 并加 `min_wait`。回归测试全部通过，`vite build` 通过 |
| 2026-11-13 | v2.6.74 | 跳板机执行链路改为**真正的堡垒机交互方式（参考 Xshell）**：先按 IP 匹配授权菜单中的目标机，再输入该机器的菜单序号跳转，最后在目标机执行命令：① **菜单解析** 新增 `_parse_jump_menu`，从授权清单命令/登录菜单中逐行解析「序号 + IP + 名称」（兼容 `1)`、`[2]`、`3.`、`4:` 等序号样式，过滤回环与非法 IP、保序去重）；② **按 IP 命中菜单项** 新增 `_find_menu_entry`，先用归一化 IP 精确匹配，匹配不到再按目标机配置名兜底；③ **序号跳转执行** 新增 `_run_command_via_bastion_menu`：paramiko `invoke_shell` 登录 → 读取并解析菜单 → `channel.send(序号)` 跳转到目标机 → 等待目标机 shell 就绪 → 执行 `<命令>; echo` 并在输出中插入 `__BASTION_BEGIN/DONE` 标记（标记用 `""` 拆分，避免终端回显的命令行里出现完整标记），收到结束标记即截取区间输出返回，无法获取退出码时以标记出现视为执行成功；④ **三级执行链路** `_run_ssh_command_via_jump` 改为「堡垒机菜单序号跳转 → 跳板机免密 ssh（255 回退）→ 目标机凭据 + `direct-tcpip` 端口转发」，三者全失败时合并报错；⑤ **支持性缓存** 新增进程内 `_bastion_menu_cache`（TTL 600 秒），登录菜单无序号时缓存为「不支持菜单跳转」，普通跳板机不再每条命令多等一次菜单抓取；⑥ **探测接口** `probe_targets` 改用 `_fetch_bastion_menu`，目标机返回新增 `bastion_index`（堡垒机菜单序号），堡垒机模式并发降为 3 避免会话被限制；⑦ **前端** 目标机下拉展示 `#序号 名称 (用户@IP:端口)`，成功提示追加「其中 N 台可经堡垒机菜单序号跳转」。后端 6 组断言（菜单解析含四种序号样式、按 IP/名称命中、三级来源与缓存标记、序号跳转发送内容与输出截断、三级链路回退、探测返回 `bastion_index`）全部通过，`vite build` 通过 |
| 2026-11-13 | v2.6.73 | 修复**堡垒机授权 IP 明明存在却匹配不到目标机**：① **多级兜底解析** 授权主机列表获取改为「配置的授权清单命令 → 登录交互式 shell 抓取主机菜单 → 读取跳板机 `/etc/hosts` 与 `~/.ssh/known_hosts`」三级依次尝试，任一级解析到 IP 即返回并标记来源 `command`/`banner`/`hosts`；全部失败时不再抛异常短路，而是返回空列表 + 来源 `none` 并附带完整「尝试记录 + 原始输出」；② **主机地址归一化匹配** 平台配置的 `host` 与授权 IP 统一 `strip`、转小写、去端口、去 IPv6 方括号、去尾部点后再比对，解决配置里带空格/端口/大小写导致明明一致却判为不匹配的问题；③ **误解析不再吞掉结果** 若解析到的 IP（可能是登录 MOTD 等噪声）与平台配置**完全不匹配**，不再直接返回空列表，而是回退为逐台实测并提示「跳板机返回 N 个 IP（示例…），与平台配置均不匹配，已回退为逐台实测」，避免把可用机器藏起来；④ **可诊断返回** 接口新增 `authorized_ips`（解析到的全部 IP，最多 100 个）、`sample`（原始输出摘要）、`matched_by`（`ip`/`probe`），匹配成功但全部登录失败时 `notice` 直接给出首个失败原因；⑤ **前端诊断** 目标机下拉下方展示「跳板机授权 IP（N）：…」明细，并提供「查看跳板机返回内容」弹窗，便于直接核对堡垒机返回的到底是 IP、主机名还是菜单序号。后端 7 组断言（ANSI/IP 提取、host 归一化、三级来源优先级与全失败样本、带空格 IP 命中、全不匹配回退实测、解析为空回退、全部登录失败原因）全部通过，`vite build` 通过 |
| 2026-11-12 | v2.6.72 | SSH 跳板机改为**堡垒机模式**：选择跳板机后不再盲目逐台实测平台配置，而是先「登录跳板机 → 取授权主机列表 → 按 IP 匹配平台 SSH 配置 → 仅对匹配项验证可登录」：① **授权列表** 优先执行 SSH 配置中新增的「授权主机清单命令」（`authorized_hosts_command`，如 `cat /etc/bastion/hosts`）；留空时用 paramiko `invoke_shell` 交互式登录跳板机，捕获登录欢迎信息/堡垒机主机菜单（自动去除 ANSI 控制符），从中解析 IPv4（排除回环与非法地址、保序去重），像 Xshell 登录堡垒机一样拿列表；② **IP 匹配** 只有平台已配置且 IP 命中授权列表的目标机才进入下拉，授权了但平台未配置的 IP 以 `unmatched` 返回并提示补配置；③ **仍做可登录验证** 匹配后逐台 `echo __SSH_OK__`（免密优先、失败回退），确保列出的机器真能登录；④ **兜底** 列表获取异常或解析不到 IP 时自动回退为原「逐台实测全部目标机」，并返回 `notice` 说明原因；⑤ 前端新增提示「跳板机授权 N 台 / 匹配 M 台 / 未在平台配置 K 台」，SSH 配置弹窗新增「授权主机清单」输入（仅跳板机显示）。后端 5 组断言（IP 提取、命中过滤+不可登录剔除、空列表回退、完全不匹配短路、取列表异常回退）全部通过，`vite build` 通过 |
| 2026-11-12 | v2.6.71 | SSH 跳板机支持**目标机免密优先、失败回退**：① **免密优先** 系统任务（API 类）与目标机探测改为先由后端连上跳板机，在跳板机本机执行 `ssh -o BatchMode=yes -o StrictHostKeyChecking=no -o UserKnownHostsFile=/dev/null -o ConnectTimeout=10 -p <端口> <用户>@<目标机> '<命令>'`，依赖跳板机 → 目标机已配置免密（密钥）登录，此时**目标机 SSH 配置可不再填写密码/私钥**；② **自动回退** 若 ssh 自身失败（认证/网络失败固定返回 255）或执行异常，自动回退到原「目标机凭据 + paramiko `direct-tcpip` 端口转发」方式，老配置无需改动即可继续使用；目标机上命令自身的非 0 退出码（如 curl 返回 22/500）视为正常结果直接返回，不触发回退；③ **错误合并** 两种方式都失败时抛出合并错误「跳板机免密登录目标机[X]失败(原因)，回退到目标机凭据方式也失败: 原因」，便于定位是免密未配置还是目标机凭据错误；④ **复用** `SshService.probe_targets` 与 `_execute_api_via_ssh` 共用同一编排方法，探测结果与实际执行链路一致。`py_compile` 通过，新增 5 组断言（免密成功不回退、255 回退隧道、免密异常回退隧道、双失败合并报错、目标机命令非 0 退出码不回退） |
| 2026-11-12 | v2.6.70 | 修复「是否为跳板机」在 SSH 配置页不可见——v2.6.69 只在未被路由引用的 `SshManager.vue` 中加了开关，而实际入口是「数据库管理 → SSH 配置」Tab（`DatabaseManager.vue`）；现已在真实页面的新建/编辑弹窗加入「是否为跳板机」开关（默认关闭，编辑时正确回显，随表单提交 `is_jump_host`），并在 SSH 配置列表新增「跳板机」标记列，可直接看出哪些配置会出现在系统任务的跳板机下拉中。`vite build` 通过 |
| 2026-11-12 | v2.6.69 | SSH 配置新增**「是否为跳板机」属性**，选择跳板机后**自动实测拉取有权限的目标机列表**：① **角色区分** `ssh_configs` 新增 `is_jump_host`（默认 False，`_auto_migrate` 自动补列、`database/init.sql` 同步），「SSH 配置管理」表单增加跳板机开关、列表增加跳板机标记列，存量配置默认为目标机，需显式标记后才可作为跳板机；② **下拉按角色过滤** 系统任务弹窗中「SSH跳板机」只列出 `is_jump_host=true` 且启用的配置，「目标机器」不再展示全量配置，未标记跳板机时给出引导提示；③ **自动探测可登录目标机** 新增 `GET /api/ssh/<id>/targets`，选中跳板机后由后端并发（最多 6 线程）以「跳板机 → 目标机」两跳方式执行 `echo __SSH_OK__` 逐台实测登录，仅返回真正可登录的非跳板机配置，不可登录的连同原因进入 `unreachable` 并以「已隐藏 N 台」提示，探测期间下拉显示 loading 并禁用；④ **编辑回显** 打开已配置的 SSH 任务时自动重新探测，原目标机若仍可登录则保持选中，否则要求重新选择；⑤ **服务端强校验** 创建/更新系统任务时跳板机必须是跳板机配置、目标机必须是非跳板机配置（`_normalize_ssh_config_id(value, require_jump_host)`），角色填反、配置停用或不存在均返回 400。`py_compile`、`vite build` 通过，新增 7 组断言（字段默认值与序列化、探测只测启用非跳板机并过滤不可登录、非跳板机配置拒绝探测、update 切换角色、targets 路由、任务角色校验与直连兼容）及 v2.6.68 的 8 组回归全部通过 |
| 2026-11-12 | v2.6.68 | API 类系统任务支持**通过 SSH 跳板机登录目标机执行 curl**：① **执行链路** API 任务新增「执行方式」——本机直连（原逻辑不变）或 SSH 执行；SSH 模式下先建立到跳板机（复用「系统配置 → SSH 配置」中已启用的配置）的连接，再通过 paramiko `direct-tcpip` 通道以该通道为 socket 登录目标机，在目标机上执行 curl，适用于本机无法直达的内网 API；② **curl 转换** 由已配置的 HTTP 请求（方法、URL、Headers、Body、查询参数、加签、占位变量、参数来源）自动生成等价 curl 命令：GET 参数拼接 query，POST/PUT 等使用 `--data-binary` 并自动补全 `Content-Type`，全部参数经 `shlex.quote` 转义，附加 `-w '__CURL_META__:%{http_code}:%{content_type}:%{time_total}'` 回传状态码/内容类型/耗时，stdout 解析后走原有字段映射、成功判定与结果落库链路；③ **数据模型** `system_tasks` 新增 `ssh_config_id`（跳板机）与 `target_ssh_config_id`（目标机），创建/更新时成对校验且必须为启用状态的 SSH 配置，序列化与列表展示同步；④ **安全** 敏感请求头（authorization/cookie/token/secret/key/sign/password）在执行日志与 curl 预览中统一脱敏为 `***`，SSH 密码按既有 Fernet 加密读取，目标机固定使用 SSH 配置中的 IP（不支持参数占位）；⑤ **前端** 系统任务新建/编辑弹窗在 API 类型下新增执行方式单选与跳板机、目标机下拉，列表「关联对象」展示「跳板机 X → 目标机 Y」。`py_compile`、`vite build` 通过，curl 构建（GET/POST/DELETE）、输出解析、两跳 SSH 执行、SSH/直连端到端执行与路由成对校验 8 组断言全部通过 |
| 2026-11-12 | v2.6.67 | 支付圈新闻改为**支付行业垂直源且普通用户不可改**：① **默认源** 从 36Kr 综合科技源切换为移动支付网，覆盖支付牌照公司动态（如度小满支付更名）、银联/央行政策披露（央行支付体系报告）与支付上下游资讯；该站无 RSS，后端新增首页文章解析（按 `/news/YYYYMM/DDHHMMSS.html` 提取标题、链接与发布时间）；② **管理员统一配置** 新增系统配置项 `widget_news_sources`（每行一个来源，最多 5 个），「系统配置 → 个性插件」提供编辑与恢复默认源；移动支付网域名走页面抓取，其余地址按标准 RSS/Atom 解析，多源合并后按发布时间倒序去重取前 10 条；③ **普通用户不可改** 移除个人中心新闻 RSS 输入框，用户配置不再保存 `feed_url`，后端 `/api/widgets/news` 忽略客户端传入的 `feed_url`，统一读取管理员配置；④ **安全与容错** 所有源逐跳校验重定向、拒绝内网地址，单源失败不影响其他源，全部失败才返回错误；⑤ **验证** `py_compile`、`vite build` 通过，真实抓取返回 10 条支付行业新闻并按时间倒序；普通用户携带 36Kr `feed_url` 请求仍只返回支付行业新闻，管理员改为未央网 RSS 后立即生效；浏览器实测普通用户个人中心仅显示「新闻源由管理员统一配置」提示，管理员个性插件配置页可读取并保存 `mpaypass.com.cn` |
| 2026-11-12 | v2.6.66 | 修复**普通用户仍看到未授权插件**：① **根因** 插件状态存放在 Pinia `widgets` store，退出登录时只重置了 app/taskMonitor store，`definitions` 与 `config` 保留上一个账号（通常是管理员）的数据；下一个账号登录后 Layout 重新挂载，但 `load()` 因 `loaded=true` 不会重新请求，导致右侧插件坞和个人中心继续展示上一个账号的插件；② **账号隔离** `widgets` store 新增 `reset()` 并在 `logout()` 时调用，清空插件定义与配置；③ **强制刷新** 插件坞挂载时改为 `load(true)` 强制拉取当前账号权限，并监听 `visibilitychange`，从其他标签页切回时重新校验，管理员撤销授权后无需手动刷新页面；④ **双重过滤** `enabledKeys` 与个人中心表单均按接口返回的 `definitions`（已按角色授权过滤）再取交集，即使配置中存在历史 key 也不会渲染未授权插件。`vite build` 通过；浏览器实测管理员退出后普通用户（仅授权时钟/天气）登录，右侧插件坞与个人中心均只显示时钟/天气，其余插件不再出现 |
| 2026-11-12 | v2.6.65 | 新增**右侧个性化插件坞**：① **插件体系** 后端 `widget_service.py` 集中定义 7 个内置插件（时钟、黄历、天气、支付圈新闻、系统待办、自定义贴图、自选股行情），前端 `widgetRegistry.js` 按 key 注册组件，新增插件只需两边各注册一次；② **分级授权** `Role` 新增 `widget_permissions`（JSON，支持 `all`），管理员在「角色管理」按角色勾选可用插件，管理员默认全部可用，普通角色未授权时不出现在个人中心；③ **个人配置** `User` 新增 `widget_config`（JSON），个人中心新增「个性插件」区块——开关、上下排序、天气城市、RSS 源、股票代码、待办条数、便签文字/颜色与贴图上传，保存后右侧实时生效；④ **插件坞** Layout 主内容右侧新增 `WidgetDock`（300px，可折叠且记忆状态，窄屏自动隐藏），每个插件为独立卡片；⑤ **数据与安全** 天气走 Open-Meteo、行情走腾讯 `qt.gtimg.cn`、新闻走后端 RSS 代理（10 分钟缓存、手动重定向逐跳校验、拒绝内网地址），黄历使用本地农历/干支/建除算法不依赖网络，待办聚合当前用户待处理工单，贴图存储于 `uploads/widgets/<user_id>/`（2MB 图片校验、UUID 文件名）；⑥ **验证** 后端 `py_compile`、前端 `vite build` 通过，真实接口冒烟（登录鉴权、角色授权隔离、配置保存、天气/新闻/行情/待办、贴图上传与读取）全部通过，浏览器实测插件坞与个人中心配置正常 |
| 2026-11-10 | v2.6.64 | 修复**任务已确定仍弹选择/确认卡片**：① **只读任务直接执行** 导出/查询在任务精确匹配且必填参数齐全（查询还需已上传可读 Excel）时，`request_export` / `request_query` 返回 `_auto_execute`，前端直接执行并显示进度/下载卡片，不再弹确认卡片；参数不全或查询无文件时保留原确认/参数卡片；系统任务等写操作仍保留一次确认（参数齐全也不再静默自动执行）；② **查询文件直传** `request_query` 新增 `file_path` 参数，AI 在上传 Excel 后将文件路径传入即可直接执行，后端校验路径范围并读取列信息用于自动匹配参数列；③ **选择卡片去重** 同一轮 AI 已调用 `request_*` 确定具体任务时，后端与前端均跳过对应的 select_options 选择卡片；候选数 ≤1 时也直接跳过，避免唯一任务仍让用户重复选择；④ **提示词引导** list_* 工具描述与默认提示词补充「已能确定唯一任务时直接调用 request_*，只有多候选无法确定时才调用 list_*」，并提示上传表格后将 `file_path` 传给 `request_query`。`py_compile`、`vite build` 通过，自动执行判定（精确/必填缺失/模糊匹配/文件校验）与自动执行卡片元数据自测通过 |
| 2026-11-10 | v2.6.63 | 修复**监督者未感知执行者已调用工具**（监督不同步）：① **AI 对话监督者** 复核使用的工具记录改为跨监督者重试累计——新增 `_merge_tool_results`（按 `tool_call_id` 去重）与 `_all_tool_results`，监督者要求重新生成后，即使执行者复用上一轮工具结果、不再重复调用工具，监督者仍能看到此前调用与结果，不再误判「本次未调用工具」；复核提示同步说明工具记录为累计记录、结果可能截断，避免据此判定未执行/编造；② **工单多Agent监督者** 执行者工具循环新增 `tool_call_count`（统计所有工具调用，含解析/列表类非操作工具与失败调用），监督者审查提示由单一 `tool_executed` 布尔值改为「是否调用过工具 + 调用次数 + 调用记录（截断）」，修复执行者只调用了非操作型工具时监督者看到「未调用工具」而误判返工。`py_compile` 通过，累计合并去重逻辑自测通过 |
| 2026-11-10 | v2.6.62 | AI 聊天附件支持**非表格文件识别读取**：① **上传不再强制解析表格** 新增 `app/utils/file_reader.py` 按扩展名识别文件大类——表格类（xlsx/xlsm/xls/csv）解析行列与预览，文本类（txt/md/json/xml/log/yaml/ini/sql/代码等）读取正文，PDF（pypdf）与 Word(docx) 提取文本，压缩包返回文件清单，图片返回基本信息；上传接口（`POST /api/ai/upload-file`）对非表格文件仅保存并返回 `file_kind` / `file_type_label` / `file_size`，不再报「仅支持表格文件」；② **AI 工具统一读取** `parse_uploaded_file` 升级为通用「解析/读取上传文件」工具，新增 `max_chars`（默认 20000）与 `max_pages`（默认 50）参数，表格参数（sheet_name/columns/preview_rows/values_column）保持不变；③ **前端展示** AI 助手文件卡片与附件条按类型显示图标/类型/大小，非表格文件在消息中提示 AI 调用工具读取后按需求处理，且不再触发查询智能匹配；④ **默认格式** AI 聊天附件默认扩展名扩展为表格/文本/PDF/Word/图片/zip 共 21 种（仍可在系统配置「文件上传」中自定义），`requirements.txt` 新增 `pypdf`。`py_compile`、`vite build` 通过，表格（xlsx/xls/csv）、文本、docx、zip 读取与类型识别自测通过 |
| 2026-11-10 | v2.6.61 | AI 聊天与工单上传附件支持**文件格式配置**：① **系统配置** 新增「文件上传」Tab，可分别维护「AI 聊天附件格式」（默认 `xlsx,xls,csv`）与「工单附件格式」（默认 xlsx/xls/csv/文本/压缩包/文档/图片共 21 种），扩展名无需带点、支持逗号/中文逗号/分号/顿号/空白分隔，保存为系统配置项 `ai_upload_allowed_extensions` / `ticket_attachment_allowed_extensions`，未配置或清空时自动回退默认值；② **后端校验** 新增 `app/utils/upload_config.py` 统一读取配置并规范化扩展名，`POST /api/ai/upload-file` 与 `POST /api/tickets/attachments/upload` 改为按配置校验（错误提示列出当前允许格式）；AI 聊天附件若配置了非表格格式，解析失败时明确提示并清理临时文件，不再返回空行空列；③ **前端联动** 新增 `GET /api/system/upload-formats`（登录即可访问），AI 助手页附件按钮与工单创建页「上传附件」按配置动态设置 `accept` 与提示文案，管理端修改配置后刷新页面即生效。`py_compile`、`vite build` 通过，扩展名规范化（大小写/前导点/中英文分隔符/去重/空值回退）自测通过 |
| 2026-11-06 | v2.6.60 | 修复代付流程 **环境选择失效**（始终走测试环境配置）：① **根因** 发起流程时前端把 `environment`（及 channel/interface_type/real_time/execute_type）放入 `params` 传给 `/api/pay-flow/start`，但 `PayFlowService.start_flow` 只取了 `summary_notify_*`，其余参数被丢弃；执行节点时 `_execute_pay_node` 只读模板节点 action 配置的 `environment`（流程编辑器默认 `test`），导致无论发起时选生产还是测试，始终按节点配置（test）执行；② **修复** `start_flow` 将完整 `params` 以 `_start_params` 键存入流程实例 `context`；`_execute_pay_node` 运行时参数优先、回退节点配置，节点日志标注「环境来源: 发起参数/节点配置」；③ **影响面确认** 直接执行（`/api/pay/execute`）与 AI 工单代付路径 environment 均正常透传，不受影响；`_start_params` 为保留键，不影响条件流转/循环退出按 `nodeId.field` 取 context 的逻辑。`py_compile` 通过 |
| 2026-11-04 | v2.6.59 | Agent 解析 Excel 支持 **提取某列的所有非空值**：① `parse_uploaded_file` 工具新增 `values_column`（列名，大小写不敏感，也支持列字母如 `A`）与 `max_values`（默认 200，上限 1000）参数；② `ExcelReader.get_column_values` 按表头定位列，逐行读取并跳过空值/空白字符串，返回 `{column, values, total_non_empty, truncated}`，列不存在时返回 `error` 提示；③ `ExcelService.parse_file` 新增 `values_column` / `max_values` 透传，仅在传入时返回 `column_values`，其余行为不变。适用于「把某列值交给 AI 做 IN 查询 / 去重核对」等场景。`py_compile` 通过，列名定位、列字母定位、空值过滤、截断标记、列不存在共 6 个断言自测通过 |
| 2026-11-04 | v2.6.58 | 信息查询参数新增 **列表（list）类型**，修复 `IN` 参数被当成单值渲染为 `in ('a,b')` 的问题：① **脚本配置** 脚本管理中「信息查询」参数类型下拉新增「列表」选项（`type: list`），保存到 `params_config`；② **后端识别** `LookupService._normalize_multi_params` 的多值判定由仅 `multi: true` 扩展为 `multi: true 或 type == 'list'`，字符串（含中英文逗号）自动拆分为列表，再经统一渲染层输出 `in ('a', 'b')`；③ **AI 对话参数弹窗** 列表类型参数改用可输入的多选控件（回车添加多个值），必填校验按数组长度判断，回填历史值时自动按逗号还原为数组。`py_compile` / `vite build` 通过，Jinja `IN ('{{ ids }}')`、`IN ({{ ids }})`、传统占位符、`IN (:ids)`、空列表（`IN (NULL)`）自测全部通过 |
| 2026-11-04 | v2.6.57 | 信息查询（lookup）脚本支持 **IN 列表参数**（多值参数）：① **参数规范化** 新增 `LookupService._normalize_multi_params`——按脚本 `params_config` 中 `multi: true` 的参数，把前端/Agent 传来的多值统一规范化为列表（数组过滤空值；字符串按中英文逗号拆分并 strip；空值转 `[]`，渲染为 `IN (NULL)` 即不命中数据）；② **占位符渲染统一** 新增 `format_sql_literal` / `format_sql_list` / `render_list_placeholders`（`sql_template.py`）：`IN ('{{ ids }}')` 与 `IN ({{ ids }})` 两种写法都渲染为 `IN ('a', 'b')`，空列表渲染 `IN (NULL)`；该渲染在动态模板（`sql_template`）、Jinja2 模式与 `lookup_service._replace_placeholders` 三种链路统一生效，普通标量参数行为不变；③ **bind 参数展开** 新增 `LookupService._expand_list_bind_params`：支持 `IN (:ids)` / `NOT IN (:ids)` / `IN (%(ids)s)` 以及不带括号的 `IN :ids` / `IN %(ids)s`，列表值展开为 `:ids_0, :ids_1 ...` 并自动补齐绑定值，空列表渲染 `IN (NULL)`，非 IN 场景单值绑定标量、多值逗号展开；④ **空值边界** 动态模板 `source=param` 的列表参数即使为空也注入 `[]`，使 `{% if ids %}` 正常走 false 分支，避免 `StrictUndefined` 下 `{{ ids }}` 报错。`py_compile` 通过，Jinja / 动态模板 / 传统占位符 / `:param` / `%(param)s` / 空列表共 26 个用例自测全部通过 |
| 2026-11-04 | v2.6.56 | 将系统 Excel 解析能力升级为可供 Agent 独立调用的工具：① **工具真实实现** `parse_uploaded_file` 原为仅返回「文件已上传」的占位实现，现支持传 `file_path`（上传接口返回值）或 `filename`（在 `UPLOAD_FOLDER` 中自动查找最新同名上传文件，兼容 `ai_<id>_原名` 命名），返回**工作表列表**（每表列名/行数）、当前工作表列名与行数、**数据预览**（表头 + 前 N 行，默认 5 行、最多 20 行）；② **可选参数** 支持 `sheet_name` 指定工作表、`columns` 指定预览列（按列名，大小写兼容，未匹配列通过 `missing_columns` 返回）、`preview_rows` 控制预览行数；③ **解析能力下沉** `ExcelReader` 新增 `get_preview_rows`（单元格 datetime/date/time/Decimal 统一转为可 JSON 序列化值，单词长度超 200 字符截断）与 `ExcelService.parse_file`，供工具及后续复用；④ **安全与兼容** 文件路径经 `realpath` 归一化后仅允许 `UPLOAD_FOLDER` / `OUTPUT_FOLDER` 目录内文件，目录外直接拒绝；仅支持 `.xlsx/.xlsm`，其他格式返回明确提示；⑤ **前端** AI 对话上传文件描述中补充 `file_path`，避免 AI 无法定位文件；Agent 工具选项文案改为「解析Excel文件」。`py_compile` 通过，多工作表/指定列/按文件名查找/越权路径拦截等功能自测正常 |
| 2026-11-04 | v2.6.55 | Token统计增强：① **修复趋势粒度切换不刷新图表**——切换「按日/按周/按月」时仅重新拉取数据却未重绘 ECharts（`watch` 只绑定了 `loadTrend`），改为 `loadTrend → nextTick → renderTrendChart`，图表随粒度实时重新渲染（日粒度仍补齐空缺日期）；② **新增模型使用统计** 后端接口 `/api/token-stats/models`（权限 `token_stats`，支持 `days` 时间范围）：解析 `ai_chat_messages.msg_metadata.model`（缺失回退 `ai_chats.model_id` 关联的 `AiConfig.model_name`）按模型聚合对话 Token/输入输出/消息数，并解析 `tickets.ai_models_used`（JSON数组，同工单内同模型只计一次）统计工单使用次数；返回按对话 Token 降序的排名、占比与「最受欢迎」模型（使用次数 = 消息数 + 工单次数最高）；③ **前端统计页新增模型区块**——模型占比环形图（Top8 + 其他，中心标注最受欢迎模型）+ 模型使用排名表格（排名徽标、最受欢迎标签、对话Token/消息数/工单次数多列排序、占比），与时间范围筛选联动。`py_compile`、`vite build` 通过，接口真实数据自测正常 |
| 2026-11-04 | v2.6.54 | 新增**用户词元(Token)使用统计**功能模块：① **统计维度** 总Token消耗 = AI对话消耗（`ai_chat_messages` 中 role=assistant 消息经 `ai_chats.user_id` 归属用户）+ 工单消耗（`tickets.ai_*_tokens` 按提交人 `created_by` 归属），支持**使用场景维度**（全部/AI对话/工单）与**日期时间维度**（近7天/近30天/近90天/全部 + 趋势粒度按日/按周/按月）切换；② **统计页面**（菜单「Token统计」，权限 key `token_stats`）——四张概览卡片（总消耗/AI对话/工单/输入输出细分）、场景占比环形图、消耗趋势堆叠面积图（ECharts）、用户使用量排名表格（前100名，前三名徽标高亮，AI对话/工单/总消耗多列排序与占比进度条）；③ **个人指标** 系统顶部「服务状态」旁新增我的Token消耗标签（hover 明细：总消耗/AI对话/工单/今日/近30天，点击跳转统计页），个人中心新增 Token 消耗统计卡片（总消耗/AI对话/工单/近30天 + 今日/消息数/工单数摘要）；④ **后端接口** 新增 `token_stats_routes.py`（`/api/token-stats/overview`、`/ranking`、`/trend`、`/my`，前三者按菜单权限 `token_stats` 鉴权、`/my` 登录即可）；⑤ **菜单自动合并机制** 新增菜单项在已保存过菜单配置的系统上原先不会自动出现——现启动时通过 `merge_new_menu_items`（`system_routes.py`）对 `MERGE_NEW_ITEMS` 清单做**一次性合并**（SystemConfig `menu_config_merged_items` 记录已合并项，之后完全交由系统地图管理，不会反复强制添加）。`py_compile`、`vite build`、应用启动与四接口真实数据功能自测全部通过 |
| 2026-11-03 | v2.6.53 | 修复**AI对话链路的监督者不读取SKILLS/规则记忆**（v2.6.49 只修了工单链路，对话链路遗漏）：**现象** AI对话中已保存的SKILLS（含通用技能）对执行者生效（回复遵循规则），但监督者复核回复质量、评估确认卡片是否自动执行时**看不到任何SKILLS**——按自己的默认标准审查，无法判断执行者是否遵循了用户保存的规则。**根因（`ai_routes.py`）** 对话级监督者的系统提示词在两处均只取监督者Agent的裸 `system_prompt` 快照——流式链路 `_sup_prompt = _sup_agent.system_prompt or ''`、非流式链路 `_sup_prompt_nc = _sup_agent_nc.system_prompt or ''`——均未像执行者那样注入 `AiService.build_chat_context`（含SKILLS/规则记忆/用户信息），工单链路 v2.6.49 已在 `_build_supervisor_prompt` 注入、对话链路未对齐。**修复** 新增 `_build_chat_supervisor_prompt(sup_agent, user_id, executor_agent_id)` 辅助函数：监督者自身 system_prompt 前置注入 `build_chat_context(user_id, agent_id=执行者AgentID)`——**取执行者的 agent_id 筛选（通用 + 执行者Agent专属技能），保证监督者与执行者看到同一套规则**（注入失败仅告警不影响复核）；流式与非流式两处监督者提示词构建统一改用该函数，覆盖回复复核（`review_response`）、监督者 retry 反馈、工具/确认卡片自动执行评估（`evaluate_tool_action`）全部监督者调用点；流式沿用已有 `user_id` 快照传参，避免生成器执行时 ORM 过期。`py_compile` 通过 |
| 2026-11-03 | v2.6.52 | 修复查询任务「执行成功但 0 行」时**误报生成了结果文件**（导出任务同场景已正确，本次对齐并加固）：**现象** 查询执行成功但未匹配到数据时，日志先提示「工作表 [Sheet1] 未查询到数据，不写入」（WARN），末尾却打出「全部完成，结果已写入: result_xxx.xlsx」（INFO），且任务详情出现下载按钮、点击下载报文件不存在。**根因（后端 `query_service.py`）** 任务终态判定用的是 `total_success == 0`（查询**执行**成功次数）而非**实际写入文件的数据行数**——查询执行成功但返回 0 行时 `total_success = 1`，跳过「未生成结果文件」分支，直接把 `task.output_file` 指向**从未生成的文件路径**并打出「结果已写入」日志；下载路由 `output_file` 非空但磁盘文件不存在，前端误显下载按钮。**修复** ① 新增 `total_written_rows` 统计实际写入行数，终态以**写入行数是否为 0** 判定：无数据时 `output_file = None`、日志明确提示「查询执行完成，但未查询到任何数据，未生成结果文件」（warning），**不再出现**「结果已写入」误报日志；有数据时照常生成文件、下载正常；② 无数据场景进一步区分：所有查询均执行失败（含数据库连接全部失败，新增 `query_exec_error` 标记）时按**失败**处理（error 日志「所有查询均执行失败，未生成结果文件」），不再误标为「未查询到数据」；③ 前端 `QueryExecutor.vue` direct 模式（AI 对话触发）自动下载仅在**有结果文件**时执行，无数据时 Toast 提示「本次未查询到匹配的数据，未生成结果文件」，不再误触发下载弹「文件不存在」；④ 导出任务（`export_service.py`）此前已按「查询成功行数」正确处理无数据场景，本次复核确认多选项部分无数据、zip/xlsx 生成、下载链路行为正确，未改动。`py_compile` 通过 |
| 2026-11-02 | v2.6.51 | AI对话不再显示报错信息的消息气泡（错误统一Toast提示，修复临时气泡删除/重试报"资源不存在"）：**现象** AI对话中会弹出"请求失败，请稍后重试"、"处理失败，请稍后重试"、"AI服务调用失败: …"等错误消息气泡，悬浮出现删除/重试按钮，点击报"资源不存在"，影响体验。**根因** ① 流式 `error` 事件把错误文本写进占位气泡、② `sendStreamMessage` 两处回退 catch 直接向消息列表 push "请求失败，请稍后重试"气泡、③ 后端把"AI服务未配置"、"处理失败，请稍后重试"、"抱歉，本次请求未产生有效输出"等错误占位文本**落库成正式消息**——这些气泡要么是 `Date.now()` 临时id要么是历史错误文本，删除/重试请求打到后端必然404（"资源不存在/消息不存在"）。**修复（前端 `AiChat.vue`）** 流式 `error` 事件不再写入气泡：有已输出的有效内容则保留内容、无内容直接移除占位气泡，错误统一 `ElMessage.error` Toast；两处回退 catch 的错误气泡改为 Toast；新增 `_temp` 临时消息标记（streamMsg/userMsg 创建即标记，`done`/用户消息id同步后清除），临时消息隐藏删除/重试按钮，彻底消除"资源不存在"404；历史消息加载时过滤错误占位文本（含存量数据），`sendMessage` 返回的 `error` 字段转Toast。**修复（后端 `ai_routes.py`）** "AI服务未配置"、"AI重试后仍为空响应"、"AI二次回复失败"三条路径的错误占位文本不再保存为 assistant 消息，改经响应 `error` 字段返回由前端Toast提示。`py_compile` 通过、`vite build` 构建通过 |
| 2026-11-02 | v2.6.50 | 彻底排查并修复「执行者忽视质检官（监督者）返工要求」及「重启/重新发起丢失上下文、未关联规则记忆和SKILLS」：**根因（四点叠加）** ① 执行者返工轮全新构造消息（系统提示+工单内容+反馈），**看不到自己上一轮做了什么**，质检官反馈里"已做X、还缺Y"无从对照；② 质检官反馈仅是一条 user 消息、约束力弱，而系统提示词的"回复以【已处理】开头"诱导口头总结——`if not tool_calls` 纯文本敷衍即算已处理，零强制执行机制；③ 自动验收返工路径 `supervisor_monitor._trigger_executor_retry_with_feedback` 是"简化版只执行一轮"的独立实现（无规则记忆/SKILLS、无多轮工具循环），反馈要求多步时根本做不完，与主循环双实现漂移；④ 重启/重新发起清空 `ai_result` 与协作日志，历史上下文彻底丢失。**修复** ① 新增 `_build_ticket_history_context`（上次处理结果+历史协作记录（执行者处理与质检官意见）+最近评论），单Agent与多Agent执行者提示词统一注入历史上下文（"不要重复已成功操作，重点落实新要求"）；② 反馈轮在系统提示词追加「监督者反馈处理要求（最高优先级）」：逐项落实、必须实际调用工具禁止口头承诺、无法完成须逐项说明、最终回复逐条对应落实情况；并新增**零工具引导重试**——反馈轮首轮未调用任何工具时强制引导重试一次，杜绝口头应付；③ `_trigger_executor_retry_with_feedback` 改为复用统一的 `MultiAgentService._executor_tool_loop`（自动获得SKILLS/规则记忆注入、历史上下文、多轮工具循环、反馈强制落实、零工具重试），消除双实现漂移，async/pending/无法处理分支分别正确流转；④ 重启/重新发起清空 `ai_result` 前先存档到评论（🗂 上次AI处理结果），历史可追溯；另：监督者评估（`trigger_supervisor_evaluate_before_retry`）提示词注入SKILLS/规则记忆，验收（`_supervisor_review`）附上质检官上一轮返工要求供逐项核对是否落实。三个文件 `py_compile`/AST/模块导入自测通过 |
| 2026-11-02 | v2.6.49 | 按代码审查报告修复 AI 执行工单模块 5 项问题（双验证器 2/2 确认）：**① 工单AI执行注入规则记忆与SKILLS（major）** 此前工单执行链路（`ticket_routes._process_ticket_with_ai_async` 单Agent、`multi_agent_service._executor_tool_loop` 多Agent）的系统提示词只含静态规则+Agent `system_prompt`，用户保存的 SKILLS/规则记忆（AgentMemory）只在 AI 对话经 `build_chat_context` 注入、对工单执行完全不生效；现两条执行链路构造消息时均注入 `AiService.build_chat_context(ticket.created_by, agent_id=agent.id)`（含SKILLS/Agent记忆/工具调用记忆），监督者提示（`_build_supervisor_prompt` 与 `_supervisor_confirm_pending`）同步注入，保证工单执行与AI对话遵循同一套规则记忆与SKILLS。**② 流式插话真正被AI采纳（major）** 此前插话消息注入 `messages` 后直接清空/中断工具循环，无任何代码重新请求AI——本回合AI不回应插话、已宣告未执行的工具调用被静默丢弃，与接口"AI将立即采纳"承诺相悖；现插话统一在工具循环顶部处理：注入上下文后**取消本轮待执行工具调用**（以系统提示告知AI计划已取消、可重新调用），并经循环尾部的请求环节**重新发起AI请求**让AI结合插话重新决策（循环条件增加 `_interrupt_requery` 支持无工具调用时也进入重请求），待执行工具不再被静默丢弃。**③ save_skill 写入Agent归属（minor）** 保存技能时传入并写入 `agent_id`（保存到当前Agent作用域，无Agent为通用技能），同名判重条件增加 `agent_id`，修复通用/专属技能互相覆盖与归属丢失。**④ send_email 附件路径白名单（major，安全）** `attachment_path` 此前仅检查存在性即可读取并邮件外发服务器任意文件（配置/密钥外带风险）；现 realpath 归一化后限制在 `OUTPUT_FOLDER` 输出目录白名单内，目录外路径直接拒绝。**⑤ 流式 agent_id 会话兜底（minor）** `send_message_stream` 中 `agent_id = data.get('agent_id')` 二次赋值丢弃"请求体→会话保存→默认Agent"兜底，请求体省略 agent_id 时会话Agent的提示词/工具过滤/监督者/记忆维度全部失效；现删除重复取值，与非流式链路一致。四个文件 `py_compile`/AST/模块导入自测通过 |
| 2026-10-30 | v2.6.48 | 修复信息查询（lookup）脚本**不支持动态模板脚本**（`is_template` / `sql_template` / `template_config`）——v2.6.47 的"用户配置错误"归因被用户否定，真正的根因是引擎适配缺失：**现象** 脚本 36「商户资料图片查询」`is_template=1`、`sql_template` 是写法完全正确的 Jinja 模板（`{% if id_card %}` / `{% if channel_merchant_no %}` + 手写引号），但 lookup 执行链路只读 `sql_text`（旧版从模板预览复制来的错误 SQL），导致传入的 `channel_merchant_no` 被完全忽略、`id_card` 与字面量 `'<参数:id_card>'` 比较，永远 0 行。**修复①（`lookup_service.py`）** SQL 来源判定改为与查询/导出脚本（`ExportService._prepare_script_sql`）一致——`script.is_template and script.sql_template` 时以 `sql_template` 为 SQL 来源，否则沿用 `sql_text`；新增动态模板分支：参数名集合并入 `template_config` 的变量名（保证用户/AI 传入的参数键能被识别），渲染走 `render_sql_template(script.sql_template, script.get_template_config(), resolve_script_template_params(None, script), export_params=params_values)`；渲染后的 SQL 已内联字面量，校验用 `allow_inline_params=True`（否则会被"WHERE 子句中缺少参数占位符"误判）；日志打印 `Lookup SQL来源: 动态模板(sql_template) / 普通SQL(sql_text)`。**修复②（`sql_template.py`，影响查询/导出/信息查询三处）** `source=param` 且参数未填写时，`text`/`number` 变量不再回退到 `config.default`——`default` 多为配置示例值（如 `'XXXXX'`），回退会让空参数变成固定过滤条件 `mi.id_card = 'XXXXX'`，与模板里 `{% if id_card %}` 的"空值跳过条件"意图直接冲突；改为跳过该变量，交由模板自身的 `{% if %}` / `default` 过滤器处理（`date`/`date_range` 类型仍保留原有自动计算回退）。**实测（脚本 36 真实配置）** 仅传商户号 → 渲染出 `AND m.\`code\` = '230303852113172'` 且 `id_card` 条件自动跳过，执行返回 1 行真实图片地址；仅传身份证号 → 只保留身份证条件；两者都不传 → `WHERE 1 = 1` 全量；非模板脚本（20/21/28，`:param` bind 形态）回归行为不变 |
| 2026-10-30 | v2.6.42 | 修复信息查询（lookup）脚本报"SQL配置验证失败"（含校验器两处误报与可选参数渲染缺陷）：**根因①（校验器误报-多行SQL）** `sql_validator.py` 的 `_check_basic_syntax` 中 `SELECT\s+.+\s+FROM` 正则未加 `re.DOTALL`，`.` 不跨行，导致列名换行书写的多行 SELECT 被误判"SELECT 语句缺少 FROM 子句"；**根因②（校验器误报-占位符形态）** 同一函数的 WHERE 检查与 `_extract_parameters` 只识别 `:param` 一种占位符，使用 `{{param}}` 写法的脚本被误判"WHERE 子句中缺少参数占位符"——两项叠加使 `LookupService.execute_lookup` 第 69 行对原始 `sql_text` 的校验直接失败并返回"SQL配置验证失败，请联系管理员"。修复：正则加 `re.DOTALL`；WHERE 占位符检查与参数提取统一兼容 `:param` 与 `{{param}}` 两种形态（回归用例验证无 FROM / 无占位符 / 多语句 / 注释 / 引号不匹配 / UNION 注入仍被拦截，未放宽安全边界）；**根因③（lookup 引擎不支持 Jinja2 控制结构）** lookup 链路直接校验并执行原始 `sql_text`，`_replace_placeholders` 仅做 `{{param}}` 文本替换（自动包裹单引号并转义），**不渲染** `{% if %}` / `{%- set -%}` 等 Jinja2 控制结构——Jinja2 模板写法（仅查询/导出脚本的 `sql_template` 支持）会把这些标签原样发给 MySQL 造成语法错误；且 `{{param}}` 由替换器自动加引号，SQL 中切勿再手动包单引号（否则渲染出 `''value''` 双引号字面量同样报语法错误）；**根因④（可选条件缺参即残留字面量）** 前端 `AiChat.vue` 与 AI 链路只传**非空**参数，`_replace_placeholders` 原先对未传参数原样保留 `{{param}}`。修复：未传参数按空字符串 `''` 渲染，从而支持 `({{param}} = '' OR col = {{param}})` 可选过滤条件写法——不传该参数时条件恒真不过滤，传入时按值过滤。信息查询脚本推荐写法：``WHERE 1 = 1 AND ({{id_card}} = '' OR mi.id_card = {{id_card}}) AND ({{channel_merchant_no}} = '' OR m.`code` = {{channel_merchant_no}})`` |
| 2026-10-30 | v2.6.45 | AI 对话中信息查询（lookup）参数确认执行后，结果回传 AI 续轮汇总：**现象** 在 AI 助手对话中经参数对话框确认并直接执行信息查询脚本后，界面渲染出结果卡片，但 AI 的回复就停在这里——用户还得自己读表格，AI 无法基于查询结果继续对话（查询任务/导出任务等走确认卡片的链路同样只落卡不回传，但本次按需求仅处理信息查询）。**背景（两条执行路径）** ① 路径 A：AI 通过工具调用（`_tool_request_lookup`）触发的信息查询由后端流内直接执行，结果（results/columns/row_count）已作为工具结果回传 AI，AI 能正常汇总；② 路径 B（本次修复对象）：用户在前端参数对话框中确认参数后，`AiChat.vue` 的 `doExecuteLookup` **直连** `/api/lookup/execute` 执行并渲染结果卡片，此前执行结果不会作为续轮输入传给 AI，对话中断。**修复** `doExecuteLookup` 执行完成（成功或失败）后新增回传逻辑：先 `saveMessageState` 持久化卡片，再由新增的 `buildLookupFeedbackContent(script, params_values, cardMsg)` 构造结构化结果摘要文本，经 `sendStreamMessage`（沿用当前选中模型/智能体）触发 AI 续轮回复。**摘要构造规则** 成功时：脚本名 + 参数键值 + 总行数 + 字段列表 + 前 20 行 Markdown 表格预览（`escapeCell` 转义竖线、换行转空格、单元格截断 200 字符，超 20 行附"仅展示前 N 行"说明），并提示 AI"提炼关键信息，不要逐行罗列"（防 token 爆炸）；失败时：错误信息 + 建议提示（检查参数/稍后重试/转人工）；行数为 0 也回传（提示"无数据行"让 AI 向用户说明未匹配到数据）。`cardMsg._feedback_sent` 标志防重复触发，回传本身异常静默不影响卡片展示。其他类型脚本（查询/导出/系统任务）本次不动 |
| 2026-10-30 | v2.6.46 | 信息查询（lookup）执行日志增强——打印最终渲染 SQL 与每库行数，并澄清 bind 参数为空的含义：**背景** 用户反馈"明明传了参数，但日志里 bind 参数是空 []，是不是哪里有问题导致查不出数据"，要求"信息查询动态 SQL 最终渲染出来被执行的脚本也在日志里打印一下"。**结论（空 bind 非 bug）** `Lookup SQL bind参数: []` 是正常现象——Jinja2 模式（`{% if %}` 控制语法）参数经 `{{ param }}` 直接内联进 SQL 文本、传统模式由 `_replace_placeholders` 替换为带引号字面量，渲染后的 SQL 中本就没有 `:param` / `%(param)s`，bind 自然为空；执行时 `filtered_params={}` 传给 `text(sql)` 完全合法，不会导致查不出数据。**真正风险点** Jinja 模式下 SQL 作者若未手写引号（如 `m.code = {{ channel_merchant_no }}`），渲染出 `m.code = 230303852113172`——VARCHAR 列会被 MySQL 隐式转数字比较，含字母/前导零的编码号匹配失败——此问题从原有日志无法判断，必须打印最终 SQL 才能确认。**修复（`lookup_service.py` 纯日志增强，无逻辑变更）** ① 渲染完成后、执行前打印 `Lookup 最终执行SQL`（超 4000 字符截断）；② bind 参数日志补充"为空=参数已内联，属正常"说明，避免误判；③ 每个数据库查询完成后打印该库行数（`Lookup 查询执行完成 [数据库: x]: N 行`）；④ 返回前打印汇总行数（`Lookup 执行汇总: script_id=x, 共 N 行`）。实测：Jinja 带引号/不带引号两种写法、传统 `{{param}}`、`:param` 四种形态渲染与 bind 提取行为全部符合预期 |
| 2026-10-30 | v2.6.47 | 修复信息查询脚本 SQL 混入预览占位文本导致永远查不出数据（新增 fail-fast 检测）：**现象** 用户按 v2.6.46 加的日志重试后发现"最终渲染出来真正执行的 SQL 是错的"——`Lookup 最终执行SQL` 显示 `WHERE 1 = 1 AND mi.id_card = '<参数:id_card>'`。**根因（脚本配置错误，非引擎缺陷）** `<参数:id_card>` 是模板预览（`sql_template.py` `get_template_preview` 为"取自执行参数"的模板变量注入的占位文本）专用格式，被原样保存进了脚本的 `sql_text`（多因从预览结果复制 SQL）；且该 SQL 中没有 `channel_merchant_no` 的任何过滤条件——用户传入的商户号被完全忽略，`id_card` 在与字面字符串 `'<参数:id_card>'` 比较，永远匹配不上，静默返回 0 行。**修复（`lookup_service.py`）** 渲染前新增占位符泄漏检测：`sql_text` 中含 `<参数:...>` 形态文本时直接返回失败，`error_message` 明确指出占位符名称与修复方式（"SQL 配置错误：包含未替换的占位符 `<参数:id_card>`（疑似从模板预览复制），请在脚本中改用真实参数引用（`{{ param }}` 或 `:param`）"），并记 error 日志——替代原先"语法合法 → 静默执行 → 0 行"的困惑路径。**用户侧修复方式** 在脚本管理中把该 SQL 的 `'<参数:id_card>'` 改为真实参数引用，如 Jinja 模式：``WHERE 1 = 1 {% if id_card %}AND mi.id_card = '{{ id_card }}'{% endif %} {% if channel_merchant_no %}AND m.code = '{{ channel_merchant_no }}'{% endif %}``（引号手写）。实测：错误 SQL 单/多占位符均被检出并给出明确错误，Jinja/传统/`:param` 三种正常形态无误报 |
| 2026-10-30 | v2.6.44 | 修复查询/导出执行成功后误报"本次未查询到匹配的数据，未生成结果文件"且无下载按钮：**现象** 实时日志显示"工作表 [Sheet1] 结果已写入: 1313行数据"、"全部完成, 结果已写入: result_20261030_135421.xlsx"（文件确实生成），但执行完成后页面却弹出"未查询到匹配的数据"警告，下载按钮消失。**根因（SSE 事件契约缺陷）** `query_routes.py` `/api/query/stream/<task_id>`（及 `export_routes.py` 同类端点）的生成器每次循环发两类事件：进度/日志变化的**中间事件**与终态 **final 事件**（仅 final 带 `output_file`）。任务完成时后台线程 commit（status=completed + output_file + progress=100 + 完成日志），SSE 下一轮循环因"进度/日志变化"先发出中间事件——该事件同样带 `status: 'completed'`，而前端 `QueryExecutor.vue`/`ExportExecutor.vue` 的 `onmessage` 一见终态立即 `eventSource.close()`，**紧随其后发出的、带 `output_file` 的 final 事件永远收不到**；前端 `taskStatus.output_file` 为 undefined，落入 `status === 'completed' && !output_file` 分支误报无数据。**修复** 中间事件补齐 `output_file` 字段（与 `profit_share_routes.py` 的 SSE 既有写法对齐）——前端在中间事件关闭连接时也已拿到文件路径，下载按钮正常显示；真正无数据的任务（后端置 `output_file=None`）仍正确提示。两处路由同步修复，编译通过 |
| 2026-10-30 | v2.6.43 | 信息查询（lookup）脚本支持 Jinja2 语法：**功能** `sql_text` 含 `{% %}` / `{# #}` 控制语法即自动进入 Jinja2 模板模式（完整 Jinja2 语义：`{% if %}` 可选条件、`{% set %}` 变量、`{% for %}` 循环、`| trim`/`| default`/`| join` 等过滤器、辅助变量 `now`/`today`/`current_month`/`current_year`）；不含控制语法的旧脚本沿用原有 `{{param}}` 自动加引号语义，两种模式按内容自动判别、互不影响（53 项断言实测：用户原始 Jinja SQL 四种参数组合全部渲染正确、旧写法回归无变化、注入拦截不放松）。**实现** ① `sql_template.py` 新增共享函数 `has_jinja_syntax`（模式检测）、`render_jinja_structure`（占位值结构渲染，校验/预览用）、`render_jinja_with_params`（真实值渲染，`finalize` 钩子做 SQL 值安全化——单引号 `''` 化转义、`None`→`''`、`bool`→`1`/`0`、list→逗号拼接；**不自动加引号**，引号由 SQL 作者手写如 `'{{ id_card }}'`，与查询/导出脚本的 `sql_template` 语义对齐）；② `lookup_service.py` 重构 `execute_lookup`——参数映射提前到渲染之前（Jinja context 需要映射后的参数名），Jinja 模式先"占位值结构渲染 + 校验"（避免参数值中的 `; -- union select` 触发注入模式误报，校验的是模板结构而非参数值）再"真实值渲染执行"，模板解析/渲染失败返回"SQL配置验证失败，请联系管理员"；③ `sql_validator.py` 的 `validate()` 新增 `allow_inline_params` 参数——为 True 时跳过"未检测到查询参数"警告与"WHERE 子句中缺少参数占位符"检查（参数已内联），危险关键字/注入模式/括号引号匹配/FROM 检查照常；④ 修复 `_extract_bind_params`——先剔除单引号字符串字面量再提取 `:name`，避免内联值中的冒号（如时间 `'12:30'`、URL）被误识别为 bind 参数导致误报"缺少查询参数"；⑤ `{{param}}` 提取与替换正则放宽为容忍空格与过滤器（`{{ id_card | trim }}`）。**联动** `script_routes.py` 的两个 validate 端点（`POST /api/scripts/<id>/validate` 与 `POST /api/scripts/validate`）同步 Jinja 感知——脚本管理页"验证"按钮对 Jinja 脚本先结构渲染再校验，不再误报 |
| 2026-10-12 | v2.6.40 | 下载结果文件时对「未查询到数据」等情形给出**明确原因**，不再统一笼统提示「文件被清理或者不存在」：①（后端）`download_routes.py` 的 `/api/download/<file_id>` 细化失败分支——任务不存在、`output_file` 为空且已完成且 `total_rows=0`（**未匹配到数据，未生成结果文件**）、已完成但未生成文件、任务失败/取消（回显 `error_message`）、任务未完成、`output_file` 有值但磁盘文件已被定时清理，分别返回对应 `message`；②（前端根因）四处下载逻辑（`ExportExecutor.vue` / `QueryExecutor.vue` / `History.vue` / `Dashboard.vue`）原先用 `fetch(url, { method: 'HEAD' })` 预检，**HEAD 响应无 body**，`check.json()` 解析必然失败并回退到默认文案，导致后端即便返回具体原因也**永远显示笼统提示**；现改为 HEAD 失败时再用 GET 读取后端 `message`（仅失败路径，且此时为小体积 JSON 错误，不影响大文件下载的用户手势）；③（详情页）导出/查询执行页在 `status=completed` 且 `output_file` 为空时，用 `el-alert` 提示「本次未查询到匹配的数据，未生成结果文件」替代下载按钮，历史/仪表盘详情页下载按钮增加 `output_file` 存在性判断 |
| 2026-10-12 | v2.6.39 | 修复 AI 对话下达任务指令时系统任务/导出等**重复执行**（多重幂等加固）：根因①（后端-监督者 retry 重跑副作用）流式 `/chats/<id>/send-stream` 的监督者复核熔断条件原先只看 `any_card_created`，而**自动执行的系统任务**（`auto_executed=True`，`ai_routes.py` L2572 分支）与**监督者自动评估通过**（`_supervisor_auto_exec`，L2608 分支）两条分支都只落库不建确认卡、**未置位该标志**，于是监督者判定 `retry` 时 `continue` 重入外层循环、**重跑工具阶段**导致副作用真实执行两次并再次 `yield tool_results` 触发前端二次自动执行；修复：新增 `any_side_effect` 标志——上述两条分支及 `create_ticket` 立即建单分支（`ticket_id` 存在时）置 `True`，并将其纳入监督者熔断条件（`any_card_created or any_side_effect or request_failed`），一旦本轮已产生不可回滚副作用即禁止 retry；②（后端-请求级幂等守卫）`AiService._tool_request_system_task` 在自动执行（API/脚本）前新增基于 Flask `g` 的**请求级幂等缓存**（key = `任务ID + 任务类型 + 排序后参数JSON`），命中即直接复用上次执行结果并告警跳过，覆盖同一请求内的监督者 retry / 故障转移重入 / 链式循环重复调用 / 非流式二次回复再次执行工具（`stream_with_context` 保证同一请求含 retry 共享同一 `g`）；③（前端-自动执行幂等）`AiChat.vue` 的 `handleToolResults` 入口按 `tool_call_id` 去重（组件级 Set，超 500 清空），避免同一工具结果事件被重复处理；`doExecuteSystemTask` 补「执行中/已完成」防重守卫（与 `confirmExport` 一致，仍允许失败后重试） |
| 2026-10-12 | v2.6.38 | 修复自动导出「下次执行时间」显示多出 8 小时：根因是创建/更新路由与调度器**存储口径不一致**——调度器 `_check_and_execute` 按北京时间算出后用 `astimezone(timezone.utc)` 存 **naive UTC**，而路由 `auto_export_routes.py` 的 create/update 用 `croniter(cron_expr).get_next(datetime)`（未传起始时间，以**本机朴素时间**为基准）得到的是**北京墙钟时间**却未做时区转换直接落库；展示层 `AutoExportTask.to_dict` 统一用 `beijing_isoformat`（按 UTC 再 +8）输出，于是路由写入的 `10:00` 被当成 UTC 又 +8 → 列表显示 **18:00**（如「每季度首月 7 日 10:00」Cron `0 10 7 1,4,7,10 *` 显示为 2027-01-07 18:00:00）。修复：新增共用函数 `compute_next_run_at(cron_expr, shift=False)`（按北京时间取 `get_next`，顺移后统一 `astimezone(timezone.utc)` 转 naive UTC），调度器与创建/更新路由全部改用它，杜绝两条路径口径再次错位；同时移除路由中因此不再使用的 `datetime` / `shift_to_next_workday` 导入 |
| 2026-10-12 | v2.6.37 | 修复自动导出邮件通知彻底不触发（完成回调链路断裂）：根因是 `_execute_auto_task` 挂载的完成回调 `on_complete=lambda tid, tstatus: _on_export_complete(app, auto_task.id, tid, tstatus)` **在 lambda 内延迟读取 `auto_task.id`**——回调须等后台导出线程跑完（数秒~数分钟）才执行，届时调度器 `_check_and_execute` 的 app 上下文早已退出、session 被 `db.session.remove()` 分离，且循环末尾的 `db.session.commit()` 又把实例 expire，于是读取 `auto_task.id` 抛 `DetachedInstanceError`；该异常随即被 `_execute_export_background` 中包裹回调的 `except Exception: pass` 静默吞掉，回调**从未进入** `_on_export_complete`——邮件不发送、执行日志无任何「邮件通知」记录、应用日志亦无痕（这正解释了 v2.6.36 补齐日志后仍「看不到任何记录」）。修复：① 调用前**提前取出** `auto_task_id = auto_task.id`（纯整数），lambda 仅引用该局部变量，彻底切断对已分离 ORM 实例的延迟访问；② 新增 `_invoke_on_complete` 统一封装回调调用，回调异常改为记录 error 日志（含 `exc_info`），不再 `pass`；③ `_notify_log` 写执行日志失败时同样记录错误并 `rollback`；④ `_on_export_complete` 入口新增「导出完成回调触发」info 日志，便于在应用日志中确认回调是否真正执行 |
| 2026-10-12 | v2.6.36 | 自动导出邮件通知日志写入任务执行日志（排查漏发）：`send_auto_export_notification` 内部新增 `_notify_log` 辅助函数，将邮件通知全链路关键节点——任务未启用通知、SMTP 主机/账号/密码未配置、通知邮箱为空、附加文件就绪/附件文件不存在、连接 SMTP（主机端口发件人收件人）、部分收件人被拒绝、发送成功、发送失败（含异常详情）——在写应用日志的同时同步追加到导出任务执行日志（`query_task.logs`，前端任务详情执行日志中可见，自动执行与手动重发均覆盖）；`_on_export_complete` 完成回调自身处理失败时也向任务执行日志补写 error 记录（`query_task` 为 None 的触发失败路径仅写应用日志）。修复此前"自动导出未收到邮件时执行日志中无任何邮件相关记录、无法定位卡点"的问题 |
| 2026-10-11 | v2.6.35 | 自动导出任务 Cron 快捷设置 + 遇非工作日顺移：① 配置页「Cron表达式」新增**快捷设置下拉**（每天08:00/每天00:00/每周一08:00/每月1日08:00/**每季度首月7日10:00**/每年1月1日00:00），选择后自动填入表达式，仍保留手写输入框供微调；② 新增「遇非工作日顺移」开关（`shift_to_next_workday`）——标准 Cron 无法表达「遇休息日顺延」，故在调度层补偿：任务开启后，调度器与创建/更新接口在按 Cron 算出计划时间（上次/下次触发）后，若落在**周六/周日**则向后顺移到**下一个周一**（保持时分不变）再参与触发判断与 `next_run_at` 展示；③ 模型 `AutoExportTask` 新增列 `shift_to_next_workday`（默认 False），经 `_auto_migrate` 自动加列并同步 `database/init.sql`；创建/更新路由白名单接入该字段；④ 说明：本例「每季度首月第 7 天上午 10 点」本身即可用标准 Cron `0 10 7 1,4,7,10 *` 表达，预设下拉已内置该表达式 |
| 2026-10-11 | v2.6.34 | 修复自动导出任务邮件通知漏发且无任何反馈（可观测性缺陷）：① `send_auto_export_notification` 原实现将「任务未启用通知/SMTP 主机/账号/密码未配置/通知邮箱为空」等前置条件不满足以及整段发送逻辑的所有异常**全部静默 return/吞掉**，导致「已开启邮件通知和附件发送却未收到邮件」时系统无任何日志与提示可查；现改为统一返回 `(success, message)`，前置条件不满足返回明确的失败原因文案，发送过程异常以 `exc_info=True` 记录完整堆栈；② 修改本地导出完成的回调 `_on_export_complete`——原先裸调用通知函数、异常同样被上层静默丢弃，现包裹 try/except 并消费返回值，未完成/失败时写入 warning/error 日志（含自动导出任务名与失败原因）；③ 修复 `/api/auto-export/<id>/resend-email`「重发邮件」接口两处缺陷——接口内引用了**未定义的 `logger`**（一进入错误分支即 `NameError`）、且无论发送结果如何都无条件返回成功；现补 `import logging` 与模块级 `logger`，并按通知函数真实返回值返回（失败时 HTTP 500 + 具体原因，成功时记录操作日志），彻底消除「操作了却如石沉大海」的迷惑 |
| 2026-10-11 | v2.6.33 | 自动导出任务时间范围参数自动补全时分秒：① 后端 `resolve_auto_params` 的全部 8 个 `range_*` 动态表达式（本月/上月/本年/去年/本季/上季/近7天/近30天）解析时，除日期外补齐时分秒——`{参数}_start` 补 `00:00:00`、`{参数}_end` 补 `23:59:59`，确保按整段时间查询时结尾当天数据不被漏掉；② 前端自动导出任务配置页「自定义固定值」范围选择器由 `daterange`（`YYYY-MM-DD`）升级为 `datetimerange`（`YYYY-MM-DD HH:mm:ss`，配 `default-time` 起始 `00:00:00`/结束 `23:59:59`），与手动导出页（v2.6.29）保持一致；③ 范围动态表达式预览文案同步显示补全后的时分秒；④ 修复编辑任务时「自定义固定值」范围无法回填的问题（保存时拆分为 `{参数}_start`/`{参数}_end`，回填时重新组装为数组，并对历史仅日期数据自动补时分秒） |
| 2026-10-10 | v2.6.32 | 修复导出列名预览不随用户参数动态变化（动态 SQL 别名未生效）：导出预览列名与最终表头在模板脚本（动态 SQL）场景下**重新渲染了一次模板却未传入导出参数**，导致「变量来源=`param`」（取自执行参数）的模板变量取不到用户在导出页填写的值，别名保持静态（如 `` `{{ period }}新增商户数` `` 恒显示为 `新增商户数`）。现改为直接复用 `_prepare_script_sql` 返回的**已按导出参数完成渲染与占位替换**的最终 SQL 提取列名——`preview_columns`（预览）与 `_execute_export_background`（实际导出表头）均不再二次渲染，使表头随用户填写的参数动态变化，并保证预览与实际导出一致 |
| 2026-10-10 | v2.6.31 | 修复导出列名解析无法识别反引号/引号包裹的别名：`SQLValidator.extract_column_names` 提取别名时原正则 `\s+AS\s+(\w+)$` 与 `\s+(\w+)$` 仅支持裸标识符，遇到 MySQL 反引号引用的别名（如 `` AS `2026年的10-10月新增商户数` ``、`` `...交易金额(单位: 元)` ``）匹配失败，导致该列退化为 `CASE`/`SUM` 等函数关键字名；现统一引入标识符模式，兼容反引号 `` `name` ``、双引号 `"name"`、单引号 `'name'` 及裸 `name` 四种别名形式（同时覆盖 AS 别名、无 AS 别名、`IF()`/`IFNULL()` 剩余别名），使含中文、括号、空格、连字符的复杂别名均能正确解析 |
| 2026-10-10 | v2.6.30 | 导出执行前自动预览 SQL 解析列名：导出执行页进入第 3 步「执行导出」时自动请求后端解析列名并展示，供用户核对表头后再执行。① 后端将 `_execute_export_background` 中「参数归一化 + 日期范围拆分 + 全部/neq/多值处理 + SQL 模板渲染」逻辑抽取为可复用的静态方法 `ExportService._prepare_script_sql`，供预览与实际执行共用，保证预览列名与最终导出表头一致；② 新增 `ExportService.preview_columns` 服务方法（复用同一归一化逻辑 + `SQLValidator.extract_column_names`，不访问数据库）与路由 `POST /api/export/preview-columns`（复用登录鉴权与 `type=='export'` 校验，返回 `[{script_id, script_name, columns, error}]`）；③ 前端 `api.export.previewColumns` 新增接口，`ExportExecutor.vue` 将执行参数构建抽取为 `buildExportParamsValues` 并与预览共用，进入第 3 步自动加载、展示每个导出选项解析出的列名（带序号标签、列数统计），对模板渲染失败/解析失败给出提示，并附「列名由 SQL 自动解析、复杂语句可能存在偏差」的核对提示 |
| 2026-10-10 | v2.6.29 | 时间范围参数默认时分秒 + 数据库连接韧性增强（修复长查询报错）：① 导出执行页时间范围参数（datetime 类型）增加 `default-time`，选择日期后起始时间默认 `00:00:00`、结束时间默认 `23:59:59`；② 修复导出的长查询在 60 秒左右报 `(pymysql.err.InternalError) Packet sequence number wrong - got 45 expected 0`——根因是 pymysql 连接级 `read_timeout`/`write_timeout` 硬编码为 60 秒，长查询被 socket 超时掐断后连接残留响应包被污染；现将 socket 超时改为可配置 `socket_timeout`（默认 300 秒），并在执行前按查询超时自动提升（`_ensure_socket_timeout`，不足则 dispose 连接池重建）；③ 将 `packet sequence`/`malformed packet`/`out of sync` 等纳入连接错误识别，触发自动 `_reconnect` 重试；④ 查询执行/批量查询均改为「重试外壳 + 单次执行」，出错时 `connection.invalidate()` 废弃被污染连接、确保游标 `result.close()`；⑤ 重构 `get_connection`（拆分为 `_connect_with_retry` + 单次 yield），消除 contextmanager 重复 yield 导致的 `generator didn't stop after throw()` 隐患 |
| 2026-10-10 | v2.6.28 | SQL 模板变量改为直接复用「参数配置」（修正 v2.6.27 方向）：① 脚本管理模板变量「变量来源」由「配置参数生成/用户执行时填写」调整为「配置参数生成/取自执行参数」——来源=`param` 时选择已有参数，范围参数可再指定取「整体值/起始值/结束值」，并以 `param`/`param_part` 绑定；② 后端 `render_sql_template` 新增 `export_params` 入参与 `_resolve_param_value` 解析（普通参数直接取值，范围参数支持 `{参数名}_start`/`{参数名}_end` 拆分取值，兼容数组与逗号字符串），导出执行流程调整为「参数归一化（含日期范围拆分）→ 渲染模板 → 占位替换」，使模板变量直接引用用户在导出页填写的参数；③ 移除查询执行页与导出执行页此前新增的独立「模板变量（执行时填写）」输入区及相关逻辑，统一走「参数配置」；④ `get_template_preview` 预览时为「取自执行参数」变量注入占位值，避免预览因缺少运行参数而报错 |
| 2026-10-10 | v2.6.27 | SQL 模板变量支持「用户执行时填写」：① 脚本管理模板变量新增「变量来源」选择（配置参数生成 / 用户执行时填写），来源为"用户填写"的变量显示"执行时填写"标签，配置区简化为提示文案(placeholder)+默认值(不填则执行时必填)；② 查询执行页（第3步）与导出执行页（第2步）新增"模板变量（执行时填写）"分组输入区，按脚本分组展示、无默认值自动标记必填并校验、数字类型自动转换、预留默认值可留空；③ 后端打通模板变量传递全链路：`get_template_preview` 预览支持传入参数，查询/导出执行与重试接口均接收 `template_params`（按脚本分组 `{scriptId:{变量:值}}`，兼容扁平结构，新增 `resolve_script_template_params` 解析），重试任务携带当前填写的模板变量重新执行 |
| 2026-09-23 | v2.6.26 | AI宠物毛绒仿真质感+五官升级修复：① 修复——10个宠物根节点补上专属类名(robot/cat/bunny/panda/bear/fox/frog/koala/pig/chick)，使v2.6.24的五官升级(眼白+瞳孔+高光)与--pet-ink个性瞳色真正生效（此前 .creature.cat 等分类选择器从未匹配，只有mood表情规则生效，眼睛仍是实心点）；pet-moods.css 重写，mood表情规则统一 !important 保证表情稳定压过基础五官与工作态，frog/panda 眼睛补 position:relative 防止高光错位；② 新增 pet-fur.css 毛绒/仿真质感——9只小动物统一「呼吸起伏」动画(脚底原点轻微向上生长，活体感)；头/身体用立体球形径向渐变(光源左上)替代扁平线性渐变；同色柔边光晕+内高光(顶)+内阴影(底)模拟毛绒褶皱与厚度；小猫/小熊/狐狸/熊猫/小猪/考拉/小鸡各自毛色高光，兔子雪白绒毛、小鸡鹅黄绒毛、考拉灰蓝绒毛；青蛙走光滑釉面光泽路线(高对比高光，符合两栖动物无毛特征)；兔子/小熊/熊猫补齐闲时耳朵轻微摆动(工作中由scoped接管) |
| 2026-09-23 | v2.6.25 | AI宠物「努力工作/任务完成」状态机：① 工作态聚合——hasTasks 从「仅工单」扩展为「工单指派(polling) + 对话下达任务指令(chat_start/chat_end事件)」双源，宠物对话框handleSend/断线恢复resumeActiveStream、AI助手页sendMessage/sendStreamMessage在请求开始时emit chat_start、结束时emit chat_end（含AbortError手动终止标记ok:false），工单完成靠fetchTasks前后数量diff检测；② 工作态零互动——工作中清空闲时气泡并暂停闲时排程，围观(runPeek)/闲聊/滚动/偷袭全部跳过，仅保留任务进度播报气泡轮播；③ 完成蹦起庆祝——工单清空或chat_end(ok)时宠物弹跳庆祝(WAAPI两次递减跳)+兴奋表情+「耶！任务搞定，交给我就是快⚡」等5条完成话术，2秒内刚出过文件提醒则去重跳过、手动终止不庆祝；④ 工作表情轮换——working弧线眼之上叠加focus(💪举拳加油)/think(💭思考泡泡+视线抬高)每6~11秒随机切换，闲时表情系统(happy/curious/sneaky/proud/excited/dizzy/sleepy/alert)照常，两种状态都有丰富恰当表情变化 |
| 2026-09-23 | v2.6.24 | AI宠物互动观察者+表情系统：① 新增轻量事件总线 petBus.js，查询执行页/导出执行页在任务提交时 emit operation、任务完成产出文件时 emit file_ready，AI助手页（导出/查询/分润完成）与宠物对话框（finishDone）同样接入；② 围观互动——用户手动执行查询/导出时宠物慢慢凑近屏幕（两段探头探脑靠近光标35%距离），说俏皮话（含用户点名的「主人，在干嘛呢，这么简单的活下次直接交给我吧」「啥机密数据啊，我保证不偷看哦 🙈」共10条，查询/导出/通用三组），然后快速跑回原位；30秒冷却、对话框打开/切后台/拖动/动效中自动跳过；③ 文件提醒——任何来源的查询/导出/分润任务完成生成文件后，宠物弹跳庆祝+惊喜表情+「叮！文件出炉啦，快来下载 📥」等4条提醒话术（带任务名，对话框打开时静默）；④ 表情系统——新建全局样式 pet-moods.css：8个实心点眼宠物升级为「眼白+瞳孔+高光」三层结构（frog/panda自带眼白仅补高光），每宠物保留个性瞳色（--pet-ink变量），定义8种表情（happy弯月眼/curious大眼偷瞄/sneaky眯眼坏笑+冷汗/proud闭眼咧嘴/excited大眼O嘴+星星/dizzy×眼+波浪嘴+转圈星/sleepy闭眼+呼噜泡/alert瞪眼竖瞳），表情覆盖working状态、:not(.working)守卫不破坏既有工作弧线眼；10个宠物组件统一接入mood prop，idle互动随机表情、滚动→dizzy、偷袭→sneaky→proud、围观→sneaky/curious、文件提醒→alert |
| 2026-09-23 | v2.6.23 | AI宠物空闲互动增强：互动频率从18~42秒提升到10~24秒随机（稍频繁不过度打扰）；闲聊话术库从12条扩充到30条（SQL梗/久坐提醒/监督者彩蛋/摸鱼关怀等）；纯CSS小动效新增「扭屁股小舞步」「后空翻」（共6种）；新增两种JS驱动特殊大动效（22%概率触发）——「滚动横穿屏幕」本体贴地翻滚到屏幕另一侧停顿后滚回原位（WAAPI平移+造型翻滚、气泡保持水平可读），「偷袭鼠标光标」监听mousemove记录光标位置后蓄力下蹲→弧线猛扑到光标右上方停留→蹦回原位；特殊动效专用话术5条×2，中途打开对话/切后台/拖动自动安全复位，结束自动恢复排程；卸载时清理WAAPI与事件监听 |
| 2026-09-23 | v2.6.22 | AI宠物对话框对齐页面AI助手完整能力：① SSE事件面完全对齐（心跳/深度思考/监督复核supervision/工具结果tool_results/截断/终止aborted/done含token与耗时统计）；② 监督者监督审核可视化——复核中/复核通过/要求重新生成（自动清空重流）/标记人工复核状态条+复核记录轮次展开详情，历史消息恢复后端持久化的supervision_records；③ 直接完成任务——工具确认卡片（导出/查询/系统任务/分润）参数预览、监督者评估徽标与意见、点击即执行+进度轮询+文件下载+结果反馈持久化；监督者自动评估通过（_supervisor_auto_executed）的任务自动执行；系统任务参数齐备自动执行、缺参数/多数据库时卡片内联参数表单；选项选择卡片（list_*工具）多选+按类型执行；信息查询show_all_fields结果表格（前20条）；工单创建卡片；查询任务卡片内三步上传Excel→智能匹配参数列→执行；④ 会话级增强——断线自动恢复活跃流（resume-stream）、发送可随时终止（abort）、执行状态/卡片/反馈消息全部持久化并与AI助手页双向共享 |
| 2026-09-23 | v2.6.21 | 全量操作日志埋点 + AI宠物空闲自动互动：新增全局 after_request 自动埋点中间件（对未显式埋点的写操作POST/PUT/PATCH/DELETE自动记录操作日志，含写方法过滤、静态校验类噪点黑名单、g._op_logged 请求内去重、仅记录成功响应<400）；重点操作显式埋点覆盖查询执行、导出执行、自动导出（手动运行/重发邮件）、AI对话（发起会话/发消息/流式发消息）、工单（创建/暂存草稿/提交草稿/状态流转/重启/重派/重开/转移）、登录；操作日志页 action/target 标签与筛选项大幅扩展（24种动作、27种目标，筛选项支持搜索）；AI宠物在无任务且未聊天时随机间隔（18~42秒）自动播报闲聊气泡并触发挥手/跳跃/转圈/挤压小动效（柔和底色气泡与任务播报区分，气泡展示6秒后自动收起） |
| 2026-09-23 | v2.6.20 | AI 宠物新增 10 种造型可选：个人中心「AI宠物」开关下增加造型选择卡片（实时预览，含小机器人/喵喵/兔兔/团团/棕熊/狐狐/猪猪/呱呱/考拉/小鸡）；宠物本体改为动态组件渲染，有进行中任务时头顶新增星光标识；宠物对话窗头部/空状态/消息头像随造型切换 emoji 与昵称；后端 User 新增 pet_style 字段并加白名单校验（默认 robot） |
| 2026-09-23 | v2.6.19 | AI宠物升级为弹窗直接对话：点击宠物在右下角弹出漂亮对话窗（渐变头部+迷你机器人+圆角气泡），默认自动继续最近一次会话（含历史消息加载），支持开启新对话；消息流式输出（SSE，失败自动回退非流式）、Markdown 渲染、Enter发送/Shift+Enter换行；宠物默认停靠右下角，支持拖动到任意位置（localStorage 持久化、边界防溢出），位移小于6px视为点击；移除旧的跳转 AI 助手页交互 |
| 2026-09-23 | v2.6.18 | 左下角新增 AI 宠物机器人助手：点击快捷开启 AI 新对话，头顶气泡自动轮播播报当前用户提交给 AI 的工单处理进度（等待接单/处理中/待确认等，15秒轮询、多任务6秒轮换）；个人中心新增"AI宠物"开关（默认开启）；纯 CSS 绘制可爱机器人（眨眼/悬浮/天线闪烁/工作时摇摆动画），随侧边栏折叠自适应位置 |
| 2026-09-23 | v2.6.17 | 修复管理员新建脚本后其他页面选不到：所有路由页面被 Layout keep-alive 缓存，切页时 onMounted 不再触发，导致系统任务/导出执行/自动导出/导出管理页的脚本列表停留在旧快照；为这四个页面增加 onActivated 切回自动刷新（与 AgentManager 等页面既有模式一致），管理员新建脚本后无需重新登录即可选中，普通用户授权可见逻辑不变 |
| 2026-09-23 | v2.6.16 | 修复右上角任务面板运行时长多算8小时：数据库按UTC存储时间，但 task_routes 三个归一化函数（查询任务/系统任务/工单）直接输出裸UTC时间字符串，前端按本地时间解析导致偏差；现统一改用 beijing_isoformat 序列化为北京时间，与工单详情等其他接口保持一致 |
| 2026-09-20 | v2.6.15 | 右上角任务面板运行时长级联折算：超过1天显示"几天几小时几分钟"，超过1周显示"几周几天几小时几分钟"，依次向上折算至月（30天）/年（365天），零值单位自动省略，不足1分钟仍显示"刚刚开始" |
| 2026-09-20 | v2.6.14 | 修复 AI 会话管理详情对话框头像显示错误：用户消息头像原先显示当前登录管理员头像，现按会话真实所有者渲染（get_messages 接口新增 chat_user 字段返回会话所有者的用户名/昵称/头像，无头像回退默认图标） |
| 2026-09-20 | v2.6.13 | 用户头像管理 + 审计日志：① 超级管理员可为任意用户上传/删除头像，用户列表新增头像列；② 新增登录日志（记录用户名/IP/UA/成功失败/失败原因）与操作日志（记录用户管理增删改、头像设置等操作及IP），支持分页/关键词/状态/日期筛选与一键清空 |
| 2026-09-20 | v2.6.12 | 修复大小模型协作模式两个缺陷：① 流式响应生成器内访问过期ORM对象导致 DetachedInstanceError；② 大模型推理返回0字（复杂请求触发工具调用但未执行工具闭环）。流式协作预生成现支持信息查询类工具多轮闭环执行，操作型/选择卡片类工具自动回退常规流式处理 |
| 2026-09-20 | v2.6.11 | 路由策略新增"大小模型协作"模式：大模型推理分析+小模型整理输出；简单问答小模型一步完成；支持自定义大/小模型列表，留空自动按模型名分类 |
| 2026-09-04 | v2.6.10 | 个人中心（修改昵称/性别/手机号）+ 头像上传（右上角/聊天对话框显示头像） |
| 2026-09-04 | v2.6.9 | 钉钉通知触发时机精细化 — 按指派类型区分（人工工单已处理时通知提交人核实，AI工单验收通过后通知完成） |
| 2026-09-04 | v2.6.8 | 钉钉通知模板支持 Markdown 编辑 + 实时预览（工具栏/👁预览/模板变量） |
| 2026-09-04 | v2.6.7 | 工单重启（管理员可重启已结束工单）+ 钉钉Webhook通知（指派/完成/重启通知，支持加签和模板） |
| 2026-09-04 | v2.6.6 | 系统任务 UPDATE 语句支持列表参数注入，修复 SQL 验证器误报 DDL 危险关键字 |
| 2026-09-04 | v2.6.5 | 工单涉及系统标签可点击跳转到业务系统页面；右上角进行中任务运行时间增加分钟精度并实时更新 |
| 2026-09-03 | v2.6.4 | 执行者Agent支持设置默认监督者 |
| 2026-09-03 | v2.6.3 | AI Agent感知用户角色 |
| 2026-09-03 | v2.6.2 | 修复插话发送不生效问题 |
| 2026-09-03 | v2.6.1 | 排队消息支持重新编辑；插话三种模式 |
| 2026-09-03 | v2.6.0 | AI对话排队/插话UI升级 |

</details>

<details>
<summary><strong>📦 v2.5.x — MCP市场 + 工具增强</strong></summary>

| 日期 | 版本 | 内容 |
|------|------|------|
| 2026-09-03 | v2.5.9 | AI模型Logo适配：新增阶跃星辰和美团 |
| 2026-09-02 | v2.5.8 | 修复MCP市场两处报错 |
| 2026-09-02 | v2.5.7 | MCP市场增强：多市场源拉取 + Tab切换 |
| 2026-08-30 | v2.5.6 | 防重复执行 + 多参数适配 |
| 2026-08-30 | v2.5.5 | 新增send_email邮件发送工具 |
| 2026-08-30 | v2.5.4 | 自动导出任务支持手动重发邮件 |
| 2026-08-30 | v2.5.3 | 修复监督者自动执行+插话发送问题 |
| 2026-08-30 | v2.5.2 | AI对话支持插话/引导 |
| 2026-08-30 | v2.5.1 | 支持自动保存SKILLS/规则 + 监督者监督 |
| 2026-08-30 | v2.5.0 | 输入框支持Alt+Enter换行 |

</details>

<details>
<summary><strong>📦 v2.4.x — 多Agent协作系统</strong></summary>

| 日期 | 版本 | 内容 |
|------|------|------|
| 2026-08-30 | v2.4.9 | 自定义复核规则权限控制 |
| 2026-08-30 | v2.4.8 | 复核证据详情可点击查看 |
| 2026-08-30 | v2.4.7 | 支持自定义复核规则 |
| 2026-08-30 | v2.4.6 | 监督者复核改为Agent级别配置 |
| 2026-08-30 | v2.4.5 | 监督者增加态度评估，鞭答执行者改正 |
| 2026-08-30 | v2.4.4 | 修复故障转移循环不退出问题 |
| 2026-08-30 | v2.4.3 | 修复确认卡片重复 + 监督者自动执行 |
| 2026-08-30 | v2.4.2 | 监督者自动评估确认卡片 |
| 2026-08-30 | v2.4.1 | AI对话体验优化 |
| 2026-08-30 | v2.4.0 | 工单多Agent协作：执行者 + 监督者 |

</details>

<details>
<summary><strong>📦 v2.3.x — 代付流程 + Headroom压缩</strong></summary>

| 日期 | 版本 | 内容 |
|------|------|------|
| 2026-08-29 | v2.3.22 | 运营数据看板统计指标面板 |
| 2026-08-28 | v2.3.12 | 运营数据看板崩溃根治 |
| 2026-08-28 | v2.3.11 | 运营数据看板脚本统一到scripts表 |
| 2026-08-28 | v2.3.8 | 工单草稿暂存 |
| 2026-08-27 | v2.3.5 | 修复流式对话路径Headroom压缩缺失 |
| 2026-08-27 | v2.3.0 | Headroom上下文压缩 |

</details>

<details>
<summary><strong>📦 v2.2.x — 代付流程编排</strong></summary>

| 日期 | 版本 | 内容 |
|------|------|------|
| 2026-08-27 | v2.2.9 | 修复汇总通知邮件HTML标签不渲染 |
| 2026-08-27 | v2.2.8 | 修复批次明细展开不显示问题 |
| 2026-08-27 | v2.2.7 | 修复批次列表API 500错误 |
| 2026-08-27 | v2.2.6 | 代付流程执行记录改为批次聚合视图 |
| 2026-08-27 | v2.2.5 | 彻底修复节点重复执行问题 |
| 2026-08-26 | v2.2.4 | 流程走势图改为横向排列 |
| 2026-08-26 | v2.2.1 | 代付流程编排增强 |
| 2026-08-26 | v2.2 | 代付流程编排系统 |

</details>

---

<div align="center">

**⭐ 如果这个项目对你有帮助，请给个 Star 支持一下！⭐**

Made with ❤️ by Xiaomi LLM Core Team

</div>
