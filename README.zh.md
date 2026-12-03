# skills

给用 Obsidian 笔记库思考的人写的智能体技能（Agent Skills）；也用来审阅智能体会话
（从 0.3.0 起），以及审阅一个仓库给智能体准备了哪些上下文。MIT 许可，有版本号，可以作为
Claude Code 插件市场安装。

[English README](README.md)

| 技能 | 作用 |
|---|---|
| [`companion`](skills/companion/SKILL.md) | 一个会反驳你的思考伙伴。开口之前先读你的笔记，表明立场；你现在说的话和过去写的矛盾时，它会把你自己的原话引出来；每次对话都以一份"下一步"菜单收尾。 |
| [`improve`](skills/improve/SKILL.md) | 一篇笔记的结构审阅。它读完这篇笔记和所有链接到它的笔记，回给你一份以编号"待改项"收尾的诊断；在你按编号批准之前，它一个文件都不改。批准后只改你点名的那几条，你的原文一字不动，并把做过的事记进日志。 |
| [`retrospective`](skills/retrospective/SKILL.md) | 针对智能体会话的复盘。它读取某个智能体运行时已经保存的会话记录——Claude、Qwen 或 Kimi——给出 4–6 条带出处的跨会话 Insight（引用到具体项目和会话），再给出最多 7 条写死的改动候选（Rule、改 Skill、建 Issue，以及仅 Claude 支持的 Memory），只有你按编号回复后才落地。不需要笔记库，也不需要 Overlay。能力、写入目标、支持版本与限制见 [docs/retrospective.md](docs/retrospective.md)（英文）。 |
| [`reviewing-agent-context`](skills/reviewing-agent-context/SKILL.md) | 审阅一个仓库的智能体上下文。一个确定性的校验脚本走一遍目录，报告每份指令文件、规则、技能、文档和生成物要占多少上下文，并对照可机器判定的评分条：断链与过深的引用、没人链接的附带文件、超长的正文、会过期的说法、重复的段落、always 层的 token 预算。之后由你按 rubric 决定留、并、挪还是删。它也会执行任意技能的 `evals/cases.json`，逐条给出判定。不需要笔记库；脚本需要 Python 3.9+。 |

状态：**0.1.1、0.2.0 和 0.3.0 已发布**——标签 `v0.3.0` 已推送，可以按标签固定 0.3.0。
retrospective 进入插件，它的 Stable 副本和 Candidate 副本逐字节相同，
标签说明里写清了这些字节上测过什么、没测过什么。**0.3.1 已经开成 PR**：两份清单都写
`0.3.1`、都列四个技能，`reviewing-agent-context` 随这个版本进入插件——在这个 PR 合进去、
`v0.3.1` 打出标签之前，固定 `v0.3.0` 拿不到它。[CHANGELOG](CHANGELOG.md)
写明这份副本凭什么、没凭什么。在大约十次真实笔记库的会话
都不再需要变通之前，版本号保持 0.x，所以 Overlay 的约定还可能变。
变更见 [CHANGELOG](CHANGELOG.md)。

## 安装

**Claude Code**

```
/plugin marketplace add dikology/skills
/plugin install dikology@dikology-skills
```

想固定版本，就按发布标签添加市场。在你改标签之前，技能不会自己变：

```
/plugin marketplace add https://github.com/dikology/skills.git#v0.3.0
/plugin install dikology@dikology-skills
```

打开你的笔记库，运行 `/companion`，或者直接说
"challenge me on <话题>"。想审阅一篇笔记，运行 `/improve [[笔记名]]`，或者
就在你正在看的那篇里说"improve this"。想复盘会话，在任意目录运行 `/retrospective`
（它读的是智能体会话，不是笔记），或用 `/retrospective note <一句话>` 记下一条，
留给之后的多会话复盘。

**Cursor、Codex 或任何能读 Agent Skills 的智能体。** `skills/` 下的每个技能文件夹都是
一个普通的技能。把 `skills/companion/`、`skills/improve/`、`skills/retrospective/` 和
`skills/reviewing-agent-context/` 复制到你的智能体的技能目录即可——qwen 认的是
`.qwen/skills/<技能名>/`，它不读 `.claude/skills/`；Kimi 认的是 `.kimi-code/skills/<技能名>/`。

**retrospective 和 reviewing-agent-context 还需要 Python 3.9+**：retrospective 的会话、便签、
写入目标和状态操作都走 `python3 skills/retrospective/scripts/retrospective.py` 这一个入口；
上下文审阅走 `python3 skills/reviewing-agent-context/scripts/audit_context.py <仓库>`，
同目录还有 `run_skill_evals.py` 用来跑某个技能的用例。只用标准库——
不装包、不需要安装器、没有任何遥测。retrospective 读取的只是你的智能体在本机上已经存下的会话记录。

