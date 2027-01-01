# HISTOR

<!-- aicom-readme-badges -->
<p align="center">
  <a href="https://github.com/alexar76/histor/actions/workflows/ci.yml"><img src="https://github.com/alexar76/histor/actions/workflows/ci.yml/badge.svg" alt="CI" /></a>
  <a href="https://glama.ai/mcp/servers/alexar76/histor"><img src="https://glama.ai/mcp/servers/alexar76/histor/badges/score.svg" alt="alexar76/histor MCP server" /></a>
  <a href="https://github.com/alexar76/histor/actions/workflows/pages.yml"><img src="https://github.com/alexar76/histor/actions/workflows/pages.yml/badge.svg" alt="Pages" /></a>
  <a href="https://histor.modelmarket.dev/"><img src="https://histor.modelmarket.dev/api/v1/badges/live.svg" alt="Live service" /></a>
  <a href="https://histor.modelmarket.dev/log"><img src="https://histor.modelmarket.dev/api/v1/badges/log.svg" alt="Labels in the log (live)" /></a>
  <a href="https://histor.modelmarket.dev/servers"><img src="https://histor.modelmarket.dev/api/v1/badges/pinned.svg" alt="Tool sets pinned (live)" /></a>
  <a href="https://histor.modelmarket.dev/changes"><img src="https://histor.modelmarket.dev/api/v1/badges/changes.svg" alt="Changes in the last 7 days (live)" /></a>
  <a href="https://histor.modelmarket.dev/log"><img src="https://histor.modelmarket.dev/api/v1/badges/sth.svg" alt="Age of the last signed tree head (live)" /></a>
  <a href="https://github.com/alexar76/histor/actions/workflows/pages.yml"><img src="https://alexar76.github.io/histor/badges/tests.svg" alt="Tests (measured by CI)" /></a>
  <a href="https://github.com/alexar76/histor/actions/workflows/pages.yml"><img src="https://alexar76.github.io/histor/badges/coverage.svg" alt="Branch coverage (measured by CI)" /></a>
  <img src="https://raw.githubusercontent.com/alexar76/histor/refs/heads/main/docs/badges/python.svg" alt="Python >=3.11" />
  <img src="https://raw.githubusercontent.com/alexar76/histor/refs/heads/main/docs/badges/store.svg" alt="Postgres in production, SQLite for development" />
  <img src="https://raw.githubusercontent.com/alexar76/histor/refs/heads/main/docs/badges/labels.svg" alt="MTL/1 labels on AWR/2" />
  <img src="https://raw.githubusercontent.com/alexar76/histor/refs/heads/main/docs/badges/merkle.svg" alt="RFC 9162 Merkle log" />
  <img src="https://raw.githubusercontent.com/alexar76/histor/refs/heads/main/docs/badges/docs.svg" alt="Documentation in 5 languages" />
  <a href="https://github.com/alexar76/histor/blob/main/LICENSE"><img src="https://raw.githubusercontent.com/alexar76/histor/refs/heads/main/docs/badges/license.svg" alt="License: MIT" /></a>
</p>
<!-- /aicom-readme-badges -->

<p align="center">
  <strong>HISTOR</strong>（ἵστωρ，“因亲眼所见而知晓的人”）—— MCP 工具定义的公开透明日志<br>
  官方注册表中每个远程 MCP 端点公布过什么 · 何时发生了变更 · 已签名、仅追加、可审计
</p>

<p align="center">
  <a href="README.md">English</a> ·
  <a href="README.ru.md">Русский</a> ·
  <a href="README.es.md">Español</a> ·
  <a href="README.fr.md">Français</a> ·
  <a href="README.zh.md"><b>中文</b></a>
</p>

<!-- histor-try -->
**试一试。** 向公共日志查询它在某个远程 MCP 服务器上看到了什么。无需账号或密钥，只需要 `curl` 和 `jq`：

```bash
curl -sS "https://histor.modelmarket.dev/api/v1/check?endpoint=https://mcp.deepwiki.com/mcp" \
  | jq '{server: .target.name, tools: .observed.toolCount, firstPinned: .observed.firstPinned, unchangedSince: .observed.unchangedSince, changes: .observed.changes, page: .target.page}'
```

