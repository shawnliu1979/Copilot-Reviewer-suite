# Copilot Reviewer 套件

一套可移植的 Copilot 配置模板：一个**通用的只读 reviewer 子 agent**（代码与文档都审），加上一个**主 agent 调用协议 skill**。改动按风险和规模决定是否审查，大改动分批审查。

**它解决什么问题**

* **按需审查。** 小型非行为改动可跳过；其余改动按批委派审查，未完成时报告剩余范围。
* **审查者动不了手。** reviewer 只有 `read` / `search` 两个工具，想改也改不了，不会顺手改坏代码。
* **结果可判定。** reviewer 输出 `REVIEW: PASS`、`REVIEW: FINDINGS (n)` 或 `REVIEW: INCOMPLETE`。
* **规约可落地。** 你在项目根 README 里登记规约文件，reviewer 就按你项目的规矩审，而不是套用通用口味。
* **不会重复劳动。** 分析、改代码、跑命令都在主 agent 一个上下文里完成，只有 review 交给子 agent。`shawnliu1979-implementer` 禁止被当作子 agent 拉起，避免「你分析一遍、子 agent 再分析一遍」。
* **不依赖外部服务。** 全部能力来自 Copilot harness 内置工具，不需要 MCP，不出网。
* **不会跑偏。** 委派带仓库上下文包与读取预算，reviewer 有明确入口，不会到处乱找。

同一套文件可安装到**用户级**（默认，跨所有工作区）或**项目级**（`--project`，仅当前仓库）。所有条目统一带 `shawnliu1979-` 前缀，避免与团队仓库、插件或 marketplace 里的同名条目冲突。

本目录只是模板文件，**不会自动生效**，需要你运行 `install.sh`。脚本安装 agent、skill 和 Hook，不下载依赖、不修改 VS Code 设置，默认不覆盖同名文件。Hook 运行需要带 sqlite3 的 Python 3，缺失时告警并放行。

## 1. 目录与路径映射

```
copilot-user-kit/
├── install.sh                              # 安装脚本，本身不需要安装
├── README.md                               # 本说明
├── docs/
│   └── DESIGN.md                           # 设计决策与行为级验收
├── agents/
│   ├── shawnliu1979-reviewer.agent.md      # 只读审核者
│   └── shawnliu1979-implementer.agent.md   # 主 agent
├── hooks/
│   ├── shawnliu1979-reviewer-watchdog.json # Hook 配置模板
│   ├── shawnliu1979-reviewer-watchdog-user.json # 用户级配置模板
│   ├── shawnliu1979-reviewer-watchdog.py   # 重复读取检查
│   ├── shawnliu1979-reviewer-watchdog.sh   # Unix 启动器
│   └── shawnliu1979-reviewer-watchdog.ps1  # Windows 启动器
└── skills/
    └── shawnliu1979-review-loop/
        └── SKILL.md                        # 主 agent 的调用协议
```

`<目标>` 由安装参数决定，两类目录都是 Copilot harness 的原生位置：

| 类型 | 用户级（默认，`--user`） | 项目级（`--project`） |
|---|---|---|
| 目标根 | `~/.copilot/` | `<repo>/.github/` |
| 自定义 agent | `~/.copilot/agents/*.agent.md` | `<repo>/.github/agents/*.agent.md` |
| Skill | `~/.copilot/skills/<name>/SKILL.md` | `<repo>/.github/skills/<name>/SKILL.md` |
| Hook | `~/.copilot/hooks/` | `<repo>/.github/hooks/` |
| 生效范围 | 跨所有工作区 | 仅当前仓库，可进版本库共享 |

用户级根目录可用环境变量 `COPILOT_HOME` 覆盖（默认 `$HOME/.copilot`）。
项目级 Hook 使用相对仓库根目录的脚本路径；用户级 Hook 从运行环境获取安装路径。

### 命名约定

| 条目 | 全名 |
|---|---|
| 只读审核者 | `shawnliu1979-reviewer` |
| 主 agent | `shawnliu1979-implementer` |
| 调用协议 skill | `shawnliu1979-review-loop` |

三条硬规则，违反则委派或加载直接失效：