## 做法：通用技能 + Overlay

一个天天用的技能，慢慢会塞满你自己的细节：你的索引页、你的日志格式、你的文件夹名、
你自己生活里的例子。再发布一个"干净"的分叉，你就有了两份：你继续用私有的那份，
公开的那份慢慢烂掉。

这个库换了条路（[ADR-0001](docs/adr/0001-overlay-not-fork.md)，英文）：

- **技能是通用的。** 它只假设有一个 Obsidian 笔记库，别的什么都不假设。
- **每个技能在你的笔记库里各有一个 Overlay**：在 `CLAUDE.md` 或 `AGENTS.md` 里加一小节，
  用技能的名字命名（`## Companion`、`## Improve`），告诉那个技能你的东西在哪儿。
  装两个技能就是两节；其中一节可以用大白话指向另一节
  （"index, log, skip list: as in `## Companion`"）。
- **Overlay 的每个字段都有兜底做法**，技能用到兜底时会明说。没有 Overlay 的笔记库
  照样能正常对话。

技能需要笔记库提供什么，都写在一个地方：它的 `Requires from the consuming vault`
一节。Overlay 长这样：

```markdown
## Companion

- index: [[home]]
- log: `journal/thinking-log.md`
- filing target: `## Lines I said`
- skip list: the `clippings/` folder
- soft topics: `health/`, #grief
- lang: zh

Also: when I mention a book, check `reading/` first.

## Improve

- index, log, skip list: as in `## Companion`
- schema: `meta/note-types.md`, the type is the `type:` property
- maturity: `status` — seed, growing, solid, stable; joins the index at solid
```

字段名保持英文，技能按原样读取。

这里的 `lang: zh` 把回复固定成中文，思考的同时也在练中文。不写这一行，companion
就用你写的语言回复。从笔记里引用的原话永远保持原来的语言，不翻译。

每个字段都可以不写。缺了哪个，技能会说一次，并说明用什么兜底。

**companion** 读 `## Companion`：

| 字段 | 告诉 companion 什么 | 不写时的兜底 |
|---|---|---|
| `index` | orient 从哪一页开始 | 在笔记库里搜索这个话题 |
| `log` | 每次会话记一行的文件；没选的收尾菜单记为 `menu unpicked`，下次会话开头提一次 | 什么都不写 |
| `filing target` | `[a]` 把你自己的那句话原样、带日期，记在本次话题那篇笔记的哪个标题下 | 在对话里把那句话还给你，由你自己放 |
| `skip list` | 哪些笔记、文件夹或 callout 不是你的声音，永远不引用 | 只有折叠的 `> [!quote]- AI capture` callout 和日志，这两样在任何笔记库里都跳过 |
| `soft topics` | 在哪些文件夹或标签下关掉反驳姿态：不表明立场，不唱反调 | 只有在对话中说"这件事还很 raw，我还没缓过来"才会放软 |
| `lang` | 固定回复语言 | 用你写的语言回复 |

**improve** 读 `## Improve`：

| 字段 | 告诉 improve 什么 | 不写时的兜底 |
|---|---|---|
| `index` | 一篇晋升后的笔记进哪个目录 | 跳过目录这一步，诊断里也不出 INDEX 那行 |
| `log` | 每篇笔记每次会话记一行的文件，还可以有它的操作词表（默认 `improve`、`promote`、`split`） | 什么都不写 |
| `schema` | 每种笔记类型该有的小节写在哪儿，以及哪个 frontmatter 属性记着类型 | 从这篇笔记和它的同辈笔记推断结构，并说明是推的 |
| `maturity` | 那个 frontmatter 属性、它的阶梯，以及笔记到第几级进目录 | 不出 MATURITY 一节，也不提晋升，连暂缓的提议都没有 |
| `verification marker` | 没有出处的说法怎么标注 | 一条 HTML 注释 `<!-- NEEDS VERIFICATION: <reason> -->` |
| `skip list` | 哪些文字不是你的声音，于是不改写、不标注、不在里面加链接 | 只有折叠的 `> [!quote]- AI capture` callout |

完全没有 `## Companion` 时，第一次会话会说明这一点，用一条消息问齐所有字段，给你看它要写的
那一节，等你同意后才写入。拒绝也没关系，会话照样进行，全部走兜底。笔记库里没有笔记，
就是纯聊天模式：没有引用，也不指出矛盾。

完全没有 `## Improve` 时，improve 在诊断开头把六个兜底各说一次，然后照常往下做：
照样读完那篇笔记，照样给出编号的待改项，照样在你批准之前一个字都不写。它不会替你写
Overlay。两个技能都一样：有几条硬规则写在技能里，不靠 Overlay——你不明确要求改写，
你的原文就不动；诊断那一轮不改任何文件；没点名的待改项算拒绝。

