# 谁在与 HISTOR 核对

[English](who-checks.md) · [Русский](who-checks.ru.md) · [Español](who-checks.es.md) · [Français](who-checks.fr.md) · [中文](who-checks.zh.md)

一份记录的价值，取决于核对它的人能从中发现什么。本页列出与 HISTOR 核对自身数据、为其日志联署、实现其摘要或在工作中提到它的外部各方。每一行都链接到对方自己的发布，便于在原处阅读该说法。列入本页并不代表对方对 HISTOR 的看法。更新于 2026-12-09。

## 每天与 HISTOR 核对读取结果的观察者

每位观察者都独立读取 MCP 注册表中的服务器。HISTOR 每天比较两份记录，并在 https://histor.modelmarket.dev/datasets/peers/ 发布每次核对（包括分歧）（[方法](cross-check.zh.md)）。

| 观察者 | 发布内容 | 核对起始日期 |
|---|---|---|
| [CrawlCheck](https://crawlcheck.io/spec/mcp-lockfile) | 工具集摘要（其 `jcs_v1` 即 MTL/1 摘要） | 2026-11-07 |
| [ScraperWatch](https://scraperwatch.com/mcp-changes/) | 工具定义的逐字段变化 | 2026-11-01 |
| [MCP Transparency Log](https://github.com/yassinht/mcp-transparency-log) | 注册表远程服务器的工具集摘要 | 2026-11-27 |
| [heldfast](https://github.com/rufat325/heldfast-feed) | 逐个工具的指纹 | 2026-11-27 |
| [mcpwatch](https://www.mcpwatch.io) | 用参考实现计算的工具集摘要（[主动申请加入](https://github.com/alexar76/histor/issues/15)） | 2026-12-09 |

当某个服务器的 robots.txt 不允许 HISTOR 读取时，其他观察者的读取就是仅有的读取。服务器页面会把它们标为对方的读取而非 HISTOR 的，`/api/v1/stats/robots` 统计这类服务器。

## 为 HISTOR 日志联署的见证者

HISTOR 把日志的每个新检查点发送给外部见证者（C2SP tlog-witness）。见证者只为延续其已持有检查点的新检查点联署，因此改写历史的日志会被拒绝。2026 年 12 月 8 日确实发生了这种情况，它们拒绝了（记录：aicom 仓库中的 `artifacts/histor-host-move-2026-12-08`）。最新的已联署检查点：https://histor.modelmarket.dev/api/v1/log/checkpoint/cosigned

| 见证者 | |
|---|---|
| witness.stagemole.eu | 联署 |
| markovianprotocol.com/witness | 联署 |
| staging.witness.transparency.goog/ring-any-bells（Google，测试环境） | 联署，两把密钥 |
| crawlcheck.io/witness | 联署 |
| witness.navigli.sunlight.geomys.org | 联署 |
| krabbel.ct.ipng.ch | 联署 |
| witness.gdbsecurity.com | 自 2026-12-08 起暂停联署：它持有 HISTOR 当天放弃的那段历史的检查点 |

HISTOR 也每天核对另一份日志：Canari 的日志（https://histor.modelmarket.dev/peer-logs/canari/）。

## 摘要的实现

工具集摘要（[mcp-tool-set-digest/1](https://github.com/alexar76/mcp-tool-set-digest)，在 HISTOR 的标签中称为 MTL/1）就是上述各方比较的值。

- bcrypto0 的独立 Node 实现在所有测试向量上一致（[实现报告](https://github.com/alexar76/mcp-tool-set-digest/issues/1)）。
- mcpwatch 使用参考实现，并在其 CI 中运行全部 93 个向量（[histor#15](https://github.com/alexar76/histor/issues/15)）。
- CrawlCheck 的 lockfile 以 `jcs_v1.tools_sha256` 保存同一个值；2026-11-07 用其测试向量和六个工具集核对过（[cross-check.zh.md](cross-check.zh.md)）。
- WARDEN 的 lock 文件以 `mtlDigest` 保存它；2026 年 12 月 2 日和 9 日，对双方都读到的每个服务器，它与 CrawlCheck 的 lock 一致。

## 提到 HISTOR 或其摘要的规范和提案

- **AMEP**，MCP 绑定第 4.1 节：解释所依据的定义以其 mcp-tool-set-digest/1 逐工具摘要命名，HISTOR 的标签按 ID 引用（[stafordtituss/amep#109](https://github.com/stafordtituss/amep/pull/109)，2026-12-07 合并）。AMEP 的证据页面列出了 HISTOR 和 WARDEN（[amep#131](https://github.com/stafordtituss/amep/pull/131)）。
- **AAIF 安全与隐私工作组**，最佳实践指南：一个根据 HISTOR 记录整理的实例——工具仍在写入，而 `readOnlyHint` 已经改变（[aaif/wg-security-and-privacy#58](https://github.com/aaif/wg-security-and-privacy/pull/58)，未合并）。
- **A2A**，扩展提案“Delegated Authority Evidence”：在已能输出其所读证据的实现中列出了 WARDEN 的调用记录（[a2aproject/A2A#2585](https://github.com/a2aproject/A2A/issues/2585)，未关闭）。
- **OWASP Agentic-Evidence**：ADR-0016 为描述符摘要引入命名的配置（2026-12-06 以 Proposed 状态合并）；讨论中把 MTL/1 列为外部配置之一（[OWASP/Agentic-Evidence#4](https://github.com/OWASP/Agentic-Evidence/issues/4)）。

## 向 HISTOR 查询的工具

- minia2a.uk 的 “MCP tool check” 把工具列表发送到 HISTOR 的 `/api/v1/check` 并显示结果。
- 服务器的 README 可以放 HISTOR 的徽章；Homo Universalis 的 `viveka-oracle` 就这样做了，展示 README 的目录也随之带上了徽章。

## 如何加入

发布 MTL/1 摘要的观察者只需在 HISTOR 的列表中加一条记录（[cross-check.zh.md](cross-check.zh.md)，“添加观察者”）；请在 https://github.com/alexar76/histor 开一个 issue。需要 HISTOR 检查点的见证者运营方，或提到了 HISTOR 却不在本页的项目，也是如此。
