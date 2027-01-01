# API

> 🌐 [English](api.md) · [Русский](api.ru.md) · [Español](api.es.md) · [Français](api.fr.md) · **中文**

基础 URL：`https://histor.modelmarket.dev`。除 `POST /api/v1/check`（限速）和运营方路由外，一切都是
公开、无需鉴权且只读的。公开读取接口会发送 `Access-Control-Allow-Origin: *`。OpenAPI：
[`/api/openapi.json`](https://histor.modelmarket.dev/api/openapi.json)。

```mermaid
flowchart LR
    subgraph Read["读取（GET，公开）"]
        S["/api/v1/servers<br/>/api/v1/servers/&lt;id&gt;"]
        C["/api/v1/changes · /feed.xml"]
        L["/api/v1/labels/&lt;id&gt;<br/>/api/v1/labels/&lt;id&gt;/proof"]
        E["/api/v1/toolsets/&lt;sri&gt;<br/>/api/v1/descriptors/&lt;sri&gt;<br/>/api/v1/pattern-sets/&lt;sri&gt;<br/>/api/v1/record-sets/&lt;sri&gt;"]
        G["/api/v1/log/sth · /log/entries<br/>/log/proof/inclusion · /log/proof/consistency"]
        ST["/api/v1/stats · /stats/hosts<br/>/api/v1/badges/&lt;name&gt; · /badge/&lt;id&gt;.svg"]
    end
    subgraph Write["写入"]
        K["POST /api/v1/check<br/>限速"]
        A["POST /api/v1/admin/crawl<br/>x-histor-operator"]
        F["POST /ai-market/v2/invoke<br/>Hub 联邦"]
    end
```

## 服务器

| 方法 | 路径 | 返回 |
|---|---|---|
| GET | `/api/v1/servers?q=&state=&limit=&offset=` | 远程端点和软件包条目，`total` 为分页前的总数；`state` ∈ `all`、`pinned`、`changed`、`flagged`、`unobserved`（未读到工具列表）、`undigested`（已读到列表但没有摘要）；`q` 匹配名称、端点、标题 |
| GET | `/api/v1/servers/<id>` | 单个目标：当前工具集、带匹配区间的 WARDEN 匹配项、标签、折叠后的时间线、变更、30 天内的客户端报告、发布者声明的工具集（`declaredToolSets`） |
| GET | `/badge/<id>.svg` | README 徽章：`pinned ‹date›`、`unchanged Nd`、`changed ‹date›`、`not observed`、`not listed` |

`<id>` 是 `sha256(name + "\n" + endpoint)` 的前 16 个十六进制字符。`endpoint` 是远程 URL 或软件包定位符。

**跨越日志切换（0.14.21）。** HISTOR 的日志于 2026 年 12 月 20 日迁至 `logs.modelmarket.dev/log/v2`；原日志已冻结，仍可在 `/log/` 下读取。两个日志中的服务器 id 相同。服务器列表和详情、`/check` 的 `observed` 以及子注册表的 `observed` 块中的 `firstPinned`、`unchangedSince` 和 `changes` 涵盖两个日志：`firstPinned` 是任一日志中最早的固定时间；如果 v2 首次读到的工具集与原日志最后记录的相同且此后没有记录变更，`unchangedSince` 会追溯到原日志；`changes` 加上原日志的变更数（若工具集在切换期间变化，再加一）。`thisLog` 给出 v2 自身的值，详情中的 `predecessor` 给出原日志的值（`firstPinned`、`unchangedSince`、`toolSetDigest`、`toolCount`、`changes`、`lastObserved`），旁边的 `record` 链接到原日志中该服务器的记录及其时间线和变更。标签、证明、变更编号和快照仍各属其日志。原日志的值取自其 2026 年 12 月 20 日签名的最终快照（https://histor.modelmarket.dev/datasets/2026-12-20/）。

在详情中，自 0.14.22 起，原日志的 `timeline` 和 `changes` 行排在 v2 的行之后，并带有 `log`（其所属日志的 origin）；v2 自身的行保持不变（没有 `log` 的行属于 v2）（时间线最多 100 行，变更最多 20 条），因此详情包含服务器的完整历史；使用早于 v2 首次读取的 `?at=` 时，也会以同样方式包含原日志在该时刻前后的时间线。`predecessor.included` 表示这些行是否已包含（`false`：当时无法读取原日志）。

**只有原日志记录过的服务器（0.14.36）。** v2 只收录切换之后注册表列出的服务器，因此在 2026 年 12 月 20 日之前已从注册表移除的服务器不在它的任何表中。此类服务器的详情和页面（`/s/{id}`）改由原日志提供，而不再返回 404：返回原日志保存的完整详情，详情本身以及 `timeline`、`changes`、`labels` 和 `extrasChanges` 的每一行都带有 `log`（原日志的 origin），`server.thisLog` 和 `server.badgeText` 为 null，`predecessor.included` 为 true。标签和证明属于原日志：请在 `predecessor.record` 的基础地址下读取（`/log/api/v1/labels/{id}`）。`?at=` 返回原日志对该时刻的回答，标记方式相同；`?event=` 指定详情中的某一条变更。对此类服务器，订阅源、`/check?sample=`、徽章、`/card`、`/cost`、`/fingerprints` 和 `?approval_relaxing` 仍返回 404。原日志暂时无法读取时返回 503 并带 `Retry-After`；两个日志都不认识该 id 时返回 404。

服务器详情中的 `server.toolExtrasDigestScheme` 取值为 `legacy`（按键排序的 JSON）或 `rfc8785`，表示计算 `server.toolExtrasDigest` 时采用的编码方式。两种方案都使用受存储限制的 `toolExtras`。没有摘要，或无法根据已保存的数据验证编码方式时，该字段为 `null`。如果两种方案都能重现该摘要，API 会返回日志当前使用的方案。`oversized` 和 `omitted` 列出因大小限制而跳过的工具。因此，相同的 `extras` 摘要可能掩盖注解变更，无法据此验证先前的批准。MTL/1 标签和 `/check` 覆盖的是合约摘要。

`extrasChanges` 列出该主体最近 20 次变化，最新的在前。`summary.tools` 以 `[之前, 之后]` 给出每个变化的注解（`null` 表示不存在）。`summary.escalations` 列出不再声明 `readOnlyHint: true` 或开始声明 `destructiveHint: true` 的工具：按这些提示询问的客户端现在会询问得更多。`summary.relaxations` 列出服务器此前已列出、现在开始声明 `readOnlyHint: true` 或 `destructiveHint: false` 的工具（缺省即视为非只读且具破坏性）：按这些提示跳过确认的客户端将不再询问，因此这些才是需要告警的变化。新工具不会出现在任何一个列表中。提示只是服务器的说法，不能证明调用实际做什么。`relaxations` 自 HISTOR 0.12.0（2026-11-23）起提供；更早的变化已于同日根据保存的主体补上。`approval_relaxing=true` 过滤器（docs/watch.md）范围更窄：只显示显式翻转，即 `readOnlyHint` 从 `false` 变为 `true`、`destructiveHint` 从 `true` 变为 `false`；已列出工具上新出现的提示会出现在 `relaxations` 中，但不在过滤器中。

对于软件包，`timeline` 的每一行都带有 `packageVersion`，即该次观测运行的版本（`serverVersion` 是服务器在 `initialize` 中报告的版本，往往不是软件包版本）；两个版本即使提供同一份列表，也是两行。自 2026-10-26 起记录；更早的行为 `null`。`launch` 说明该次运行如何启动：`observer`、`image`、`entry`、`network`（`no route out`），以及 HISTOR 提供配置时的 `supplied`：环境变量名（从不包含值）、参数和 pins。同一版本在不同启动参数下或有网络时，可能列出不同的工具。

`/fingerprints` 让客户端以自己的格式比较它收到的定义与 HISTOR 观察到的定义。使用 Vercel AI SDK：`detectToolDrift(await fingerprintTools(await mcpClient.tools()), (await (await fetch(url)).json()).fingerprints)`；出现在 `changed` 或 `added` 中的工具与公开观察不同。各格式覆盖的成员不同（Vercel 的不含 `outputSchema` 和注解提示），而且服务器可能向另一个客户端提供不同的定义：协议版本、启动环境或配置不同时都会如此。`lastObserved` 表示 HISTOR 最后一次看到该集合的时间。

## 变更

| 方法 | 路径 | 返回 |
|---|---|---|
| GET | `/api/v1/changes?limit=&before=` | 最新的在前；每条含 `summary.added`、`summary.removed`、`summary.modified[].fields`（描述按词比较差异，schema 按 JSON 路径比较差异） |
| GET | `/api/v1/changes/<id>` | 单条变更 |
| GET | `/api/v1/changes/<id>/cost` | 该变更对工具列表 token 成本的影响：前后各项合计（`sent`，拆分为 `names`、`descriptions`、`inputSchemas` 和 `structure`；另列 `outputSchemas` 和 `listed`），新增和移除的工具，以及每个计数有变化的工具（描述、输入 schema 以及该 schema 的每个顶层属性分开列出） |
| GET | `/api/v1/servers/<id>/cost?limit=` | 当前列表按工具的成本，以及最近几次变更（最多 50 次）的合计 |
| GET | `/api/v1/servers/<id>/fingerprints?format=` | 以其他格式给出当前工具集中每个工具的指纹：`vercel-ai`（Vercel AI SDK 的 `fingerprintTools`，默认）、`heldfast`（heldfast 锁文件摘要）或 `agentavow-v1`（`agentavow.mcp-tool-definition.v1`）；额外成员超出存储上限的工具列在 `incomplete` 中，不给指纹 |
| GET | `/api/v1/cost/toolsets/<digest>` | 一个已存储工具集的成本 |
| GET | `/feed.xml` | 最近 50 条变更的 Atom 订阅源；`?watch=<id>,<id>,…`（最多 100 个目标 id，即 `/check` 和服务器页面给出的 id）只保留这些服务器和软件包——可在任意订阅阅读器中订阅 |

计数方法同 [tool-list-cost.zh.md](tool-list-cost.zh.md)（`o200k_base`）。未安装 `cost` extra 的部署对这三个路径返回 503。

对于软件包，变更还带有 `from_package_version` 和 `to_package_version`（在 `/cost` 中为 `fromPackageVersion` 和 `toPackageVersion`）：最后一个提供旧列表的版本，以及提供新列表的版本。远程服务器两者均为 `null`；旧列表最后一次提供早于 2026-10-26 时，`from_package_version` 为 `null`。

软件包的变更还带有 `libraries`：两次安装解析到不同版本的 SDK 和模式库（`mcp`、`fastmcp`、`pydantic`、`@modelcontextprotocol/sdk`、`zod` 等），以 `{name, from, to}` 列表给出。每次安装都会重新解析这些库，所以软件包版本不变时列表也可能变化。`[]` 表示两次运行都报告了各自的库且没有差异；`null` 表示至少一次运行没有报告（远程服务器，或 HISTOR 0.14.35 之前的运行）。每次运行自己的版本在其 `launch.libraries` 中。

每个变更（远程服务器或软件包）还带有 `from_server_version` 和 `to_server_version`（在 `/cost` 中为 `fromServerVersion` 和 `toServerVersion`）：服务器在提供旧列表的最后一次观测和看到新列表的那次观测中自报的版本（`serverInfo`）；以及 `from_registry_version` 和 `to_registry_version`（`fromRegistryVersion`、`toRegistryVersion`）：MCP 注册表在这两次观测时为该条目列出的版本。两组值都相同时，说明列表在版本未变的情况下发生了变化，以版本为键的记录看不到这种变化。所有变更都填有服务器版本（服务器未报告时为 `null`）；注册表版本自 2026-10-28 起记录，此前以及精选条目为 `null`。`timeline` 的每一行也带有 `registryVersion`，服务器或注册表版本变化时另起一行。

## 标签与证据

| 方法 | 路径 | 返回 |
|---|---|---|
| GET | `/api/v1/labels/<id>` | 签名标签，`application/vc`，不可变 |
| GET | `/api/v1/labels/<id>/proof?tree_size=` | 叶子索引、签名树头（STH）以及包含证明 |
| GET | `/api/v1/toolsets/<sri>` · `/descriptors/<sri>` · `/pattern-sets/<sri>` · `/record-sets/<sri>` | 内容寻址的证据，不可变 |
| GET | `/api/v1/issuer` | 日志的 `did:key`、原始公钥、当前模式集与记录集的摘要、WARDEN 软件包 |

## 日志

| 方法 | 路径 | 返回 |
|---|---|---|
| GET | `/api/v1/log/sth` | 最新的签名树头 |
| GET | `/api/v1/log/sth/<size>` | 在该大小时签发的树头 |
| GET | `/api/v1/log/checkpoint/cosigned` | 见证者共同签名过的最大树头，以检查点形式返回并附全部联署行；大小也在 `Histor-Tree-Size` 头中，见证者数量在 `Histor-Witnesses` 中（自 2026-11-20 起） |
| GET | `/api/v1/log/entries?start=&end=` | 按顺序排列的叶子（每次调用 ≤ 1000 条） |
| GET | `/api/v1/log/proof/inclusion?leaf_index=&tree_size=` | RFC 9162 包含证明，十六进制 |
| GET | `/api/v1/log/proof/consistency?first=&second=` | RFC 9162 一致性证明，十六进制 |

## 收据日志

第二个彼此独立的日志：市场工作收据（AWR/2）的锚点，由签发收据的中心节点提交。一个锚点只携带四项事实——收据的摘要、签发方的 `did:key`、签发时间，以及签发方对这些事实的签名——绝不包含收据本身。它的树头是 `histor.receipts-sth/v1`，与标签日志使用同一把密钥签名，但覆盖的是另一棵树。

| 方法 | 路径 | 返回 |
|---|---|---|
| POST | `/api/v1/receipts/anchors` | `{"anchors": [...]}`（1–100 个）→ 每个锚点一个结果：`logged`、`duplicate` 或附带原因的 `refused` |
| GET | `/api/v1/receipts/sth` | 收据日志最新的已签名树头 |
| GET | `/api/v1/receipts/sth/<size>` | 在该大小时签名的树头 |
| GET | `/api/v1/receipts/proof?digest=&tree_size=` | 锚点、其叶子索引，以及相对某个已签名树头的 RFC 9162 包含证明 |
| GET | `/api/v1/receipts/proof/consistency?first=&second=` | RFC 9162 一致性证明，十六进制 |

只接受 `HISTOR_RECEIPT_ISSUERS` 中列出的签发方（以逗号分隔的 `did:key`；为空即关闭，这是默认值）提交，且必须带有签发方本人对 `type`、`issuer`、`receiptDigest` 和 `issuedAt` 的 RFC 8785 字节所做的 Ed25519 签名。`issuedAt` 最多可滞后 30 天（故障后的积压），最多只能超前 5 分钟。

## /check

```http
POST /api/v1/check
Content-Type: application/json

{
  "endpoint": "https://example.com/mcp",      // or "name": "io.github.org/server"
  // a stdio server instead: "package": "npm:@scope/name" or "pypi:name"
  "tools": [ … ],                             // the tools array you received, or:
  "toolSetDigest": "sha256-…",                // its MTL/1 digest
  "contribute": true                          // optional: add (endpoint, digest, day) to a count
}
```

```json
{
  "type": "histor.check/v1",
  "checkedAt": "2026-09-23T10:02:11Z",
  "issuer": "did:key:z6Mk…",
  "query": { "endpoint": "…", "toolSetDigest": "sha256-…" },
  "target": { "id": "9c7f2af79fa057b2", "page": "…/s/9c7f2af79fa057b2", "badge": "…", "lastStatus": "ok", "toolCount": 7 },
  "observed": { "toolSetDigest": "sha256-…", "toolCount": 7, "unchangedSince": "…", "observations": 12, "changes": 0 },
  "match": "same",
  "note": "The tool definitions you sent are the set HISTOR currently observes at this endpoint.",
  "patternScan": { "status": "scanned", "block": 0, "advise": 1, "matches": [ … ] },
  "log": { "treeSize": 21480, "rootHash": "…", "timestamp": "…" },
  "signature": { "alg": "Ed25519", "verificationMethod": "…", "value": "…" }
}
```

`match` 取值为 `same`、`different`、`previously-observed`（附 `seenBefore`）、
`same-other-revision`、`not-observed`、`not-listed`、`no-digest`、`undigestible` 之一。
`same-other-revision`：该服务器既应答 MCP 2026-07-28，也应答 `initialize` 握手，并在两者中列出不同的
定义；您发送的工具集是服务器在握手之后提供给 HISTOR 的那一份。日志中保存的是 2026-07-28 的读取
（`observed`）；握手之后的读取保存在日志之外，只要两份列表不同，就会出现在 `otherRevision`
（`protocolVersion`、`toolSetDigest`、`toolCount`、`readAt`、`besideToolSetDigest`）中。应答像树头一样签名（`type` 为 `histor.check/v1`）。如果该工具集从未
被扫描过，而您的地址仍有扫描预算，WARDEN 边车会当场扫描它。限制：每个地址每分钟 120 次检查、每小时
20 次新扫描；超过 2 MiB 的请求体会被拒绝。使用 `contribute` 时，除了该摘要当天的计数之外，不存储
任何内容。

缺少 `endpoint` 时，`url` 字段按 `endpoint` 读取。同样的查询也接受 GET，方便链接和单行客户端使用：
`GET /api/v1/check?endpoint=https://example.com/mcp`（或 `url=`、`package=`、`name=`，另可加
`toolSetDigest=`）。工具列表放不进 URL，因此 GET 只比较摘要，或报告 HISTOR 观察到的内容。GET 不写入
任何内容（不计入贡献，也不计入未列出主机），与上述限制共用额度，并带有 `Cache-Control: no-store`。
未指明服务器的浏览器会被重定向到 `/check` 表单；其他客户端收到 400，并说明应发送什么。

对于 stdio 服务器（由你的客户端启动的 npm 或 PyPI 软件包），用 `package`——`npm:<名称>` 或 `pypi:<名称>`——代替 `endpoint`；PyPI 名称会替你规范化。`target.packageVersion` 是 HISTOR 在其[软件包沙箱](operations.zh.md#软件包沙箱)中最近观察到的版本。`observed.pins`（`["mcp<2"]`）表示该软件包在全新安装后无法启动，因为它是为 MCP SDK 第 1 版编写的，HISTOR 使用旧版本读取了它的工具；该读取保存在日志旁边而不在日志中，因此没有 `firstPinned`、`unchangedSince` 和 `changes`，`lastStatus` 仍为 `exited`。软件包名称永远不会被计为未知主机。 对软件包还有两项应答。`packageLookalike`（`of`、`weekly`、`how`、`ownWeekly`）：对任何被询问的软件包（无论是否已收录），当某个热门软件包的下载量至少高出 100 倍时，指出此名称模仿的那个热门软件包——相差一个字符、在另一个 scope 下同名，或仅分隔符不同；`mcp-server` 这类通用名称不属于任何人。`target.packageSignals` 是注册表对 HISTOR 所观察版本的说明：`provenance`（经证明的 CI 构建）、`publisher`（从不包含邮箱）、`installScripts`，以及 `flags`——相对上一个观察到的版本发生了什么变化：`provenance-lost`、`publisher-changed`、`install-scripts-added`、`new-dependencies`，这些是发布令牌被盗的典型迹象。

当你发送的工具集是服务器发布者声明的工具集时（见下一节），会出现 `declared`：`toolSetDigest`、`toolCount`、`when`（发布者的条件，用其原话）、`source`——`registry` 表示在注册表条目本身中，`url` 表示在条目指向的声明文件中（此时还有 `url`）——、`registryVersion`、`firstDeclared`、`lastDeclared`。`match` 仍然表示 HISTOR 观测到的情况：HISTOR 从未见过的已声明工具集仍为 `different`，HISTOR 完全没有工具集时为 `not-observed`，说明中会补充发布者声明了它以及在哪里声明。

## 声明工具集（发布者）

同一个服务器在不同机器上可能列出不同的工具。启动器把 stdio 交给安装在旁边的程序，而在缺少该程序的地方（例如 HISTOR 的沙箱），只列出一个“请安装我”的工具；真实的密钥可能解锁占位符无法解锁的工具。HISTOR 记录它观测到的内容。知道其他工具集的发布者，用 MTL/1 摘要在发布到官方 MCP 注册表的 `server.json` 中列出它们，放在注册表为下游注册表保留的字段里：

```json
"_meta": {
  "io.modelcontextprotocol.registry/publisher-provided": {
    "dev.modelmarket.histor/tool-sets": {
      "mtl": "1",
      "sets": [
        { "digest": "sha256-…", "count": 23, "when": "the runner is installed" }
      ],
      "url": "https://example.com/.well-known/mcp-tool-sets.json"
    }
  }
}
```

`sets`、`url` 或两者都写。

- `sets`：最多 8 个（注册表在这里保存约 4 KB）。每个包含 `digest`（必填：`tools/list` 结果的 MTL/1 摘要）、`count`（可选：工具数量，用于显示）和 `when`（可选，最多 200 个字符：用你自己的话写的条件，按你的原话显示；控制字符和不可见字符会被去掉）。
- `url`：放在你自己域名上的声明文件，用于不发布新注册表条目也会变化的工具集——与软件包分开发布的运行器、每个操作系统各一个。文件是同样的对象 `{"mtl": "1", "sets": [...]}`，最多 64 个工具集。HISTOR 在每次爬取时读取它，并在两次爬取之间每小时读取一次，因此随运行器发布而新增的工具集在一小时内就会被知道。显式的 `"sets": []` 会撤回该文件列出的全部工具集。

**文件可以放在哪里。** 注册表为该服务器命名空间验证过的域名或其子域名：`ai.example/server` → `example.com`、`docs.example.com`。对于 `io.github.<user>/…`：`<user>.github.io`，或 `raw.githubusercontent.com`、`gist.githubusercontent.com` 上 `/<user>/` 之下。默认端口的 https，不跟随重定向，最多 64 KiB，只允许公网地址。放在其他任何地方的 `url` 都会被跳过：别人无法通过文件替发布者发言。

**如何编写。** WARDEN 0.16 在能拿到该工具集的机器上完成：

```bash
npx -y @aimarket/warden declare --when "runner 1.4, macOS" --out mcp-tool-sets.json -- npx -y @example/launcher
```

会像客户端一样启动服务器，计算其 `tools/list` 的摘要，并把该工具集加入文件（文件不存在时创建；保留其他工具集，相同摘要则替换）。在每个操作系统和每个运行器版本上运行它，然后发布文件。`--server-json --link URL` 打印上面用于注册表条目的块；`--check URL --name SERVER` 按 HISTOR 的方式读取已发布的文件，并说明 HISTOR 会从中采用什么。使用较早版本的 WARDEN 时，`npx -y @aimarket/warden scan --json` 会把摘要打印为 `mtlDigest`。

**HISTOR 如何处理。** 它按服务器在注册表中的最新条目，把声明应用于该服务器的每个端点和软件包，并保存读到每个工具集的第一天和最后一天；不再列出的工具集会被标记为已撤回，而不是删除。无法读取的文件会保留其声明，直到下一次成功读取——读取失败不算撤回——服务器页面会显示文件最近一次读取的时间以及读取失败的原因。当条目不再指向文件时，只由文件声明的内容会被撤回。两处都列出的摘要按注册表条目计。违反规则的内容会被跳过，爬取会说明原因（`/api/v1/stats` 中的 `lastRun.declaredToolSets.ignored`，以及无法读取的文件对应的 `unread`）。

声明是发布者的说法：注册表担保它来自控制该服务器命名空间的人，而文件绑定在同一个域名或账号上。HISTOR 从不把它算作观测，不为其签发标签，也看不到其背后的工具。WARDEN 把已声明的工具集报告为 `HISTOR_DECLARED_TOOLSET`（low；当 HISTOR 没有自己的工具集时为 info），而不是 `HISTOR_UNSEEN_TOOLSET`，说明声明在哪里，并且仍对这些工具执行它自己的全部检查。

## 统计与实时徽章

| 路径 | 返回 |
|---|---|
| `/api/v1/stats` | 最近一次抓取（注册表规模、各端点如何应答、哪些未连接、签发了多少标签）、当前计数、最近 24 小时 / 7 天 / 30 天的变更、日志大小、7 天内的客户端报告；`lastRun.declaredToolSets`：声明了工具集的服务器，以及被跳过的条目及原因 |
| `/api/v1/stats/hosts?limit=` | 在已连接的端点中，按主机统计的端点数 |
| `/api/v1/stats/robots` | 因 robots.txt 禁止（或无响应）而 HISTOR 不读取的远程服务器，以及造成这种情况的规则，并给出每条规则涉及的服务器数和站点数 |
| `/api/v1/stats/robots/servers?offset=&limit=` | 这些服务器本身：id、名称、端点、状态、规则及其分组、HISTOR 的说明；其他观察者对每个服务器的读取在 `/datasets/peers/unread/<id>.json` |
| `/api/v1/badges/log` · `pinned` · `changes` · `sth` | 供 README 徽章使用的 [shields.io endpoint](https://shields.io/badges/endpoint-badge) JSON |
| `/health` | 存活状态、存储后端、树大小、是否正在抓取、上次抓取的错误 |

- `lastRun.registryServers` 统计最近一次完成的抓取中，官方注册表里不同服务器名称的数量。
- `lastRun.registryEndpoints` 统计同一次抓取中该注册表的远程端点条目数。
- `targets.listed` 统计当前索引中来自各来源的所有条目，包括远程端点和软件包。它等于同一时刻无筛选条件的 `/api/v1/servers` 返回的 `total`。
- `targets.pinned` 统计当前索引中已固定工具集的条目。

## 已签名的恶意包列表（离线）

`/datasets/malware/warden-malware-list.gz` 收录两个公开来源记录为恶意的 npm 和 PyPI 包，每小时重新生成，文件头用日志密钥签名（`warden.malware-list/v1`）。客户端下载整个文件，在自己的机器上查找包名，因此 HISTOR 不会知道它运行哪些包。

```mermaid
%%{init: {"flowchart": {"wrappingWidth": 340}}}%%
flowchart TD
  A["OpenSSF malicious-packages<br/>npm 和 PyPI 记录"] --> J["每小时：只保留名称、<br/>版本和编号"]
  B["Datadog 数据集<br/>OpenSSF 没有的部分"] --> J
  J --> G["一个 gzip 文件，用日志密钥签名"]
  G --> W["WARDEN 0.45.0 及以后版本，<br/>最多每 6 小时一次"]
  G --> Y["你自己的脚本"]
  W --> R["在客户端的机器上<br/>查找软件包"]
  Y --> R
```

```bash
curl -sO https://histor.modelmarket.dev/datasets/malware/warden-malware-list.gz
gunzip -c warden-malware-list.gz | awk -F'\t' '$1 == "pypi" && $2 == "zotero-mcp-server"'
```

- 第一行是 JSON 文件头：日期、包的数量、每个来源的提交和日期，以及该行之后全部内容的大小和 SHA-256。Ed25519 签名覆盖 RFC 8785 形式的文件头；密钥在 `/api/v1/issuer`。同目录的 `warden-malware-list.json` 只包含文件头。
- 其余各行以制表符分隔：生态系统、包名、来源（`ossf` 或 `datadog`）、版本、版本范围、编号。`*` 表示所有版本，`-` 表示空字段。
- HISTOR 不添加自己的判断。签名只说明两个来源在文件头所列提交时的内容。WARDEN 拦截 `ossf` 匹配，对 `datadog` 匹配只作提示（WARDEN 0.45 会跳过这些行）。
- 不在列表中的包并不因此就是安全的。

页面、格式与局限：<https://histor.modelmarket.dev/datasets/malware/>。

## 联邦（AIMarket Hub）

HISTOR 是一个 AIMarket peer：`/.well-known/ai-market.json`（整体签名）、`/ai-market/v2/manifest`
（按 Hub 的 manifest 规范化形式签名），以及提供四项免费能力的 `POST /ai-market/v2/invoke`：

| 能力 | 输入 | 结果 |
|---|---|---|
| `histor.check@v1` | `/check` 的请求体 | 签名的 `/check` 应答 |
| `histor.server@v1` | `{"endpoint": …}` 或 `{"name": …}` | 最多 10 个匹配的端点 |
| `histor.changes_by_date@v1` | `{"endpoint":"https://dietitians.fyi/mcp","since":"2026-12-01","until":"2026-12-22"}` | [变化、回退及观测空白](changes-by-date.md) · `POST /api/v1/changes-by-date` |
| `histor.changes_by_date@v1` · 0.14.42 | `{"endpoint":"https://api.xdata.kr/mcp","since":"2026-12-05","until":"2026-12-09","tool":"naver_searchad__adgroups__update","argument":"fields","operation":"type-changed","fromType":"string","toType":"array"}` | [按输入参数、操作和类型变化方向查询。](changes-by-date.md#find-a-change-to-an-input-argument) |
| `histor.changes@v1` | `{"limit": 1–100}` | 最新的变更 |

每个回复都附带一份互操作收据，Hub 用 `.well-known` 中的密钥验证它；在 `HISTOR_PQC=1` 时为
Ed25519 + ML-DSA-65 混合签名。

## 运营方

带上 `x-histor-operator: $HISTOR_OPERATOR_TOKEN` 调用 `POST /api/v1/admin/crawl`，会立即启动一次
抓取（202）；如果已有抓取在运行，则返回 409。未配置令牌时，该路由返回 503。

`GET /api/v1/admin/unlisted?days=7&limit=100`（同样的请求头）列出向 `/check` 询问过、但 HISTOR 尚未收录的主机，按询问次数从多到少：`host`、`queries`、`days`、`first_day`、`last_day`。只统计具有公共 DNS 名称的 https 端点的主机名——从不记录路径或参数、调用方地址或任何工具——每个地址、主机每天最多计一次；超过 90 天的记录会被删除。HISTOR 自己的名单（`histor/curated.json`）就是这样按人们真正使用的服务器扩充的。