1. **连字符形式**：Skill 的 `name` 只允许小写字母、数字、连字符（≤64 字符）。
2. **名称与目录同步**：Skill 的 `name` 必须与其父目录名完全一致。
3. **委派用全名**：一律写 `shawnliu1979-reviewer`，缩写成 `reviewer` 会解析到别的 agent。

前缀的由来见 [docs/DESIGN.md](./docs/DESIGN.md)。

## 2. 安装

以套件目录为当前目录：

```bash
chmod +x install.sh       # 只需一次
./install.sh --dry-run    # 先看会写到哪里，不写入任何文件
```

确认无误后二选一：

```bash
./install.sh                        # 用户级（默认）
./install.sh --project ../myrepo     # 项目级
```

### 参数

| 命令 | 效果 |
|---|---|
| `./install.sh` | 默认用户级 → `~/.copilot/` |
| `./install.sh --user` / `-u` | 显式用户级 |
| `./install.sh --project` / `-p` | 项目级 → 当前目录的 `.github/` |
| `./install.sh --project ../myrepo` | 项目级，指定仓库根 |
| `./install.sh -n` / `--dry-run` | 只打印，不写入 |
| `./install.sh -f` / `--force` | 覆盖已存在的同名文件 |
| `./install.sh -h` / `--help` | 完整帮助 |

脚本内置护栏：项目目录必须已存在；拒绝写入 `/` 或 `$HOME`；同名文件默认跳过并逐条列出。

## 3. 验证

装完确认能被加载即可：

1. 运行 `Chat: Open Customizations`。
2. **Agents** 里能看到 `shawnliu1979-implementer`（reviewer 因 `user-invocable: false` 不进入下拉框，在自定义编辑器里可见）。
3. **Skills** 里能看到 `shawnliu1979-review-loop`。
4. **Hooks** 里能看到 `shawnliu1979-reviewer-watchdog`。

项目级安装必须在**以该仓库为工作区打开的窗口**里验证。

