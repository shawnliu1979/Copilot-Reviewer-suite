# 设计决策

本文件说明这套件为何这样设计、哪些字段可用、边界在哪里。面向**想改这套件或排查行为的人**；只想使用的读者看 [README](../README.md) 即可。

## 只读边界与工具面

**只读靠 `tools`，不靠措辞。** `shawnliu1979-reviewer.agent.md` 的 `tools: ['read', 'search']` 才是硬约束。官方明确指出「不要编辑文件」这类指令不是工具级限制。Copilot harness 的内置工具别名为 `execute` / `read` / `edit` / `search` / `agent` / `web` / `todo`。

**显式 `tools` 会排除其余所有工具。** reviewer 只列了 `read` / `search`，因此终端、扩展工具与外部 MCP 一律不可见。这也是本套件不引入外部 MCP 的原因：给一个最小权限的只读审核者开外网输入面，收益不抵风险。核对第三方 API 用仓库内的类型定义、lockfile、`node_modules` 里的 `.d.ts` 与项目自身文档即可，无需出网。若将来确需扩展能力，必须显式写进 `tools` 并单独评估。

**规则写进 agent body，而不是全局 instructions。** 全局指令会被包括 reviewer 在内的所有 agent 继承，容易污染它的判断；body 指令才是随 agent 一起生效的。

## 委派协议

**只有 review 值得开子上下文。** 分析、规划、编辑、跑命令都必须留在同一个上下文里完成。把「改代码」委派出去意味着：任务描述要重写一遍、文件要重读一遍、结论要再推导一遍——三个成本换一个本来已经有的答案。`shawnliu1979-implementer` 因此设 `disable-model-invocation: true`：harness 确实解析该字段（内部映射为 `disableModelInvocation`），模型无法把它当子 agent 拉起，只能由用户从下拉框选择。这是唯一一个真正硬性的「不许重复劳动」开关。

**subagent 无状态。** 每次委派都是独立调用，不继承主会话历史。所以 `shawnliu1979-review-loop` 强制主 agent 每轮重传五要素：改动摘要、变更文件、上轮 findings 与处置、审核范围、仓库上下文包。

**变更清单必须来自 git 输出。** 主 agent 凭记忆列举必然漏文件，而 reviewer 看不到漏掉的部分。用 `git status --porcelain` 或 `git diff --name-status <base>` 的输出。

**单次委派有粒度上限。** 最多 2 个核对维度、5 个参考文件、1 个 verdict。一个委派塞进字段表、行号、禁止模式、图标、manifest 五类核对，会退化成七十多次工具调用。

**审查强度按风险分级，而不是一律三轮。** 拼写、注释、格式、单行配置值跳过并报告原因；单文件局部改动一轮；新行为、API 变更、安全相关、跨文件重构才跑完整循环。跳过必须是显式决定，不能是静默省略。理由是每轮 review 都要付一次完整子上下文的价钱，而绝大多数改动在第一轮就已经 PASS。

**循环上限写死为 3 轮**，并以 `REVIEW: PASS` / `REVIEW: FINDINGS (n)` 作为机器可判的终止信号。`chat.agent.maxRequests` 默认 **25**，是整轮请求预算而非 review 轮次，撞上会被截断而非优雅收尾。

**超时只重试一次。** reviewer 的末行不是两个 verdict 标记之一，即判为未完成：第一次用更窄的范围重发，第二次则把该审查面记入 `Unverified` 并继续。超时重试计入 3 轮上限，否则两套预算会互相打架。

## 规约检查

**索引驱动，不做全仓扫描。** 只认工作区根 `README.md` 里的 `agent-review-conventions` 块，reviewer 不自行 glob `AGENTS.md` / `CONTRIBUTING.md` / 子目录 README。原因：subagent 不自动继承项目指令（`include-custom-instructions` 运行时不转发），让模型自行判断「哪些文件算规约」既不稳定又吃上下文；单一登记块把「有没有、在哪、适用谁」变成可显式声明的事实。

**受控读取，而非零读取。** agent body 内置上下文启动协议：固定顺序读根 README → 登记块 → `@instructions` → `@index`，受 12 次读取预算与「连续 2 次失败即停」约束。读取只用于定位，不扩大 review 范围。

**用户级指令由主 agent 原样附上。** `~/.copilot/instructions/` 位于工作区外，reviewer 无法可靠读取，只能靠委派文本注入。

**未登记即跳过。** 没有登记块就跳过整个规约检查：不报告缺失、不写入 Unverified、不降级 verdict。这是有意的——不猜、不编造。代码与文档一视同仁，不设对象类型开关。

**登记块只有 README 第 5 节这一份原文。** 套件不维护独立模板文件，避免同一字面出现多份副本需要人工同步。登记块**不参与安装**：它要被追加进项目 README，放进 `~/.copilot/` 或 `.github/` 都不会被读取。路径段不自动展开目录，目录范围用 glob 段表达。

## 命名与作用域

### 命名前缀

`name` 是委派的解析键：官方示例用 *"Use the Codebase Researcher subagent..."* 这类按名点名的方式，名字大小写敏感。用户级、工作区级、插件与组织级来源会合并进同一清单，同名条目无法区分，点名可能命中非预期实例。

`shawnliu1979-` 取自全局唯一的 GitHub 账号；又因 Skill 的 `name` 受字符集约束且必须与目录名一致，前缀只能用连字符形式。三个 name 长度为 21 / 24 / 24 字符，均在上限内。`shawnliu1979-implementer.agent.md` 与 SKILL.md 里的自然语言点名也必须用全名，缩写会让前缀失效。

