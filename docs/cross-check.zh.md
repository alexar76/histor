# 与其他观察者交叉核对

[English](cross-check.md) · [Русский](cross-check.ru.md) · [Español](cross-check.es.md) · [Français](cross-check.fr.md) · [中文](cross-check.zh.md)

谁在与 HISTOR 核对（包括见证者和实现）: [who-checks.zh.md](who-checks.zh.md).

读取 MCP Registry 中服务器工具列表的服务不只有 HISTOR。独立读取同一批服务器的观察者可以互相核对：出现分歧，说明服务器
给它们返回了不同的内容（因客户端、地区或时间而异），或者其中一方有缺陷。HISTOR 按计划与这些观察者核对自己的记录，并把
每一次核对（包括分歧）发布在 https://histor.modelmarket.dev/datasets/peers/ 。

## 观察者

| 观察者 | 方法 | 计划 | 发布位置 | 起始日期 |
|---|---|---|---|---|
| CrawlCheck（crawlcheck.io） | 工具集摘要 | 每天 UTC 12:00 | `/datasets/peers/crawlcheck/` | 2026-11-07 |
| ScraperWatch（scraperwatch.com） | 按字段的变更 | 每天 UTC 12:00 | `/datasets/peers/scraperwatch/` | 2026-11-01 |
| MCP Transparency Log（yassinht/mcp-transparency-log） | 工具集摘要，每天 1000 台服务器 | 每天 UTC 12:00 | `/datasets/peers/mcp-transparency-log/` | 2026-11-27 |
| heldfast（rufat325/heldfast-feed） | 逐个工具的指纹，每天 1000 台服务器 | 每天 UTC 12:00 | `/datasets/peers/heldfast/` | 2026-11-27 |
| mcpwatch（mcpwatch.io） | 工具集摘要，每天 1000 台服务器 | 每天 UTC 12:00 | `/datasets/peers/mcpwatch/` | 2026-12-09 |

这个列表是一个配置文件：主机上的 `/etc/histor/peers.json`（本仓库中的 `deploy/peers.json`）。它的公开形式是
https://histor.modelmarket.dev/datasets/peers/index.json ：每个观察者、其方法、来源和计划，以及最近一次核对的日期。
每天一个文件夹 `/datasets/peers/<观察者>/<YYYY-MM-DD>/`，`latest/` 指向最新的一天。列表出现之前使用的地址
`/datasets/xcheck-crawlcheck/` 也指向同一位置。

## 添加观察者

发布 MTL/1 工具集摘要（见下文）的观察者，只需要在列表中加一条记录：

```json
{
  "slug": "example",
  "name": "Example Observer",
  "contact": "ops@example.org",
  "method": "digest",
  "window_hours": 24,
  "sources": [{"name": "list", "url": "https://example.org/histor-list.jsonl"}]
}
```

来源是观察者通过 https 发布的任何文件，每读取一次服务器一行：`name`（注册表中的名称）、`endpoint`、`digest`（SRI 或
十六进制）和 `read_at`（RFC 3339），格式为 JSON、JSON Lines 或 CSV。CrawlCheck 的变更流按原样读取。`digest` 为 null 并带
有 `outcome` 字段的行，表示观察者未能读取该服务器。`histor-peers.timer` 每天运行所有记录
（`deploy/peers_check.sh`、`histor/peers.py`）；见 [operations.zh.md](operations.zh.md)。以 ScraperWatch 格式发布按字段变更日志的观察者，使用方法 `field-diff`，参数参照 `deploy/peers.json` 中 ScraperWatch 的记录。

列出整个注册表（而不仅是变更）的来源按天分批核对。记录中写 `"max_rows": 1000` 时，N 行的文件按 `name`、换行符和
`endpoint` 的 SHA-256（前八个字节，大端序，对份数取模）分成 ceil(1.1 × N / 1000) 份，每天核对编号等于“当天的序数对份数取模”
的那一份。每台服务器每隔这么多天被核对一次；报告写明核对的是哪一份，任何人都能重新算出其中包含哪些行。每核对一行就是对
HISTOR API 的一次请求，因此每天的份额有上限。