更细的行为级验收（委派是否真的发生、只读是否生效、规约是否被读取）见 [docs/DESIGN.md](./docs/DESIGN.md#验收清单)。

## 4. 使用方式

* **推荐**：Agent 下拉框选 `shawnliu1979-implementer`，正常下任务。分析、改代码和跑命令在主 agent 完成；符合条件时按批委派 reviewer，每批最多 3 次委派。
* **不要用默认 agent 去"委派 implementer 改代码"**。`shawnliu1979-implementer` 带 `disable-model-invocation: true`，模型不能把它当子 agent 拉起，只能由你在下拉框里选。这是刻意的：两个 agent 各读一遍同样的文件再得出同样结论，等于把分析成本付两遍。
* **不切 agent**：保持通用 agent，在任务里显式写 `/shawnliu1979-review-loop`，或直接写「完成后委派 shawnliu1979-reviewer 子 agent 审查」。
* **启动条件**：仅一个文件、增删合计不超过 20 行，且只有拼写、注释、格式或不影响行为的文档修改时，可以跳过并说明原因。其他改动、行为或安全相关改动，以及用户明确要求审查时，均需审查。
* **大改动分批**：每批最多 3 个变更文件、200 行增删；每批最多 12 次读取、3 次定向搜索，含重试与失败调用。无法完成时报告原因、进度及续接位置。
* Skill 的 `description` 支持按相关性自动加载，但「发现 ≠ 保证每次都调用」。要可靠触发，请显式点名并使用全名。

**装好之后还有一步**：若希望 reviewer 按你项目的规约审查，需要在项目根 README 里登记规约索引，见下一节。不登记不会报错，但规约检查会整体跳过。

### 重复读取 Hook

安装脚本会同时安装 Hook。它只检查 `shawnliu1979-reviewer` 的 `view`：相同文件、区间和读取选项的第二次调用会被拒绝，并提示复用已有结果、继续审查；结果不可用时，可在预算内重读一次。该次重读后的重复调用仍会被拒绝。主 Agent 和其他 Agent 不受影响。

Hook 只拒绝工具调用，**不保证 reviewer 遵循提示或停止推理**；它不实现跨委派的批次预算、搜索预算或硬超时。安装时检测 Python 并显示路径；运行时找不到带 sqlite3 的 Python 3 或 Hook 文件缺失时，写入标准错误并放行，该组件不起作用。标准错误不保证在 VS Code 中可见；其他命令错误会拒绝该次工具调用，而 Hook 超时可能放行。状态仅保存 Agent 和路径区间的哈希及重读状态到 `$COPILOT_HOME/reviewer-watchdog/`（默认 `~/.copilot/reviewer-watchdog/`），下次运行时清理超过 24 小时的记录。它不保存读取结果，也无法判断首次读取是否成功或重读是否必要；预算不足或证据仍不可用时，未核实内容应记入 `Unverified`，结果为 `REVIEW: INCOMPLETE`。

## 5. 规约登记（项目根 README）

这一节决定 reviewer **是否**按你的项目规约审查。登记了就按清单逐条比对，不登记就静默跳过、只做通用代码/文档审查。

reviewer 只读工作区根目录的 `README.md`（回退 `readme.md`），只认名为 `agent-review-conventions` 的登记块，不会自行扫描 `AGENTS.md`、`.github/copilot-instructions.md`、子目录 README 或其它文件。

`install.sh` 不安装这个块，需要你手工追加到目标项目根 README。复制下面代码块内的全部内容（不要带外层围栏），粘贴位置建议放在末尾：

```text
<!-- BEGIN agent-review-conventions
# 本项目规约文档索引，供 shawnliu1979-reviewer 读取。
# 每行格式：[@instructions|@index] <相对仓库根的路径> [| <适用文件 glob，多个用逗号分隔>]
#   路径段 = 一份文档（文件），不会自动展开目录。
#   glob 段 = 该条目适用于哪些变更文件；省略表示 **（全部变更文件）。
#   @instructions = 规约正文，按条款比对（不带前缀的旧写法等价于此）。
#   @index        = 文档体系导航，只用于定位，不单独据此出 finding。
# 下面四行只是示例：路径、glob、条目数、注释行都可自由增删改，
# 套件不预置任何路径，也不读取本块之外的 README 内容。
# 删除本块、留空、或只留注释行 = 跳过整个规约检查。
@instructions docs/engineering/CODE_STYLE.md | src/**/*.ts,src/**/*.tsx
@instructions CONTRIBUTING.md
@index docs/README.md | **/*.md
docs/WRITING_GUIDE.md | **/*.md
END agent-review-conventions -->
```

请用**源码视图**粘贴，富文本编辑器会吞掉注释定界标记。

### 条目写法

| 项 | 规则 |
|---|---|
| 位置 | 必须是工作区根目录的 `README.md`（回退 `readme.md`） |
| 标记 | `BEGIN agent-review-conventions` 与 `END agent-review-conventions` 成对出现，字面须与上方代码块一致 |
| 条目 | 每行一份文档：`[@instructions\|@index] <相对根的路径> [\| <适用文件 glob>]` |
| 前缀 | `@instructions` = 规约正文，按条款比对；`@index` = 文档体系导航，只定位不判罚；**无前缀等价于 `@instructions`** |
| 路径 | 相对仓库根；禁止绝对路径、`~`、`..`；指向单个文件，不自动展开目录 |
| glob | 逗号分隔；省略表示 `**`，只对匹配到的变更文件应用该规约 |
| 关闭 | 整块删除、留空、或只留 `#` 注释行 → 跳过整个规约检查 |

### 行为

| 根 README 状态 | reviewer 行为 |
|---|---|
| 无登记块 / 块内无条目 | 跳过整个规约检查：不报告缺失、不影响 `REVIEW: PASS` |
| 有块且列出路径 | 只读列出的文件，按 glob 应用到对应变更文件；违反项须同时引用 `变更文件:行` 与 `规约文件:行` |
| 路径不存在 / 不可读 | 记入 Unverified，不算 finding、不阻断 |
| 规约与仓库现状冲突 | 报告冲突本身，不单方面裁决 |
| 规约文件本轮被修改 | 明确标注，不用新写的规则评判未改动的文件 |

按清单读取的是**规约文件正文**，不是块本身那几行字。reviewer 不能跑 lint / format / build / test，工具链强制的规约由主 agent 在 review 循环之外自行验证。

## 6. 已知限制

1. **指令是软约束。** 官方原话：*Instructions guide the model. They don't guarantee compliance*。若发现主 agent 跳过 review，用工具活动记录确认，并在任务 prompt 里显式点名。真正硬的只有 `tools` 白名单与 `disable-model-invocation`。
2. **大文件读取受限。** 超过 20KB 的文件按相关区间读取，每批最多 3 个区间；摘要不能代替核对关键原始证据。读取预算是协议约定，并非运行时强制。
3. **超时由运行环境处理。** 本协议不能设置硬超时；遇到中断或预算耗尽时报告未完成及续接信息。
4. **`chat.agent.maxRequests` 默认 25**，是整轮请求预算而非 review 轮次。循环反复会撞上并被截断，而不是优雅收尾。
5. **subagent 不继承项目指令。** `include-custom-instructions` 运行时不转发，用户级指令位于工作区外、reviewer 读不到，只能由主 agent 在委派文本中原样附上。
6. **未登记即不检查。** 项目根 README 没有登记块时，规约检查整体跳过，不猜、不编造。
7. **企业策略可能限制自定义 agent 与 skill。** 加载失败先查组织策略。
8. **只装一处。** 用户级与项目级都装同名条目会出现重复，保留一处即可。卸载时删除对应目录下的两个 agent 文件、skill 目录及 Hook 文件。

设计取舍与字段兼容性说明见 [docs/DESIGN.md](./docs/DESIGN.md)。

## 7. 节省 token

这套件天然比不用它贵，因为 review 要额外开一个上下文。以下几处是可控成本，按影响从大到小排：

| 做法 | 效果 |
|---|---|
| 小改动跳过 review 循环 | 最大的一笔。拼写、注释、格式改完直接报结论并说明跳过原因 |
| 变更文件清单用 `git status --porcelain` 的输出 | 避免来回补文件、反复重发上下文 |
| 按批次合并相关改动 | 避免不必要的重复委派，同时不超过批次上限 |
| 后续轮次传精简但完整的批次上下文 | 保留必要的范围、上轮结论和剩余预算 |
| 大参考文件提供相关区间或摘要 | 帮助定位，同时保留原始证据核对 |
| 单次委派 ≤2 个核对维度、≤5 个参考文件 | 控制单次探索范围，必要时分批覆盖 |
| 委派文本里只放路径，不要贴文件全文 | 贴进委派的内容会被计两次：一次给你，一次给 reviewer |
| 每批通过后不重复审查 | 除非后续修复影响该批范围 |

另外，reviewer 的模型可单独指定（CLI 下 `/subagents` 的 model 项）。给 review 指一个便宜但 tool-calling 稳定的模型，通常比给主 agent 降级更划算——主 agent 降级会拉长分析、抵消省下的钱。

## 8. 文件职责一览

| 文件 | 职责 |
|---|---|
| `install.sh` | 安装脚本。默认用户级，`--project` 切项目级；支持 dry-run / force / help |
| `agents/shawnliu1979-reviewer.agent.md` | 只读审核者。代码 + 文档审核清单、上下文启动协议与读取限额、索引驱动的规约检查、结构化 finding 格式 |
| `agents/shawnliu1979-implementer.agent.md` | 主 agent。持有工作树写权限，通过 `skills` 固定加载调用协议 |
| `skills/shawnliu1979-review-loop/SKILL.md` | 主 agent 如何调用 reviewer：启动条件、分批预算、结果核验和中断续接 |
| `hooks/` | reviewer 重复读取 Hook，随套件安装 |
| `tests/` | Hook 和安装脚本的本地测试 |
| `README` 第 5 节代码块 | 规约登记块原文，也是唯一副本。**不安装**，手工追加到项目根 README |
| `docs/DESIGN.md` | 设计决策、字段兼容性、性能取舍与行为级验收清单 |
| `LICENSE` | GPL-3.0 官方许可原文 |
| `.gitignore` | 忽略 macOS 杂项、编辑器临时文件与脚本日志 |

## 9. 许可证

本项目以 **GNU General Public License v3.0（GPL-3.0）** 发布，完整条款见根目录 [LICENSE](./LICENSE)。GPL-3.0 是强 copyleft 许可：分发本项目或其衍生作品时，须以同一许可提供完整对应源码并保留版权与许可声明；不提供任何担保。若需并入闭源分发，须另行取得版权持有人的书面许可。

`install.sh` 文件头带 `SPDX-License-Identifier: GPL-3.0-only` 标识。