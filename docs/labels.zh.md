# 标签说明什么——以及不说明什么

> 🌐 [English](labels.md) · [Русский](labels.ru.md) · [Español](labels.es.md) · [Français](labels.fr.md) · **中文**

HISTOR 签发的每个标签都是 [MTL/1](https://github.com/alexar76/aicom/blob/main/awr/adoption/mcp-trust-label/PROFILE.md)
标签：一份独立的 AWR/2 `VerificationVerdict`，由日志的 `did:key` 签名，任何 AWR/2 验证方都可以离线
验证。据我们所知，HISTOR 是第一个针对真实服务器签发该一致性档次（profile）标签的签发方。

## 主体

数字遮蔽／空白审核视图不替代按原文字面规范化的 MTL digest。数字编辑不一定只是格式变化：调用价格可变化而 schema 不变。应区分描述、schema、工具组成、可重叠标志及缺失证据：[测量边界](measurement-limits.zh.md)。

标签所针对的是这一对：**（服务器身份，公布的工具集）**——不是代码，不是软件包，也不是发布者。主体是
一个 MCP 服务器描述符（MCP Server Descriptor）：

```json
{
  "mtl": "1",
  "server": { "name": "io.example/weather", "registry": "urn:awr:mtl:1:registry:registry.modelcontextprotocol.io" },
  "toolSet": { "count": 2, "names": ["get_weather", "list_cities"], "digestSRI": "sha256-…" },
  "artifact": { "transport": "streamable-http", "endpoint": "https://example.com/mcp" }
}
```

描述符不含时间，在 HISTOR 中也不含版本：未变更的服务器每天都产生相同的主体摘要，因此检测变更就是比较
两个摘要。（注册表中的版本号升级如果工具完全相同，就不能被读作“定义已变更”。）

```mermaid
flowchart LR
    T["tools/list 结果<br/>（每一页）"] --> N["逐个归约工具<br/>name · description ·<br/>inputSchema · outputSchema?"]
    N --> O["按 UTF-16 码元排序<br/>（不按区域设置，不按码点）"]
    O --> J["RFC 8785 规范化 JSON"]
    J --> H["SHA-256 → 工具集摘要"]
    H --> D["描述符"]
    D --> J2["RFC 8785"] --> H2["SHA-256 → 主体摘要<br/>= verifiedWork.digestSRI"]
```

数字按 IEEE 754 双精度读取，并按 RFC 8785 的规定写出，也就是 `JSON.stringify` 的写法：`0.5`、`1e+21`、
`5.0` 写作 `5`。在 MTL/1.1（2026 年 10 月 31 日）之前，schema 中任何位置出现小数的工具集都没有摘要
（`MTL-NUM-001`），空集和名称重复的集合也没有；当天 HISTOR 已读取的服务器中有 5,159 个处于这种状态，
其中 4,941 个是因为小数。现在只有缺少名称的条目（`MTL-SUBJ-001`）或没有双精度值的数字（`1e400`，
`MTL-NUM-001`）会让工具集没有摘要；只含整数的工具集得到与以前相同的字节和摘要。首次获得摘要的工具集
不算一次变更。自 2026 年 11 月 22 日起还有第三种情况：嵌套超过 512 层的模式（以工具数组为第 1 层，
`mcp-tool-set-digest/1` 第 12 节；`MTL-SUBJ-005`）；在此之前，HISTOR 会把嵌套超过 128 层的任何应答当作协议错误拒绝。

## 四种方法

| 方法 | 签发时机 | `pass` | `fail` | `inconclusive` |
|---|---|---|---|---|
| `tool-set-observation` | 目标首次呈现某个工具集时 | 工具集已翻完所有分页、已计算摘要 | **从不** | 缺少名称的条目；没有双精度值的数字 |
| `tool-def-pattern-scan` | 每次有新观测时，以及 WARDEN 模式集变更时再次签发 | 没有匹配任何模式 | **从不** | 一项或多项匹配，每项列出其级别 |
| `tool-set-continuity` | 已有前一个标签后，每次抓取时（间隔 ≥ 20 小时） | 主体摘要与前一个标签相同 | 两个摘要不同 | 某一方没有摘要；当前观测失败 |
| `name-threat-match` | 每次有新观测时 | 名称和端点不在任何记录上 | **从不** | 匹配到一条记录（这是命名上的信号，不是关于代码的证据） |

`fail` 只存在于连续性方法中，因为它是关于两个已承诺摘要的机械陈述。模式匹配无法认定某个定义有问题
——随包发布的模式集甚至会标记一个合理地接收 `api_key` 的工具——因此诚实的非 `pass` 结果是
`inconclusive`，并且每项匹配都带有其 WARDEN 级别：`block` 规则在 WARDEN 中可以拒绝连接，`advise`
规则从不会。标签**不含评分**：唯一能得到的数字只是门控常量的乘积，而把它当作 0–1 的安全评分发布，
将是标签所能做的最具误导性的事。

## 网页端如何呈现

MTL/1 §9.2 约束任何展示标签的注册表，HISTOR 自己的网页端和徽章也遵守它。

| 结果 | 呈现为 | 绝不呈现为 |
|---|---|---|
| 观测 `pass` | “工具定义已固定 ‹日期›” | “已验证”“已审计” |
| 连续性 `pass` | “自 ‹日期› 起未变更” | “稳定且安全” |
| 连续性 `fail` | “工具定义已变更 ‹日期›”，琥珀色，附差异 | “已被攻破”“检测到 rug pull” |
| 扫描 `inconclusive` | “匹配 N 个模式——请阅读定义”，中性色 | “失败”“危险”、红色 |
| 无标签 | “未观测” + 状态 | “失败”，或排在 inconclusive 之后 |

## 自行验证标签

```bash
curl -sS https://histor.modelmarket.dev/api/v1/labels/<label-id> -o label.json
pip install awr                                 # the AWR/2 reference implementation
python -m awr verify label.json                 # "valid": true, "profile": null (a verdict is not a receipt)

# Recompute the subject digest from the evidence, as MTL/1 §4.6 asks a registry to:
curl -sS https://histor.modelmarket.dev/api/v1/descriptors/<subject-digest> -o msd.json
python -m awr digest msd.json                    # must equal credentialSubject.verifiedWork.digestSRI
```

标签引用的证据按摘要提供，且永不改变：`/api/v1/toolsets/<sri>`、`/api/v1/descriptors/<sri>`、
`/api/v1/pattern-sets/<sri>`、`/api/v1/record-sets/<sri>`。消费方在收到标签时应按摘要缓存这些证据，
这样即使 HISTOR 消失，标签也不会失去意义。

## 提示（hint）：extras 摘要（自 2026 年 12 月 5 日起）

主体摘要覆盖名称、描述和 schema。`readOnlyHint` 之类的工具注解、标题和 `_meta` 不在其中。自配置文件修订版 1.3（2026 年 12 月 5 日）起，
每个观测标签和连续性标签都会在 `mcpTrustLabel.toolSet.extras` 中给出该工具集的 extras 摘要（配置 `mcp-tool-set-digest/1#8.1`；
工具都没有 extras 时为 `"none": true`），并附带证据 `mcp-tool-extras`。连续性标签把上一个标签的 extras 摘要记为 `priorExtras`；
定义未变而提示变化时，看到这一变化的那次读取会得到自己的连续性标签。判定仍只针对主体摘要。1.3 之前的标签不给出 extras 摘要，
它的沉默不说明任何关于提示的事。

extras 主体与其他证据一样按摘要提供：`/api/v1/tool-extras/<sri>`。结合工具集（`/api/v1/toolsets/<sri>`），可以得到每个工具的
逐工具摘要（`mcp-tool-set-digest/1` 第 9 节）。因此，用这两个摘要指明某个工具的记录（例如 AMEP 解释记录或网关日志），
可以与某个标签所覆盖的那个工具集精确比对：

```bash
python3 pair_in_label.py --digest-lib mcp-tool-set-digest/implementations/python \
  <label id> <tool> <contract hex> <extras hex>
```

记录给出的若是调用时间而不是标签，就与代表该时刻的标签核对。`/api/v1/servers/<id>?at=<时间>` 在 `labelsAt` 中返回
HISTOR 在该时间或之前最近一次读取的观察标签和连续性标签（`atOrBefore`），以及其后第一次读取的标签（`after`），时间再久远也可查。
一次读取只说明读取当时服务器提供了什么；两次读取之间日志不作任何表述，而且只有修订版 1.3 或更新的标签才能判定提示（hint）。
脚本以服务器 id 和时间代替标签，并打印读取与该时间之间的间隔：

```bash
python3 pair_in_label.py --digest-lib mcp-tool-set-digest/implementations/python \
  --server <server id> --at <RFC 3339 time> <tool> <contract hex> <extras hex>
```

脚本，以及一个完整示例：某工具的描述写明会写入磁盘，但其 `readOnlyHint` 从 false 变成了 true：
[amep-worked-example-2026-12-04](https://github.com/alexar76/aicom/tree/main/artifacts/amep-worked-example-2026-12-04)（aicom 单体仓库）。

## 以谁的视角：登录后读取的服务器（自 2027 年 1 月 1 日起）

有些服务器只在登录后才列出工具，列出的内容可能取决于账户、套餐和权限。HISTOR 用为此专门创建、不含任何数据的自有账户读取其中约四十个。
自配置文件修订版 1.4 起，对这类读取所签发的标签会在签名之内说明这一点：`mcpTrustLabel.access`（`signedIn`、`account`、`method`），
`scope` 另外写明该工具集是向 HISTOR 已登录账户公布的那一组，其他账户或套餐看到的工具可能更多或更少。若连续性标签的前一标签是以不同的访问方式读取的，
它会把前者的访问信息记为 `priorAccess`，其 scope 会说明差异可能只是视角不同。在 1.4 标签上，没有 `access` 表示读取时未使用凭据；
1.4 之前的标签对此不作任何说明。2027 年 1 月 1 日首批登录读取按 1.3 签发，因此这些服务器会在下一次读取时各得到一个注明账户的连续性标签。

## 已知局限，写在每个标签之内

每个标签的 `scope` 语句都在签名范围之内，因此任何页面模板都无法将其弱化：

- 只针对公布的文本——不读取源码，不解析软件包，不调用工具；
- 服务器可以提供完全相同的定义，同时改变行为；
- 服务器可以向不同客户端展示不同的定义；单个抓取程序看不到这一点，这正是 `/check` 存在的原因，
  也是下一步要设立第二个独立运营的观测方的原因；
- 观测时间是 HISTOR 的断言；日志让它事后无法更改，但不能保证它在当时没有说谎；
- 需要鉴权的端点会向 HISTOR 返回 401，并被记录为未观测。
