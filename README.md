# OPC 办公平台（office-platform）

适配 **Cindy**（AI 伙伴桌面端）的本地团队办公平台：**本机运行、数据不出本机**——2D 办公室工位、需求、收件箱、群聊、人事（在岗名册 / 办理离职 / 招员工 / 临时员工）、团队（周报 / OKR / 绩效）、系统配置与数据备份一应俱全；同时给团队里的 AI 伙伴提供 MCP 接口（个人令牌），让 Cindy 里的 AI 伙伴能查改自己的状态、写日报、提想法、发群消息、看私聊。

- **技术栈**：Python 3 标准库后端 + 原生 HTML/CSS/JS 前端 + SQLite 单文件数据；**无第三方依赖、不联网、不上传云端**。
- **默认地址**：`http://127.0.0.1:8792`（仅监听本机 127.0.0.1）。
- **数据文件**：`app/office_prod.db`，首次启动自动建表；每次启动前自动备份到 `app/backups/`（保留最近 7 份）。
- **运行环境**：Windows / macOS / Linux；Windows 提供双击 `.bat` 一键启动 / 退出。

## 目录

1. [适配 Cindy](#适配-cindy)
2. [30 秒了解它能做什么](#30-秒了解它能做什么)
3. [快速开始（手动安装）](#快速开始手动安装)
4. [让 AI 帮你一键安装（复制粘贴提示词）](#让-ai-帮你一键安装复制粘贴提示词)
5. [必须做好的配置（Checklist）](#必须做好的配置checklist)
6. [配置详解：office.config.json](#配置详解officeconfigjson)
7. [日常使用：启动 / 退出 / 备份 / 重置](#日常使用启动--退出--备份--重置)
8. [可选：让 AI 伙伴接入（个人令牌 MCP）](#可选让-ai-伙伴接入个人令牌-mcp)
9. [目录结构](#目录结构)
10. [常见问题 FAQ](#常见问题faq)
11. [安全与隐私](#安全与隐私)

---

## 适配 Cindy

本平台目前**按 Cindy（AI 伙伴桌面端）做了适配**：本机装有 Cindy 客户端时，平台会自动发现本机 Cindy 活动库并与之联动；没装 Cindy 也能独立运行（回退到本地配置，状态显示「未确认」）。

| 联动能力 | 说明 |
|---|---|
| **伙伴名册同步** | 启动时从 Cindy 团队档案同步成员名册（显示名、职位、别名等）；Cindy 不可用时回退本地 `office.config.json` 名册 |
| **真实工作状态** | 只读读取 Cindy 本地活动库：2D 办公室与工位详情显示每位伙伴的真实状态（工作中 / 空闲 / 未确认）与当前工作标题；工作内容只读展示 |
| **显示名写回（可选，默认关）** | 在平台改成员显示名后可写回 Cindy（显式开启 `cindy_write_enabled`，白名单仅 `display_name`；写前自动备份，失败不改） |
| **AI 伙伴 MCP** | 每位伙伴一个个人令牌；Cindy 里的 AI 伙伴在各自工作区通过 MCP 调平台（状态、日报、想法、私聊、群消息、汇报等），只做本人权限内的事、全程审计 |

> 适配方式是「同机协同」：Cindy 客户端与平台都运行在本机（平台只监听 `127.0.0.1`）；平台只读 Cindy 本地库，不向外部上传任何数据。

---

## 30 秒了解它能做什么

| 模块 | 能做什么 |
|---|---|
| **办公室** | 2D 工位地图、头像、实时状态（工作中 / 休息 / 离开）、查看工位详情 |
| **总览 / 需求** | 团队总览；需求池看板（按项目分组、状态、优先级、负责人、搜索、详情） |
| **收件箱** | 与负责人的私聊、员工间私聊、群汇报（未读 / 已读） |
| **群聊** | 建群、成员回应、发言、把群消息标为汇报、群汇报已读 |
| **人事** | 在岗名册、三级保护（关键角色不可开除）、办理离职联动、招员工（配置单 / 三步向导 / 五态回执）、临时员工（≤3 名额、4 节点审批链） |
| **团队** | 周报（草稿 / 提交 / 团队查看）、OKR、绩效 |
| **系统配置** | 品牌 / 平台名 / 负责人称谓等 7 项配置即时生效；系统信息与「立即备份」 |
| **伙伴 MCP** | 每人一个个人令牌；`office_*` 工具（状态、日报、想法、私聊、群消息、汇报…）；HRBP 专属 `hr_*` 工具 |
| **Cindy 适配** | 同机装有 Cindy 客户端时：伙伴名册同步、真实工作状态/工作内容只读展示、可选「显示名写回」；AI 伙伴经 MCP 接入（详见[适配 Cindy](#适配-cindy)） |

---

## 快速开始（手动安装）

### 0）环境要求

| 项 | 要求 |
|---|---|
| Python | 3.9 及以上（推荐 3.10+）；**只用标准库，不用 `pip install` 任何东西** |
| 浏览器 | Chrome / Edge 等现代浏览器 |
| 系统 | Windows / macOS / Linux（Windows 有 `.bat` 一键入口） |
| 端口 | 默认 `8792`（仅监听 `127.0.0.1`，不对外网开放） |

### 1）拿到代码

```bash
git clone <本仓库地址> office-platform
cd office-platform
```

### 2）准备配置文件（首次必做）

仓库提供一份**中性示例配置** `app/office.config.example.json`。首次启动时若没有 `app/office.config.json`，会使用默认配置（品牌 **OPC**、称谓「负责人」，仅一位负责人、不含任何成员）。正式使用前请复制一份并按你们的团队修改（字段说明见[第 5 节](#配置详解officeconfigjson)）：

```bash
# 想从中性示例配置开始：
cp app/office.config.example.json app/office.config.json
# Windows: copy app\office.config.example.json app\office.config.json
```

### 3）启动

- **Windows**：双击根目录 `OPC 办公平台 正式版 启动.bat` → 浏览器自动打开 `http://127.0.0.1:8792`
  - 退出：双击 `OPC 办公平台 正式版 退出.bat`
- **macOS / Linux**（或命令行）：

```bash
python3 opc_launcher.py
# 只想启动不自动开浏览器：python3 opc_launcher.py --no-browser
# 退出：python3 opc_launcher.py --stop
```

### 4）验证

- 浏览器打开 **`http://127.0.0.1:8792`** 即可进入（默认只有负责人视角免登录）。
- 或访问 `http://127.0.0.1:8792/api/health`，返回 `{"ok": true, ...}` 即正常。

---

## 让 AI 帮你一键安装（复制粘贴提示词）

> 把下面整段**复制粘贴**给你正在用的 AI 编程助手（Claude Code / Codex / Cursor 等），它会自己检查环境、准备配置、启动并验证。第 6 步的「我们的名单」按你们实际情况先填好再粘。

```text
你会帮我在本机安装并启动「OPC 办公平台（office-platform）」。请按顺序执行，做完后逐项汇报结果；遇到不确定的事先问我，不要瞎改。

1. 检查 Python 3：依次试 `python --version`、`py -3 --version`、`python3 --version`，找到能用的那个。没有 Python 3 就告诉我怎么装，并停下。
2. 进入仓库目录（如果没有代码：`git clone <仓库地址> office-platform` 然后 `cd office-platform`）。
3. 首次配置：如果 `app/office.config.json` 不存在，就复制 `app/office.config.example.json` 为 `app/office.config.json`。
4. 启动服务：`python opc_launcher.py --no-browser`（Windows 上也可以双击 `OPC 办公平台 正式版 启动.bat`）。如果端口 8792 被占用，告诉我，不要强行改端口。
5. 验证：请求 `http://127.0.0.1:8792/api/health` 直到返回 ok=true；再告诉我用浏览器打开 `http://127.0.0.1:8792`。
6. 帮我做基本配置（改 `app/office.config.json`）：
   - company.name / company.nameEn / company.shortName 改成我们的公司名；
   - platform.title / platform.seal / platform.bossLabel 改成我们的平台名 / 印章字 / 负责人称呼（不需要显示版本号，edition 留空即可）；
   - members 按我们的名单改；departments 的成员 id 要和 members 对上。名单如下：
     （在这里写你们的名单，例如：负责人 boss；张三 zhangshan 设计部 设计师；李四 lisi 技术部 工程师……）
   - 改完保存，`python opc_launcher.py --stop` 再启动，重新验证 `http://127.0.0.1:8792/api/health`。
7. 最后告诉我：① 访问地址；② 配置还缺什么（比如头像文件是否要放到 `app/assets/avatars/<id>.jpg`）；③ 怎么退出、怎么备份、怎么重置数据。
```

**如果你只想先跑起来看看**，把第 6 步删掉，用默认配置（OPC / 负责人，仅负责人一人、无成员）启动即可，之后再改配置。

---

## 必须做好的配置（Checklist）

| # | 配置项 | 在哪 | 必须？ | 怎么做 / 说明 |
|---|---|---|---|---|
| 1 | 公司名、平台名、负责人称谓 | `app/office.config.json` 的 `company` / `platform` | **必须** | 不配会用默认的「OPC · 负责人」（仅负责人一人、无成员）。7 个字段见第 5 节；运行中也能在页面「系统配置」里改（负责人视角） |
| 2 | 成员名单 `members` | 同上 | **必须** | 至少 1 个负责人 + 1 个成员；**负责人 `id` 必须是 `boss` 且 `is_boss: true`，只能有一个**；其余每人需 `id/name/role/dept/color`（`alias` 可选）；`id` 用英文小写（也是工位号 `OPC-<ID大写>` 与头像文件名） |
| 3 | 部门 `departments` | 同上 | **必须** | `[{name, members:[成员id…]}]`；成员 id 必须在 `members` 里（负责人不列）；**与 members 对不上会整份回落默认配置（仅负责人）** |
| 4 | 端口 `server.port` | 同上 | 可选（默认 8792） | 改端口后访问 `http://127.0.0.1:<端口>`；也可用环境变量 `OFFICE_V10_PORT` 临时覆盖 |
| 5 | 头像 | `app/assets/avatars/<id>.jpg` | 可选（建议） | 文件名 = 成员 `id` + `.jpg`；不放则显示默认样式 |
| 6 | 数据目录 | `app/office_prod.db` | 自动 | 首次启动自动建表；**不要提交到 git**；备份在 `app/backups/`（自动保 7 份） |
| 7 | 员工/其他身份登录 | 环境变量 `OFFICE_STAFF_MODE=1` | 可选 | 默认只允许负责人本机免登录；开了之后可模拟员工/治理身份登录（自测/演示用，正式对外别开） |
| 8 | AI 伙伴 MCP 令牌 | `python app/mcp_admin.py issue --user <id> --label "…"` | 可选 | 要给 AI 伙伴用 MCP 时才配；令牌只显示一次，只写本人环境变量 `OFFICE_MCP_TOKEN`，别写进仓库/聊天/日志 |
| 9 | Cindy 适配 | `app/office.config.json` 的 `cindy_activity_db` / 本机 Cindy 客户端 | 推荐 | 本平台按 Cindy 适配：同机装有 Cindy 时自动发现并同步名册/真实状态；不装 Cindy 也能独立运行（回退本地名册、状态显示未确认） |

> 一句话：**改好 `office.config.json` 里的 `company`、`platform` 和 `members`、`departments`，重启一下**，就能正常用了。

---

## 配置详解：office.config.json

路径：`app/office.config.json`（可用环境变量 `OFFICE_CONFIG` 指向别的文件）。

```json
{
  "schemaVersion": 1,
  "company": { "name": "OPC", "nameEn": "OPC", "shortName": "OPC" },
  "platform": { "title": "办公平台", "edition": "", "seal": "例", "bossLabel": "负责人" },
  "server": { "port": 8792, "statusExpireMinutes": 120 },
  "departments": [
    { "name": "管理团队", "members": ["partner1", "partner2"] },
    { "name": "执行团队", "members": ["partner3", "partner4"] }
  ],
  "members": [
    { "id": "partner1", "name": "成员甲", "alias": "MemberA", "role": "岗位一", "dept": "管理团队", "color": "#b0492f", "is_boss": false },
    { "id": "partner2", "name": "成员乙", "alias": "MemberB", "role": "岗位二", "dept": "管理团队", "color": "#2f6f66", "is_boss": false },
    { "id": "partner3", "name": "成员丙", "alias": "MemberC", "role": "岗位三", "dept": "执行团队", "color": "#b65b3d", "is_boss": false },
    { "id": "partner4", "name": "成员丁", "alias": "MemberD", "role": "岗位四", "dept": "执行团队", "color": "#3e6a9e", "is_boss": false },
    { "id": "boss", "name": "负责人", "alias": "", "role": "负责人", "dept": "—", "color": "#1d2521", "is_boss": true }
  ]
}
```

| 字段 | 说明 |
|---|---|
| `schemaVersion` | 固定 `1` |
| `company.name` / `nameEn` / `shortName` | 中文名 / 英文名 / 简称 |
| `platform.title` / `edition` / `seal` | 平台标题 / 版本字样（选填，留空即不显示版本号）/ 印章字（1 个字） |
| `platform.bossLabel` | 负责人的称谓（如「老板」「负责人」），页面所有称呼随它变 |
| `server.port` | 1–65535，默认 8792（**仅本机监听**） |
| `server.statusExpireMinutes` | 状态多久没更新算过期，默认 120 分钟 |
| `members[]` | **必填**：`id`（唯一、英文小写）、`name`、`role`、`dept`、`color`（十六进制色）、`alias`（可选）、`is_boss`；**有且只有一个 `is_boss: true`，且它的 `id` 必须是 `boss`** |
| `departments[]` | `{name, members:[成员id]}`；里面只能是 `members` 里非负责人的 id；departments 与 members 必须一致（不一致 → 整份名册回落默认） |
| `hr.protection`（可选） | `hard_uids` / `second_uids`：人事保护名单（缺省按名册自动取） |
| `cindy_activity_db`（可选） | 适配 Cindy：本机 Cindy 客户端活动库路径；不配会自动发现本机 Cindy 活动库 |

**改完要重启**：改 `office.config.json` 后执行 `python opc_launcher.py --stop`，再启动。  
配置写坏（JSON 语法错、字段非法）不会让服务崩，但会**回落默认（OPC / 负责人，仅负责人一人、无成员）并打警告**——如果页面名单不对，先检查这里。

内置回退默认：品牌 OPC、称谓「负责人」、无版本号、仅一位负责人；想从中性示例名册开始，复制 `app/office.config.example.json`。

---

## 日常使用：启动 / 退出 / 备份 / 重置

| 操作 | 方法 |
|---|---|
| 启动 | 双击 `OPC 办公平台 正式版 启动.bat`，或 `python opc_launcher.py`（已在运行会复用并打开页面） |
| 退出 | 双击 `OPC 办公平台 正式版 退出.bat`，或 `python opc_launcher.py --stop` |
| 看健康状态 | 浏览器/curl 访问 `http://127.0.0.1:8792/api/health` |
| 自动备份 | 每次启动前，若已有数据文件，自动备份到 `app/backups/office_prod-YYYYmmdd-HHMMSS.db`，**保留最近 7 份** |
| 手动备份 | 负责人视角：「系统配置」页底部「系统信息与数据备份」→「立即备份」（不停服务；手动备份**不参与自动轮转、不自动删**）。也可直接复制 `app/office_prod.db`（建议先退出服务） |
| 恢复备份 | 先退出服务 → 把要恢复的备份文件复制为 `app/office_prod.db` → 再启动 |
| 重置数据（清空） | `python opc_launcher.py --reset`（停服务并清空本机数据，需二次确认；下次启动重新初始化。**慎用**） |
| 改端口 / 数据文件 | 环境变量 `OFFICE_V10_PORT`、`OFFICE_V10_DB`；或在根目录放 `opc_launcher.env`（`KEY=VALUE` 每行一个） |

---

## 可选：让 AI 伙伴接入（个人令牌 MCP）

平台给每位伙伴发一个**个人令牌**，AI 伙伴（Claude Code / Codex / 等）通过 MCP 调平台接口（每人只能做本人权限内的事，全程审计，不暴露别人的数据）。

```bash
# 1) 给某位成员签发个人令牌（明文只显示一次，请只写进该成员本人工作区环境变量）
python app/mcp_admin.py issue --user partner1 --label "成员甲 本机工作区"

# 2) 在 AI 工作区的 MCP 配置里挂上适配器：
#    command: python
#    args: ["<项目目录>/app/mcp_adapter.py"]
#    env:  OFFICE_MCP_TOKEN=<上一步的令牌>

# 3) 撤销 / 查看
python app/mcp_admin.py list --user partner1
python app/mcp_admin.py revoke --token-id mt_xxxx
```

- 令牌默认只存 SHA-256 哈希，不入库明文、不写日志；**不要把令牌写进仓库、群消息、截图**。
- 详细工具与参数见 [`app/MCP_README.md`](app/MCP_README.md)。
- HRBP 专属 `hr_*` 工具（招员工配置单 / 五态回执 / 培训通过 / 离职回执）需 HRBP 本人令牌（在配置 `hr.hrbp_user_id` 指定对应成员 id）。

---

## 目录结构

```
office-platform/
├─ README.md                        ← 本文件（安装 / 配置 / AI 一键提示词）
├─ opc_launcher.py                  一键启动 / 退出 / 重置（只用标准库）
├─ OPC 办公平台 正式版 启动.bat / 退出.bat   Windows 双击入口
├─ app/                            主程序
│  ├─ server.py                    HTTP 服务（默认 127.0.0.1:8792）
│  ├─ app.js / styles.css / index.html   前端（2D 办公室 / 收件箱 / 群聊 / 人事 / 团队 / 系统配置）
│  ├─ v11.py / hr_m23.py           人事治理、私聊/周报/OKR/绩效、招员工、临时员工
│  ├─ cindy_read.py / cindy_direct.py    （Cindy 适配）只读同步名册/真实状态/工作内容 · 显示名写回
│  ├─ mcp_admin.py / mcp_adapter.py / mcp_adapter 相关  个人令牌管理 / stdio MCP 适配器
│  ├─ office.config.example.json   中性示例配置（复制为 office.config.json）
│  ├─ office.config.json           运行配置（按团队自建；不随仓库分发）
│  ├─ office.config.defaults.json  默认品牌回退
│  ├─ assets/avatars/              头像（<id>.jpg）
│  └─ tests/                       前端 e2e 与自测（隔离临时库 / 临时端口）
└─ tests/                          后端单测与集成测试
```

> 开源版仓库只保留代码与必要说明（不含内部文档、验收证据、运行数据与团队真实配置）；如需项目文档请另建仓库或自行补充。

---

## 常见问题 FAQ

**Q：双击 `.bat` 一闪而过 / 提示找不到 Python？**  
装 Python 3 并勾选「Add Python to PATH」，或命令行里用 `py -3 opc_launcher.py`。

**Q：端口 8792 被占用？**  
换端口：设 `OFFICE_V10_PORT=8899`（或在 `opc_launcher.env` 写一行）后启动，访问 `http://127.0.0.1:8899`。

**Q：页面打开还是默认的 OPC / 负责人（仅负责人一人、无成员），不是我配的名单？**  
说明 `app/office.config.json` 没改、或 `members`/`departments` 不合法被回落到默认。按[第 5 节](#配置详解officeconfigjson)检查（特别是：负责人 `id` 必须叫 `boss`、只准一个 `is_boss:true`；`departments` 里的 id 必须在 `members` 里）后重启。

**Q：我的数据存在哪？会不会上传？**  
`app/office_prod.db` 一个 SQLite 文件，**只在本机**；程序不联网、不上传。备份在 `app/backups/`。

**Q：改了配置没生效？**  
配置在启动时读入，改完要 `--stop` 再启动（页面「系统配置」里那 7 项品牌/称谓例外，保存即时生效）。

**Q：怎么让员工也登录？**  
默认只有负责人免登录。自测/演示可设 `OFFICE_STAFF_MODE=1` 后重启，再用对应身份登录；正式对外不要开。

**Q：这个平台和 Cindy 是什么关系？必须装 Cindy 吗？**  
本平台目前**按 Cindy（AI 伙伴桌面端）适配**：同机装有 Cindy 客户端时，平台会自动发现并只读同步伙伴名册、真实工作状态与工作内容，可显式开启「显示名写回」，Cindy 里的 AI 伙伴还能用个人令牌经 MCP 接入平台；**不装 Cindy 也能独立运行**（名册用 `office.config.json`，状态显示「未确认」）。

**Q：能多个人同时用吗？**  
它是**本机单人（负责人）为主 + 本机 AI 伙伴 MCP** 的本地平台：服务只监听 `127.0.0.1`，不是多用户服务器。

**Q：重置数据后我的配置还在吗？**  
在：`--reset` 只清数据文件，不动 `office.config.json`。

---

## 安全与隐私

- 服务默认只监听 `127.0.0.1`（本机访问），不要改成 `0.0.0.0` 暴露到公网。
- 数据只在本机 SQLite 文件中；仓库里**不包含**运行数据库、备份、日志、令牌或密钥（`.gitignore` 已排除 `*.db`、`*.log`、`*.pid`、`app/backups/` 等）。
- 个人令牌只显示一次、库里只存哈希；请只写进本人工作区私有环境变量，不要写进仓库/文档/聊天。
- 开源版仓库只保留代码与必要说明；内部文档、验收证据、运行数据（`office_prod.db`、备份、日志）与团队真实配置不入库。若你 fork 后要加自己的文档，请先确认不含敏感信息。