## 方法：工具集摘要

它就是 MTL/1 的工具集摘要（[labels.zh.md](labels.zh.md)）。每个工具取：`name`、`description`（缺失时为 `""`）、
`inputSchema`（缺失时为 `{}`），以及仅当服务器发送了对象时的 `outputSchema`；工具按名称的 UTF-16 码元排序；按 RFC 8785
生成规范 JSON；SHA-256，写成 SRI 字符串。CrawlCheck 在其 lockfile 规范中称之为 `jcs_v1.tools_sha256`
（https://crawlcheck.io/spec/mcp-lockfile ）。2026 年 11 月 7 日核对：CrawlCheck 的两个测试向量、由 CrawlCheck 服务计算的
六个取自 HISTOR 记录的工具集，以及 CrawlCheck 自己的服务器，双方得到的摘要都相同。

两个服务都把 `annotations`、`title` 和 `icons` 纳入单独的附加字段摘要。2026 年 11 月 7 日，
[CrawlCheck 报告](https://github.com/modelcontextprotocol/registry/issues/82) 30 个附加字段摘要一致，
其中 crawlcheck.io/mcp 的值为 `sha256-G44DGgW7…`。这一结果适用于当时的样本。比较附加字段摘要还取决于编码方式和存储限制。
每日运行只比较工具集摘要，因为两个来源都不提供附加字段摘要。

观察者发布的每一行都与 HISTOR 对该服务器的时间线（`/api/v1/servers/<id>`）比较：

| 结论 | 含义 |
|---|---|
| `agree` | 在对方读取的时刻，HISTOR 的摘要与之相同（落在 HISTOR 两次读取之间时，两次中任一次都算） |
| `agree_nearby` | 不是 HISTOR 当时的摘要，但 HISTOR 在窗口内见过它：服务器在两次读取之间发生了变化 |
| `agree_other_revision` | 不是 HISTOR 日志在窗口内的摘要，但与 HISTOR 在 `initialize` 之后从该服务器读到的工具集完全相同（服务器记录中的 `otherRevision`）：服务器对以握手开始的客户端和发送 2026-07-28 的客户端给出不同的定义，两个观察者的询问方式不同。HISTOR 保存的是最近一次这样的读取，而不是对方读取时刻的读取 |
| `differ_numbers_only` | 不同，但 HISTOR 在窗口内看到的该服务器的每一次变更都只替换了工具描述中的数字：这是一个实时计数器（例如网关的目录规模），两次读取恰好落在它的两次跳动之间。依据 HISTOR 的变更记录判断；若窗口内的某次变更不在其中，或替换了别的内容，该行仍为 `disagree` |
| `differ_other_revision` | 不同，且该行给出了读取时的协议修订版（`protocol_version`），与 HISTOR 当时那次读取的修订版不同；HISTOR 没有该行修订版下的读取可供比较。服务器可能按修订版给出不同的定义，这里无法把它与真正的差异区分开，因此该行不计为分歧 |
| `disagree` | HISTOR 在窗口内有摘要，但从未见过这一个 |
| `histor_no_digest` | HISTOR 在窗口内没有该服务器的摘要（未读取，或 MTL/1 无法计算摘要的列表），或者在对方读取的时刻 HISTOR 的尝试没有得到摘要（robots.txt 禁止该地址，或出错），且窗口内没有更晚的摘要：它持有的摘要是此前的 |
| `histor_robots` | 与 `histor_no_digest` 相同，但原因是服务器的 robots.txt：它禁止 HISTOR 访问该地址，或无响应（RFC 9309 此时要求视为禁止）。HISTOR 不碰这样的服务器，因此另一位观察者的读取是唯一的读取；该行保留 HISTOR 记录的规则（`robots`）。自 2026-12-09 起；此前这类行计为 `histor_no_digest` |
| `histor_out_of_reach` | 该次读取早于 HISTOR 为该服务器返回的历史，因此未作比较（仅见于没有下文 `?at=` 形式的 HISTOR） |
| `not_listed` | HISTOR 未收录这个名称和地址 |
| `theirs_no_digest` | 对方观察者未能读取该列表（`digest` 为 null，原因见 `outcome`） |
| `bad_row` | 字段缺失或无法读取 |

2026 年 12 月 1 日的两项补充，来自 [histor#13](https://github.com/alexar76/histor/issues/13) 中的讨论。来源可以为每一行提供 `protocol_version`，即服务器为该次读取选择的 MCP 修订版（MCP Transparency Log 自 12 月 2 日起提供）；报告中随之带有记录双方修订版的 `protocol`。报告还按端点主机统计 `disagree` 行（`disagree_by_host`，两行及以上的主机）：一个从同一主机提供大量注册项并同时更改它们的网关只占一行，而不是几十个互不相关的服务器。

每条 `disagree` 记录都显示这次比较中已知的协议版本。`protocol` 对象中的 `theirs` 是服务器为另一位观察者选定的 MCP 版本，`histor` 是 HISTOR 读取时的版本。如果另一位观察者公布了请求版本，则记录在 `theirs_requested` 中。例如，mcpwatch 输入中的 `protocol` 是其在 `initialize` 中请求的版本。只有协商后的版本才可能影响摘要比较。协商版本未知时，JSON 显示 `null`，Markdown 显示 `unknown`。

服务器页面（`/api/v1/servers/<id>`）只带最近 400 次读取；对每半小时读取一次的服务器来说，大约是八天。CrawlCheck
的变更流还给出每次变更之前的列表，有时是几周前读取的。如果某一行的窗口早于满页上最早的一次读取，就改用
`/api/v1/servers/<id>?at=<read_at>` 来判断，它返回该时刻前后的时间线（两侧各至多 200 次读取），并在 `labelsAt` 中给出代表该时刻的标签（[labels.zh.md](labels.zh.md)）。2026-11-28 之前，
这类行只与最近的读取比较：11 月 7 日至 28 日因此发布了 11 行 `disagree` 和 172 行 `histor_no_digest`，而 HISTOR
实际上与这些读取一致，另有 3 行真正的 `disagree` 被掩盖。因连接失败或收到 502、503、504 的请求会在 2、10、30、60
秒后重试，这样运行期间服务重启不会使整次运行失败。

CrawlCheck 变更流中的一条事件只给出一个地址，即事件发生时该条目的地址，同时带有变更之前的摘要及那次更早读取的
时间。如果注册表条目在两次读取之间换了地址，更早的那次读取是在旧地址上做的。当变更流中已有同一次读取（作为它自己
那条事件的“之后”）时，这一行被略去；否则，如果它在事件给出的地址上不一致，还会在该条目的其他地址上判断，一致时记为
`agree`，并用 `endpoint_then` 标出地址。2026-11-28 之前，更早的读取总是与新地址对比：11 月 7 日至 28 日发布的不一致中
有两条就是这种读取（com.evidentagents/reviews 和 com.odilelabs/gate）。

之所以需要窗口（默认 24 小时），是因为有些服务器每次被读取时列表都会变化：11 月 7 日试过的七台服务器中，有四台大约每
30 分钟就得到一个新的摘要。这时两个观察者只能“相近”一致。

对 CrawlCheck，运行读取两个来源：其公开变更流（https://crawlcheck.io/api/v1/mcp/changes ，最新的 500 个事件，约两天半，
因此每天运行），以及其每周的共享列表（30 台服务器，每周一 UTC 11:30 之前重新读取；
https://crawlcheck.io/data/xcheck/histor/latest.jsonl ，带日期的各期文件旁附有签名声明）。每天的文件夹按来源保存读取时的
原始文件（`<来源>.input.*`）、比较结果（`<来源>.report.json`、`<来源>.report.md`）和 `SHA256SUMS`。

自己运行核对，只需 Python 3.11 或更高版本，无需安装任何东西：

```bash
python3 scripts/xcheck_digests.py https://crawlcheck.io/data/xcheck/histor/latest.jsonl --out report.json --md report.md
```

退出码 0 表示没有 `disagree`，1 表示至少有一个，2 表示无法读取输入。

首批结果，2026 年 11 月 7 日：共享列表第一期（sha256 `9271b8ac…`），30 台服务器，30 个 `agree`；变更流，16 行带摘要，
15 个 `agree`，1 个 `histor_no_digest`，0 个 `disagree`。

## 方法：逐个工具的指纹

heldfast（https://github.com/rufat325/heldfast）对每个工具分别固定，而不是对整个列表。它的工具摘要
（[LOCK.md](https://github.com/rufat325/heldfast/blob/main/docs/LOCK.md)）是对 `name`、`title`、`description`、
`input_schema`、`annotations`、`output_schema`（为空时省略）和 `icons`（为空时省略）做 RFC 8785 后的 SHA-256。
它的公开数据源 https://github.com/rufat325/heldfast-feed 每台服务器一个文件。托管服务器的文件是
`state/remote__<注册表名称>.json`，包含端点（`url`）、产生该列表的那次读取的时间（`published`）、每个工具的指纹
（`tools`），以及后来一次读取失败时的 `attempted`。HISTOR 用自己保存的内容（包括标题和注解）计算同样的指纹
（`/api/v1/servers/<id>/fingerprints?format=heldfast`），因此按工具逐个比较，双方都无需转换
（`histor/fingerprint_xcheck.py`）。

每次运行读取 `main` 当时指向的提交中的该文件夹，并在报告中记录这个提交。此类文件约有 44,000 个，因此在
`"max_rows": 1000` 下每天比较一份，按文件名的 SHA-256 依上文规则选出：每台服务器大约每 49 天轮到一次。每天的文件夹
保存读取时的原样文件（`state.input.jsonl`）、比较结果（`state.report.json`、`state.report.md`）和 `SHA256SUMS`。

该路由给出 HISTOR 当前的工具集：自 `unchangedSince` 起未变，最后一次读取在 `lastObserved`。工具集不变时标题和注解
也可能变化，因此对指纹不同的服务器会再读一次其记录（`/api/v1/servers/<id>`），取最近一次标题或注解变化的时间。

| 结论 | 含义 |
|---|---|
| `agree` | 双方都计算的每个工具指纹都相同，且列出的工具相同 |
| `disagree` | 不同，尽管 HISTOR 在 heldfast 读取之前和之后都读到了这个工具集（包括标题和注解） |
| `changed_after` | 不同，且 HISTOR 当前的工具集或其标题和注解晚于 heldfast 的读取：服务器在两次读取之间变了 |
| `read_after` | 不同，且 heldfast 的读取晚于 HISTOR 最后一次成功读取：服务器可能在那之后变了 |
| `histor_no_extras` | HISTOR 读取该工具集时尚未保存标题和注解，无法计算指纹 |
| `histor_no_toolset` | HISTOR 列出该服务器但没有它的工具集 |
| `not_listed` | HISTOR 没有列出这个名称和端点 |
| `theirs_no_tools` | heldfast 的文件没有列出工具；保留其 `attempted.why`（例如 HTTP 401） |
| `bad_row` | 缺少字段，或文件无法读取 |

HISTOR 未能保存标题或注解的工具（超出其大小限制）在双方都被排除并列出。

首次发布的结果，2026-11-27（数据源提交 `0b36265b`，第 48/49 份，897 台服务器）：427 `agree`（5,678 个工具），0 `disagree`，57 `changed_after`，37 `read_after`，8 `histor_no_extras`，21 `histor_no_toolset`，10 `not_listed`，337 `theirs_no_tools`（其中 262 个为 HTTP 401）。37 行 `read_after` 中有 33 行的服务器 robots.txt 禁止访问该端点，因此自 2026-11-02 HISTOR 开始遵守 robots.txt（RFC 9309）以来不再读取，而 heldfast 仍在读取。

## 方法：按字段的变更

ScraperWatch 针对一个固定的远程服务器面板，每天发布工具变更日志，以 JSON 路径加新旧值的形式给出。每天，HISTOR 从两个方向核对该日志的最新一天：其日志中的每一项变更逐路径对照 HISTOR 的记录；HISTOR 在其面板上记录到而其日志未列出的每一项变更，
都给出原因（`histor/peer_xcheck.py`，[operations.zh.md](operations.zh.md)）。它读取 HISTOR 的数据库，因此在单独的容器中使用数据库设置运行；其参数（日志和面板地址、robots.txt 代理名、运行时间和
首次运行）写在列表中它的记录里。2026 年 11 月 7 日之前，它每周在数据集导出之后运行一次。
## 见证者

七个见证者为 HISTOR 的检查点联署（c2sp.org/tlog-witness，cosignature/v1）。HISTOR 每 15 分钟把检查点推送给每个见证者，每天 96 次，低于该日志登记的每天 144 次（`qpd`）；回复 429 的见证者会按其 `Retry-After` 指定的时间暂停推送，没有该字段时暂停六小时。
该日志在 witness network 的 staging 列表 `log-list-10qps-4klogs.1` 中（witness-network.org 目前还没有 production 列表）；
其中六个见证者从该列表获取日志，CrawlCheck 是直接配置的。Mullvad、Markovian 和 TrustFabric 自 2026-11-04 起联署，
CrawlCheck 自 2026-11-07 起，GDB Security、Geomys 和 IPng 自 2026-11-19 起。

| 见证者 | 运营方 | vkey |
|---|---|---|
| `witness.stagemole.eu` | Mullvad VPN AB | `witness.stagemole.eu+67f7aea0+BEqSG3yu9YrmcM3BHvQYTxwFj3uSWakQepafafpUqklv` |
| `markovianprotocol.com/witness` | Markovian Protocol | `markovianprotocol.com/witness+41b8827f+BJKLl8rBYM0oUxSaWh9rjTldTprEpYj/SWVIGgacA9XC` |
| `staging.witness.transparency.goog/ring-any-bells` | TrustFabric | `staging.witness.transparency.goog/ring-any-bells+2e1a8dc9+BG5JTpLc3FJtwzgh1Uv+Qelz9qeOH2bfWjS1s0s+y4rL` |
| `crawlcheck.io/witness` | CrawlCheck | `crawlcheck.io/witness+f6b056e2+BCYE6WcaJVekqxEETT9IF/pKvxP7yZM6dLW65YDWpQpE` |
| `witness.gdbsecurity.com` | GDB Security | `witness.gdbsecurity.com+a1398f73+BAbIijGonVIk3ikDac+KKlSm1ELHOzcddhjjB6zB4BNf` |
| `witness.navigli.sunlight.geomys.org` | Geomys | `witness.navigli.sunlight.geomys.org+a3e00fe2+BNy/co4C1Hn1p+INwJrfUlgz7W55dSZReusH/GhUhJ/G` |
| `krabbel.ct.ipng.ch` | IPng Networks GmbH | `krabbel.ct.ipng.ch+4b10dbd8+BO4sLOtnhktlqMCejDx9C5LDd+/xZxbmBb6BP9ZD2Def` |

最新的检查点 https://histor.modelmarket.dev/log/checkpoint 只带日志自己的签名，因为见证者还没有见过这个大小。
见证者已联署的检查点连同他们的签名行在 `/api/v1/log/checkpoint/<大小>` 提供，例如 https://histor.modelmarket.dev/api/v1/log/checkpoint/2836615（日志签名加七个联署）。最新的此类检查点始终位于 https://histor.modelmarket.dev/api/v1/log/checkpoint/cosigned（大小在 `Histor-Tree-Size` 头中）：请以该大小证明条目。HESTIA 代理 `histor.witnessed@v1` 正是为工具集这样做。
每一行都可以用上表中见证者的 vkey 验证。TrustFabric、Geomys 和 IPng 还有 ML-DSA 密钥；HISTOR 只保存 Ed25519 联署。