**自定义指令相关字段的兼容性：**

* **不要用 `handoffs:`、`agents:` allowlist** —— 这里指 **custom agent** 的 frontmatter，Copilot harness 不接受这些字段（Local-only）。Skill 的 `argument-hint` 是另一回事，官方支持，本套件已使用。委派用自然语言点名 + 原生 `task` 工具。
* **不要依赖 `include-custom-instructions` / `mcp-servers` / `strict-tools-list` / `model-policy`。** 编辑器提供这些字段的补全和校验，但转换到 SDK 自定义 agent 配置时**不会转发**，不能用来控制运行时行为。

### 作用域差异

用户级跨所有工作区生效，因此两个 agent 刻意保持通用，不含任何项目路径、命令或团队规范。项目级只在当前仓库生效，适合把审核规范随仓库共享给团队，但文件会进入该仓库的版本库。建议**只装其中一处**；某项目的专属约定放该仓库自己的 `.github/copilot-instructions.md`。

### 文档约定

**文档不写入本机绝对路径。** 所有文件引用均为相对路径（以套件目录为基准）；`~`、`<repo>`、`$REPO_ROOT`、`$COPILOT_HOME` 是抽象占位符或 Copilot 官方规范位置，不代表任何具体机器的目录结构。这样本套件可原样复制、提交进版本库或分享给他人，无需按放置位置改写文档。

## 性能：大文件与重复读取

reviewer 的 `read` 单次约 20KB 截断。把 84KB JSON 当核对基准，必然被切成多段反复翻，表现为工具活动里大量重复调用。这是「reviewer 很慢」的最常见原因，不是模型本身慢。

因此协议设了三道闸：

1. **变更文件也限额。** ≤20KB 最多读 2 次；>20KB 最多 3 段，且只读被点名的区间，禁止遍历；同一文件的同一区间禁止重复读。
2. **参考文件先压缩。** 超过 20KB 的参考文件由主 agent 压成 <20KB 摘要，每行标注原始出处，再传摘要路径。证据压缩是主 agent 的责任——主 agent 有全量视图，reviewer 没有。
3. **维度与文件数封顶。** 单次委派 ≤2 个核对维度、≤5 个参考文件。

需要判断「某符号是否存在」时用 `search`，一次调用就能回答；翻页要五次。

## 成本模型

一次完整 review 循环的真实开销由四部分组成，省钱就是砍这四项：

1. **系统提示与 agent body**——每开一个子上下文就重付一次。
2. **上下文包**——主 agent 写的委派文本，每轮都会重新计费。
3. **reviewer 的探索**——读文件、搜索；这一项与「参考文件数 × 核对维度数」近似平方增长。
4. **修复轮**——reviewer 报的 finding 越多，主 agent 改的越多，下一轮又要重发。

据此定下的规则：只委派一次不按文件拆；第二轮只发改动部分与上轮结论；参考文件 >20KB 先压成摘要；单次 ≤2 维 ≤5 文件；PASS 后立即停；reviewer 不应制造 finding 来「显示工作量」。

**关于不要制造 finding：** 这是成本规则而非质量规则。reviewer 为了显得勤勉而列出风格偏好、假设性重构、`consider also` 建议，会让主 agent 付出一整轮修复成本去处理一个并不存在的缺陷。finding 必须指向变更行里的实际缺陷。

**关于模型选择：** reviewer 的模型可单独指定（CLI 下 `/subagents` 的 model 项，取值 `inherit` / `specific` 等）。给 review 指一个便宜但 tool-calling 稳定的模型通常比给主 agent 降级更划算；主 agent 降级会拖长分析，抵消省下的部分。VS Code 侧对应面板未确认，不作承诺。

## 验收清单

安装后的最小验证见 README 第 3 节。以下是行为级验收，改过 agent 或 skill 后应跑一遍。

1. **委派真的发生**：让 implementer 做一个极小的文档改动，检查工具调用记录里确实有一次子 agent 委派；response 里光描述「我会 review」不算。
2. **只读生效**：该次委派的工具活动只有 `read` / `search`，没有 `edit` / `execute`。
3. **规约生效**：把登记块追加到测试项目根 README，其中一行指向真实存在的规约文件；改一处违反它的内容，reviewer 应 `read` 了该文件，且 finding 同时引用变更行与规约条款行。删掉登记块后，不应输出任何「未找到规约」之类内容，verdict 不受影响。
4. **五要素生效**：从委派文本里删掉一个变更文件路径，但上下文包的 `git status --porcelain` 输出仍含它。reviewer 应据清单审到它，或在 `Unverified` 里指出清单不全。
5. **读取预算生效**：`Context:` 行列出的路径数应与实际 `read` 一致，无重复路径，总数不超过 12（变更文件另计，但受分段限额约束）。
6. **超时降级生效**：中断一次委派，确认主 agent 只重试一次、随后记入 `Unverified` 并继续，而不是无界重试或谎报 PASS。
7. **大文件生效**：拿一个 >20KB 文件做核对基准，确认主 agent 先产出 <20KB 摘要；reviewer 对同一文件不应出现同区间的重复 `read`，`Context:` 行应指向摘要而非原文。
8. **禁止重复劳动生效**：在默认主 agent 里下任务，确认它自己分析并改码，工具活动里**没有**对 `shawnliu1979-implementer` 的委派。若它试图委派，应被 `disable-model-invocation: true` 挡住。
9. **分级跳过生效**：做一个纯拼写修正，确认主 agent 明确报告「跳过 review」及原因，而不是静默省略，也没有偷偷跑一轮。