字段后面写的都是你自己的指令。技能会照做，但从不依赖它们，所以同一个技能在没有这些
指令的笔记库里也能用。

这个库里的每个笔记库技能都守同一条规则，你也可以拿这个做法去写自己的技能：技能保持通用，
写明它需要笔记库提供什么、每一项的兜底是什么，其余的让每个笔记库自己说。

## retrospective：不围着笔记库转的那个技能

retrospective 读的是智能体会话记录，不是笔记，所以没有笔记库可以放 Overlay，上面那套做法
对它不适用（[ADR-0003](docs/adr/0003-agent-adapters-not-agent-forks.md)，英文）。替代它的是
**Agent adapter**（智能体适配器）：一份共享内核负责流程、收件箱、台账和抑制规则，每个运行时
各有一个适配器负责会话发现与解析、当前会话身份、能力声明和写入目标。技能从不直接调用适配器，
一律走同一个入口；适配器 `capabilities` 的回答是唯一可机读的能力清单。某个能力没被声明，
就明说不支持，绝不悄悄换成 Claude 的做法。

对你来说，差别主要在这里：

| | Claude | Qwen | Kimi |
|---|---|---|---|
| Memory 改动候选 | 写入，沿用已有的项目 memory 格式 | **不支持** | **不支持** |
| Rule → 本项目 | `AGENTS.md`，没有则 `CLAUDE.md` | `QWEN.md` | `.kimi-code/AGENTS.md` |
| Rule → 有意跨工具 | 同一个文件，忽略 `scope` | `AGENTS.md` | `AGENTS.md` |
| Rule → 个人 / 全局 | 从不 | 只有你明确指定 | 只有你明确指定 |
| 改 Skill、建 Issue、共享收件箱、拒绝记录 | 支持 | 支持 | 支持 |

只在 **macOS** 上针对 **Qwen Code 0.28.3** 与 **Kimi Code 2.7.2** 测量过，加上迁移中原样
保留的 Claude 集成；不声称支持其他版本，不声称支持 Linux 和 Windows，也不声称能把
Claude + Qwen + Kimi 的会话合成一次跨智能体复盘——一次复盘只读一个适配器的历史。
两条版本声明的分量并不相同：Qwen 的会话记录格式由一次真实无头会话在发布副本上确认过，
Kimi 的依据是针对 2.7.2 存储与事件格式的 fixture 加行为矩阵——发布副本没有跑过 Kimi 真实会话，
这一点在 [CHANGELOG](CHANGELOG.md) 里如实记着。
另外几条限制：Claude 的当前会话身份取"最近修改的会话记录"，并行的 Claude 会话可能被认错；
三个运行时的 Skill 归因都不完整；会话存储为空是"数据不可用"的警告，不等于你什么都没做。
完整的能力与写入目标矩阵见 [docs/retrospective.md](docs/retrospective.md)（英文）。

## 目录

- `skills/`：稳定版技能，插件发布的就是这些。它就是插件根目录：安装时只复制这个文件夹，
  其余都不带。插件清单在它里面的 `.claude-plugin/`。
- `labs/companion/`、`labs/improve/`、`labs/retrospective/` 和 `labs/reviewing-agent-context/`：
  Candidate，每个技能一份工作副本。必须先和自己的稳定版对比打分，才能替换它。测试和
  fixture 都在 `labs/evals/`，不进运行时包。唯一的例外是技能自带的 `evals/cases.json`：
  那是技能自己要跑的数据，不是本工具的测试，而 R7.1 要求它和被描述的技能放在同一处。
- `labs/evals/`：评测工具：合成的 Fixture 笔记库、写好剧本的会话、评分器。按名字跑
  任何技能（`run_evals.py improve`），用例取自 `labs/evals/cases/<技能名>.json`。
  `retro_gate.py` 按适配器分列给 retrospective 的行为矩阵打分。
  `test_audit_context.py` 和 `test_run_skill_evals.py` 是上下文校验脚本自己的测试——不跑模型，
  和这里其他测试一起被 `unittest discover` 收进去。
- 仓库根目录的 `.claude-plugin/`：插件市场的清单文件。
- `GLOSSARY.md`：术语表（英文）：Overlay、Agent adapter、Corpus、Consuming vault、
  Fixture vault、Stable/Candidate、Retrospective、Retro note、Retro candidate。
- `docs/retrospective.md`：retrospective 的能力矩阵、写入目标与支持范围（英文）。
- `docs/adr/`：设计决定和背后的理由（英文）。

## 许可

[MIT](LICENSE)