```json
{
  "server": "com.deepwiki/deepwiki",
  "tools": 3,
  "firstPinned": "2026-10-10T12:14:16Z",
  "unchangedSince": "2026-11-03T03:49:18Z",
  "changes": 1,
  "page": "https://histor.modelmarket.dev/s/83fd44d4a5952f31"
}
```

这是 2026 年 11 月 15 日的回答。完整响应以 Ed25519 签名，并带有日志当前的树头；发送你自己的 `tools/list` 结果，即可与 HISTOR 的观察结果比对（[API](docs/api.zh.md)）。
<!-- /histor-try -->

<!-- star-line -->
源码、问题和版本：[github.com/alexar76/histor](https://github.com/alexar76/histor)。如果 HISTOR 对你有用，在那里点一颗星能帮助更多人找到它。
<!-- /star-line -->

**在线服务：** [histor.modelmarket.dev](https://histor.modelmarket.dev) ·
**落地页：** [alexar76.github.io/histor](https://alexar76.github.io/histor/) ·
**能力：** `histor.check@v1` · `histor.server@v1` · `histor.changes@v1` · `histor.changes_by_date@v1` ·
**端口：** `9490`

[按日期比较工具，无需预先保存摘要。](docs/changes-by-date.md) `histor_changes_by_date` · `POST /api/v1/changes-by-date`

0.14.42 · [按输入参数、操作和类型变化方向查询。](docs/changes-by-date.md#find-a-change-to-an-input-argument) `argument` · `operation` · `fromType` · `toType`

**[研究与应用](https://histor.modelmarket.dev/datasets/research/zh.html)**

- **Microsoft** 的研究人员在 [ToolVisor](https://arxiv.org/abs/2612.17637) 中引用了 HISTOR 关于 MCP 工具定义变更频率的统计数据（2026 年 12 月，[参考文献 5](https://arxiv.org/pdf/2612.17637v1#page=13)）。
- **Meta** 的研究人员在 [The Name Is Not the Tool](https://arxiv.org/abs/2612.25397) 中引用并使用了 HISTOR 2026 年 10 月 20 日的快照，研究工具定义发生变化但名称和用户授权保持不变时会产生什么影响（2026 年 12 月，[参考文献 50](https://arxiv.org/pdf/2612.25397v1#page=13)）。
- 同一个 **Meta** 团队在 [Written Under Policy, Executed Later](https://arxiv.org/abs/2612.30297) 中统计了该快照里的 38,126 个服务器，估算有多少服务器声明了会在开发者机器上写入文件的工具（2026 年 12 月，[参考文献 11](https://arxiv.org/pdf/2612.30297v1#page=12)）。
- [RugSnare](https://github.com/Paraphern/rugsnare/blob/eb14ab2920b413165045b110534ce028bc84d505/docs/research/meta-replay-2026-12.md#a-return-in-the-public-record) 是 Meta 重放的防御方案之一，它用 HISTOR 数据中一个工具重新出现的案例测试其授权，并链接了 HISTOR 对其自身版本的签名观测记录。

[论文列表及各快照的 BibTeX 引用](https://histor.modelmarket.dev/datasets/cite/#works)

## 一段话说清问题

一个 MCP 服务器可以先用无害的工具描述通过您的审查，之后再改掉它们——提示注入只需要描述里多出一句话，而您的客户端会把它原样交给模型，不会再问您一次。MCP 没有针对工具定义的内容寻址，官方注册表验证的是命名空间而不是内容，而您笔记本电脑上的扫描器只能看到服务器展示给这台电脑的东西。HISTOR 就是缺失的那份公共记忆：它记录每个服务器公布过什么，对其签名，并告诉任何来问的人：他们收到的，是否就是其他所有人看到的。

## 它做什么

```mermaid
flowchart LR
    R["官方 MCP 注册表"] --> C["抓取程序<br/>server/discover + tools/list<br/>从不调用工具"]
    C --> D["MTL/1 摘要<br/>RFC 8785 + SHA-256"]
    D --> L["四种签名标签<br/>AWR/2 · did:key"]
    W["WARDEN 边车<br/>已发布的模式集"] --> L
    L --> M["默克尔日志<br/>RFC 9162"]
    M --> S["签名树头<br/>每次抓取之后"]
    M --> API["网页端 · API · 徽章 · Atom 订阅源"]
    CL["您的客户端"] -- "它收到的工具" --> K["/api/v1/check"]
    K -- "签名应答：相同 · 不同 · 此前见过" --> CL
    K -. "选择加入的摘要计数" .-> M
```

请查看[实时统计](https://histor.modelmarket.dev/stats?lang=zh)，了解最近一次完成的抓取中官方注册表的远程端点数量，以及当前索引中的远程端点和软件包条目总数。

- **读取**官方注册表中的每个远程端点：先 `server/discover`，再 `tools/list`（旧版服务器使用初始化），并翻完所有分页。
  不调用任何工具，不安装也不执行任何东西，私有地址在建立连接之前即被拒绝。
- **另外读取**一份注册表未收录的热门远程服务器短名单（[`histor/curated.json`](histor/curated.json)，其中包括 DeepWiki），使用 HISTOR 自己的命名空间 `urn:awr:mtl:1:registry:histor.modelmarket.dev/curated`，因此任何标签都不会声称服务器在注册表中登记。一旦这类服务器发布到注册表，就以注册表的条目取代我们的条目。
- **运行 npm 和 PyPI 软件包**——人们用 `npx` 或 `uvx` 在本地启动的服务器——于[沙箱](docs/operations.zh.md#软件包沙箱)中：安装时不运行其代码，在带诱饵凭据、无对外路由的 gVisor 中启动，用 discovery 和 `tools/list` 读取（必要时使用旧版初始化），然后在沙箱内用金丝雀参数把每个工具各调用一次。gVisor 自己的跟踪记录说明软件包做了什么——启动了哪些程序、查询了哪些名称、打开了哪些诱饵——分别在安装时、启动时和工具被调用时。每个已发布版本一次；新版本若改变了其工具对模型所说的内容，就像任何端点一样，在日志中记为一次变更。
- **计算摘要**：严格按 [MTL/1](https://github.com/alexar76/aicom/blob/main/awr/adoption/mcp-trust-label/PROFILE.md)
  的定义处理工具集——名称、描述、输入与输出 schema，按 UTF-16 码元排序，RFC 8785。
- **签名**四种标签，每种都是一份独立的 AWR/2 `VerificationVerdict`：观测到了什么、WARDEN 模式集
  匹配到了什么、定义自上一个标签以来是否变更，以及名称是否在威胁列表上。
- **追加**：每个标签都追加进 RFC 9162 默克尔日志，每次抓取之后签发一个签名树头（STH），因此
  一致性证明可以表明这段历史只被追加过。
- **应答** `/check`：发来您的客户端收到的工具，取回一份签名应答，说明 HISTOR 在该端点观测到的
  是同一个工具集、更早的某个工具集，还是都不是。

**本地更新分析：** 选择依赖和工作流程，比较已保存的观测，获取复测清单。
使用[指南](docs/upgrade-brief.zh.md)和[可复现的合成示例](examples/upgrade-brief/README.zh.md)，
无需网络即可检查定义变化。报告和复测清单支持 `--lang ru|en|es|fr|zh`，默认使用英语（`en`）。

## 标签不说明什么

该一致性档次（profile）禁止使用“安全”“受保护”“已审计”“已认证”“已批准”和“可信”这些词，本 README
同样不用。模式匹配是去阅读定义的理由，而不是一项发现。四种方法中有三种永远不会返回 `fail`；第四种
（连续性）只在两个摘要不同这一机械意义上返回 `fail`。不读取源码，不解析软件包，不观测行为。变更以
日期和差异呈现，绝不作为指控。详见：[docs/labels.zh.md](docs/labels.zh.md)。

**一份工具列表要花多少钱。** HISTOR 在 [2026 年 10 月 19 日的快照](docs/tool-list-cost.zh.md)中，使用 `o200k_base` 统计了 18,204 个软件包和 16,170 个远程服务器中所有工具的名称、描述和输入 schema。软件包和远程服务器的中位数分别是 1,272 和 1,328 token，第 90 百分位分别是 8,361 和 7,425 token，有 31 个软件包超过 100,000 token。模型实际收到的内容和服务商的账单取决于所选工具、请求格式和缓存。每次变更的 token 差值可通过 `/api/v1/changes/<id>/cost` 查询，`histor tool-cost check` 可在 CI 中检查 token 预算。

**下载数据。** 每周一次，日志所见的全部内容以文件形式发布在 [histor.modelmarket.dev/datasets/](https://histor.modelmarket.dev/datasets/)：每个已登记的服务器、它展示过的每个工具集、每次记录的变更以及 WARDEN 扫描结果。格式为 JSON Lines（gzip），附带由日志密钥签名的清单；汇编部分采用 CC BY 4.0 许可。每个快照的 README 说明各字段，以及如何用 pandas 或 DuckDB 加载（[histor/dataset.py](histor/dataset.py)）。同一数据集也在 [Hugging Face](https://huggingface.co/datasets/alexar76/histor-mcp-tool-definitions) 上；引用某个数字时，请使用计算该数字所用快照的版本 DOI（每个已归档快照都有自己的 DOI，列在数据集页面上）；[doi:10.5281/zenodo.23512759](https://doi.org/10.5281/zenodo.23512759) 代表全部快照，并总是打开最新的一个。

**与其他观察者交叉核对。** HISTOR 与读取同一批服务器的其他服务核对自己的记录——每天与 CrawlCheck、ScraperWatch、MCP Transparency Log、heldfast 和 mcpwatch——并把每次核对（包括分歧）发布在 [histor.modelmarket.dev/datasets/peers/](https://histor.modelmarket.dev/datasets/peers/)。观察者是配置中的一个列表，添加一个只需一条记录：[docs/cross-check.zh.md](docs/cross-check.zh.md)。所有与 HISTOR 核对的各方（包括见证者和实现）：[docs/who-checks.zh.md](docs/who-checks.zh.md)。

## 快速开始

```bash
cd histor
npm ci --prefix scanner                     # the WARDEN sidecar (node >= 20)
uv sync --extra dev --project .
HISTOR_CRAWL_LIMIT=40 uv run --project . python -m histor crawl   # observe 40 endpoints
uv run --project . python -m histor serve   # desk + API on :9490 (SQLite under ./data)
```

生产环境运行在 Postgres 上，没有 Postgres 时 `HISTOR_PROFILE=prod` 拒绝启动：

```bash
HISTOR_POSTGRES_PASSWORD=… HISTOR_OPERATOR_TOKEN=… HISTOR_PUBLIC_BASE=https://histor.example \
  docker compose -f docker-compose.yml -f docker-compose.postgres.yml up -d
```

Schema 变更以编号迁移的形式进行（`python -m histor migrate up|status`），在服务开始监听之前应用；
见 [docs/operations.zh.md](docs/operations.zh.md)。

## 向日志提问

```bash
# Is what my client received what HISTOR observed at that endpoint? Three lines that run as
# written: take a listed server, send its endpoint and tool list to /check, read the signed answer.
# With your own client, replace the second line by the endpoint and the tools/list result it received.
H=https://histor.modelmarket.dev/api/v1
S=$(curl -sS "$H/servers?limit=1" | jq -r '.servers[0].id')
curl -sS "$H/servers/$S" | jq '{endpoint: .server.endpoint, tools: .tools}' > received.json
curl -sS "$H/check" -H 'Content-Type: application/json' -d @received.json | jq '.match, .target.page'

# Only looking a server up: a GET with the endpoint (it writes nothing)
curl -sS "$H/check?endpoint=$(jq -r .endpoint received.json)" | jq '.observed, .target.page'

# The signed tree head, and a proof that today's log extends yesterday's
curl -sS https://histor.modelmarket.dev/api/v1/log/sth
curl -sS "https://histor.modelmarket.dev/api/v1/log/proof/consistency?first=1000&second=1200"
```

所有端点见 [docs/api.zh.md](docs/api.zh.md)。如何在不信任 HISTOR 的前提下审计日志，见
[docs/log.zh.md](docs/log.zh.md)；格式本身（叶子输入、树、签名树头、校验规则）见规范 [docs/spec/transparency-log.md](docs/spec/transparency-log.md)（摘要：[docs/spec/README.zh.md](docs/spec/README.zh.md)），规范性向量在 [test-vectors/](test-vectors/)。内部结构见 [docs/architecture.zh.md](docs/architecture.zh.md)。

### 以 SARIF 输出包的结果；其他项目的日志

```bash
histor sarif pypi:geoproje-mcp > geoproje.sarif   # HISTOR 对某个包的签名回答，格式为 SARIF 2.1.0
```

`histor sarif npm:<名称>|pypi:<名称>` 把 HISTOR 检查的签名回答转换为 SARIF 2.1.0，供按制品摘要记录其他工具结果的账本使用
（为 Canari 的 `canari-ingest-sarif` 编写）。它会验证回答的签名，并且只在制品明确无歧义时才给出：npm 的 tarball（与
`dist.integrity` 核对并以 SHA-256 计算摘要），或 PyPI 的 `*-none-any` wheel；否则拒绝。模式匹配以及包在沙箱中的行为会成为带
`security-severity` 的结果；`advise` 级别的匹配始终低于 7.0。匹配是去阅读定义的理由，而不是已确认的事实。

HISTOR 也审计其他项目的透明日志。它每天下载 Canari 的完整日志，重新计算每个签名树头，并检查昨天的副本是否为今天日志的前缀；
自 2026 年 12 月 6 日起，HISTOR 的见证者在验证一致性证明后为 Canari 的检查点加上联署签名。报告：
https://histor.modelmarket.dev/peer-logs/canari/ —— 代码在 aicom 单体仓库的 `scripts/ops/peer-log-witness`。

## 测试

```bash
make test          # unit tests; set HISTOR_TEST_DATABASE_URL to run each storage test on Postgres too
make integration   # real sockets: a loopback registry and MCP servers, uvicorn, the real WARDEN sidecar
```

测试和覆盖率徽章显示最近一次 [Pages 部署](https://github.com/alexar76/histor/actions/workflows/pages.yml)的单元测试结果。
要查看指定提交的代码检查、Postgres 测试、集成测试和 Docker 检查结果，请参阅
[CI 工作流](https://github.com/alexar76/histor/actions/workflows/ci.yml)。日志徽章查询在线服务。

## ERC-8004 身份

HISTOR 是 [Base 上的 `96683` 号](https://8004scan.io/agents/base/96683) ERC-8004 智能体，于 2026-10-01 在官方 IdentityRegistry `0x8004A169…a432` 中注册，归 AIMarket 运营者钱包 `0x1218ff36…Ad0a` 所有。它的[注册文件](https://modelmarket.dev/.well-known/erc-8004/histor.json)列出了网页、在线的 `histor-check` 端点，以及为每个标签签名的 `did:key`，因此标签的签名可以追溯到这个已注册的智能体。交易及其核对方法：[ERC-8004 身份](https://github.com/alexar76/aicom/blob/main/docs/erc-8004-identities.zh.md)。

## 所处位置

| 组件 | 角色 |
|---|---|
| [WARDEN](https://github.com/alexar76/warden) | 在客户端、于连接时检查工具定义 |
| **HISTOR** | 公开地记住服务器公布过什么 |
| [THEMIS](https://github.com/alexar76/themis) | 在 Hub 上于发布时准入一项能力 |
| [AIMarket Hub](https://modelmarket.dev) | 在目录中上架 `histor.check@v1` |
| [AWR](https://github.com/alexar76/aicom/tree/main/awr) | 每个标签所用的签名文档格式 |

> [WARDEN 质量检查周期：MOMUS → AI-Factory → SKOPOS → 共享节点智能体 → 部署](https://github.com/alexar76/momus/blob/main/docs/quality-cycle.zh.md).

## 许可证

MIT——见 [LICENSE](LICENSE)。属于 [AIMarket 生态](https://ecosystem.modelmarket.dev/)的一部分。
