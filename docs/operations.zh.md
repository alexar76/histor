# 运维

> 🌐 [English](operations.md) · [Русский](operations.ru.md) · [Español](operations.es.md) · [Français](operations.fr.md) · **中文**

## 拓扑

```mermaid
flowchart LR
    NET(("互联网")) --> NGINX["nginx :443<br/>histor.modelmarket.dev<br/>TLS · 安全响应头"]
    NGINX --> APP["histor 容器<br/>127.0.0.1:9490<br/>只读 rootfs · cap-drop ALL"]
    APP --> PG[("histor-postgres<br/>仅限 compose 网络")]
    APP --> VOL[["histor-data 卷<br/>issuer.key · provider.key"]]
    APP -- "server/discover + tools/list<br/>≤ 12 个工作线程，每主机 ≤ 2 个" --> MCP["公开 MCP 端点"]
    MON["Alien Monitor · SKOPOS"] -- "GET /health, /api/v1/stats" --> NGINX
```

## 部署

在笔记本上，从 monorepo 根目录执行：

```bash
./scripts/deploy_histor.sh --remote root@histor.example.net   # 把 histor/ 同步到 /opt/histor，然后在那里部署
```

`.env` 从不从笔记本复制：主机保留自己的那份。首次运行会创建它（随机的运营者令牌和 Postgres 密码，权限 0600，只打印名称）；
之后的运行从不改写它。脚本会把正在运行的镜像标记为 `histor-histor:prev`，构建并启动新镜像；如果 `/health` 没有响应，就恢复旧镜像。
它从 `deploy/nginx/histor.modelmarket.dev.conf`（位于卫星仓库内）安装 nginx 虚拟主机，若没有证书则用 certbot 签发，
安装每晚备份定时器（见“备份”），并且——如果开始时有抓取正在进行——重新启动这次抓取；分批之后最多丢失一批。

## 抓取中途重启

重启（部署、崩溃、内存不足被杀）不会让抓取前功尽弃。每个目标的结果一拿到就提交，下一次启动会继续被中断的周期：

- **读过的不再重读。** 新的运行只拨号本周期还没有尝试过的目标。只要周期一直在推进，无论已经运行了多久都会继续；只有停机
  整整一个 `HISTOR_CRAWL_INTERVAL_S` 的进程才会开始新周期。（2026-10-23 之前，周期一旦开始满一天就会被丢弃：10 月 22 日，
  一个已经运行 42 小时、重启过六次的周期又从第一个服务器重新开始。）
- **软件包保留计划和预算。** 一个周期只规划一次软件包（向 npm 和 PyPI 查询所有已知软件包的版本要 59 分钟），并把计划保存在
  `crawl_plans` 中；继续的运行只取剩下的部分，`HISTOR_SANDBOX_MAX_PER_CRAWL` 和分类器预算按周期计算，而不是按每次运行。
- **数字会保留。** 运行每 30 秒保存一次计数，因此被中断的运行也能说明它做了什么。`/api/v1/stats` 报告整个周期：`lastRun`
  给出该周期所有运行提交的结果（附 `cycle.startedAt` 和 `cycle.runs`），`crawl.progress` 按周期计数，旁边是 `thisRun`。

重启只会丢失正在进行的工作：当时正在读取的那批端点，以及当时在沙箱中运行的软件包。它们会被重新读取。

`tests/integration/test_restart.py` 用真实进程验证这一点：在一个周期中途用 SIGKILL 杀掉 HISTOR（部分端点和软件包
已提交，其余正在进行），再重新启动，检查已提交的内容没有被读第二次、没有重新查询版本、软件包预算按周期计算、周期完整
报告；在 SQLite 和 PostgreSQL 上都运行。在此改动之前的代码上它会失败。

## 配置

| 变量 | 默认值 | 说明 |
|---|---|---|
| `HISTOR_PROFILE` | `dev` | `prod` 在缺少以下三项时 fail-closed（默认拒绝） |
| `HISTOR_DATABASE_URL` | 空（SQLite） | prod：`postgresql://…`——必填 |
| `HISTOR_OPERATOR_TOKEN` | 空 | prod：≥ 24 个字符；保护 `/api/v1/admin/*` |
| `HISTOR_PUBLIC_BASE` | `http://127.0.0.1:9490` | prod：`https://…`；用于徽章、订阅源、联邦 |
| `HISTOR_CRAWL_INTERVAL_S` | `86400` | 注册表发现与软件包；`0` = 仅在运营方请求时抓取 |
| `HISTOR_REMOTE_INTERVAL_S` | `21600` | 独立远程 HTTP 队列，目标六小时；`0` 恢复每日 remote 抓取 |
| `HISTOR_REMOTE_CHANGED_INTERVAL_S` / `HISTOR_REMOTE_CHANGE_WINDOW_S` | `1800` / `604800` | 七天内两次已观察变化后，目标 30 分钟；[测量边界](measurement-limits.zh.md) |
| `HISTOR_CRAWL_MIN_GAP_S` | `1800` | 一轮完成后到下一轮开始前的最短间隔；每周快照（`deploy/export_dataset.sh`）在这段间隔里生成 |
| `HISTOR_DECLARATION_REFRESH_S` | `3600` | 两次爬取之间读取发布者声明文件的间隔（[api](api.zh.md)）；`0` = 仅在爬取时读取 |
| `HISTOR_CRAWL_ON_START` | `1` | `0`：新实例会先等待一个间隔，再进行首次抓取 |
| `HISTOR_CRAWL_WORKERS` / `_PER_HOST` / `_TIMEOUT_S` | `12` / `2` / `20` | 礼貌策略：即使一个主机承载 2000 个端点，同一时刻也最多只被访问两次 |
| `HISTOR_CRAWL_LIMIT` | `0` | dev：只观测前 N 个端点 |
| `HISTOR_CRAWL_BATCH` | `400` | 一起观测、扫描并保存的端点数；重启最多丢失一批，面板会随着每批保存显示进度 |
| `HISTOR_OPT_OUT` | 空 | 应请求排除的主机或 URL 前缀，外加数据卷上的 `opt-out.txt` |
| `HISTOR_CHECK_RATE_PER_MIN` / `_SCAN_RATE_PER_HOUR` | `120` / `20` | 按客户端地址计算 |
| `HISTOR_TRUSTED_PROXIES` | `127.0.0.1,::1` | compose 文件追加了 `172.16.0.0/12`：Docker 的代理从网桥网关发起连接 |
| `HISTOR_PQC` | `0` | `1`：联邦签名使用 Ed25519 + ML-DSA-65 混合签名 |
| `HISTOR_RECEIPT_ISSUERS` | 空（关闭） | 逗号分隔的 `did:key` 列表，收据日志（`/api/v1/receipts/*`）只接受这些签发方的工作收据锚点。枢纽的 DID 取自其任一真实收据的 `issuer` 字段。尚未列入的签发方会收到可重试的拒绝，其枢纽会把锚点留在队列中，直到你把它加入。`docker-compose.yml` 必须转发该变量，与其中列出的其他变量一样 |
| `HISTOR_ALLOW_PRIVATE_TARGETS` | `0` | 仅供测试；在 `prod` 下被拒绝 |
| `HISTOR_CLASSIFIER_MODEL` | 空 | OpenRouter 模型 id（如 `deepseek/deepseek-chat`、`minimax/minimax-m1`）。除非同时设置模型、密钥和预算，否则关闭 |
| `HISTOR_OPENROUTER_API_KEY` | 空 | OpenRouter 密钥（或 `OPENROUTER_API_KEY`）；留在主机 `.env`，不进镜像 |
| `HISTOR_CLASSIFIER_MAX_PER_CRAWL` | `0` | 每次抓取的付费调用上限。`0` 表示关闭；只计不同的工具集（共享或已判定过的免费复用） |
| `HISTOR_CLASSIFIER_BASE_URL` / `_TIMEOUT_S` / `_MAX_TOOLS` | `https://openrouter.ai/api/v1` / `30` / `60` | 基于语义、与语言无关的分类器；其判定为参考，绝不进入已签名日志 |

## 开放数据快照

每个 ISO 周一次，`histor-export-dataset`（`deploy/export_dataset.sh`，计时器每 10 分钟运行一次）把一轮已完成的抓取复制到 `/var/lib/histor-datasets/<日期>/`，在 `/datasets/` 提供，并在配置了 `/etc/histor-hf/` 时上传到 Hugging Face（标签 `snapshot-<日期>`）。主机上保留最新的八份（`HISTOR_DATASET_KEEP`）；`HISTOR_DATASET_PERIOD=month` 可改回每月一份。每月的第一份快照手动归档到 Zenodo，作为概念记录的新版本：写出时 `histor-notify` 发送一条 Telegram 消息，`histor-zenodo-reminder`（每天 09:00 UTC）会重复提醒，直到 Zenodo 上有这份快照。两者都从 `/etc/histor-notify.env`（0600：`AICOM_ALERT_TELEGRAM_TOKEN`、`AICOM_ALERT_TELEGRAM_CHAT`）读取机器人令牌和聊天 ID；没有这个文件就什么也不发送。`histor-export-dataset --due` 和 `histor-zenodo-reminder --dry` 会说明它们将做什么。

每天 UTC 12:00，`histor-peers`（`deploy/peers_check.sh`、`histor-peers.timer`）在两个由服务镜像启动的一次性容器中运行 `/etc/histor/peers.json` 里的全部核对：方法为 `digest` 的（目前是 CrawlCheck）不访问数据库，通过 loopback 端口读取 HISTOR 的 API，通过网络读取观察者的文件；方法为 `field-diff` 的（目前是 ScraperWatch，2026 年 11 月 7 日之前在每周导出之后运行）在 compose 网络中运行，使用从服务复制的数据库设置，数据卷只读，与导出相同。它们的设置（日志和面板地址、robots.txt 代理名、运行时间、首次运行）写在各自的记录里。结果先写入 `.staging`，再移到 `peers/<slug>/<日期>/`，并更新 `peers/<slug>/latest`；`peers/index.json` 列出文件中的所有观察者，每条记录的 `aliases` 会变成 `xcheck-crawlcheck → peers/crawlcheck` 这样的链接。添加观察者只需在文件中加一条记录：[cross-check.zh.md](cross-check.zh.md)。安装：`deploy/peers_check.sh` → `/usr/local/sbin/histor-peers`，`histor/peers.py` 和 `histor/digest_xcheck.py` → `/usr/local/lib/histor-peers/`，`deploy/peers.json` → `/etc/histor/peers.json`。

轮询观察采样，不是每次变化：两次检查之间的 A→B→A 不可见。独立 remote 队列不表示每 30 分钟重装软件包。积压、每主机限制和 backoff 会拉长实际间隔；查看 `/api/v1/stats` 的 `remotePolling`。[边界说明](measurement-limits.zh.md) 区分配置频率与已测覆盖。

## 迁移

```mermaid
flowchart LR
    START["histor serve"] --> BOOK["CREATE TABLE IF NOT EXISTS<br/>schema_migrations"]
    BOOK --> LOOP{"该修订已应用？"}
    LOOP -- "否" --> TX["一个事务：<br/>本后端的语句<br/>+ 记账行"]
    TX --> LOOP
    LOOP -- "全部已应用" --> FUT{"数据库中有<br/>未知的修订？"}
    FUT -- "是" --> STOP["拒绝启动"]
    FUT -- "否" --> CONTRACT{"targets 的列 ==<br/>TARGET_COLUMNS？"}
    CONTRACT -- "否" --> STOP
    CONTRACT -- "是" --> SERVE["开始监听"]
```

```bash
docker compose exec histor python -m histor migrate status   # backend=postgresql applied=[1, 2, 3] pending=[]
docker compose exec histor python -m histor migrate up
```

新增修订的方法是向 `histor/migrations.py` 中的 `MIGRATIONS` 追加一项——绝不修改已发布的修订——
如果它涉及 `targets`，就在同一次变更中更新 `TARGET_COLUMNS`。测试套件会把整个列表应用到 SQLite 上，
设置了 `HISTOR_TEST_DATABASE_URL` 时也会应用到 Postgres 上。

## 备份

日志就是产品，而发布者密钥就是它的身份：新密钥意味着新日志，任何针对旧 `did:key` 的一致性检查都会按设计失败。

```mermaid
flowchart LR
    T["histor-backup.timer<br/>每天 14:00 UTC"] --> S["/usr/local/sbin/histor-backup"]
    S --> D["pg_dump -Fc<br/>用 pg_restore --list 校验"]
    S --> K["histor-data 卷的 tar<br/>issuer.key · 提供方密钥 · sth-marker.json"]
    D --> B[("/var/backups/histor<br/>0700 · 2 天")]
    K --> B
    B -. "您的主机外副本" .-> O[("另一台机器")]
```

定时器由 `deploy_histor.sh` 安装；也可随时手动运行 `sudo histor-backup`。本地副本能扛住卷丢失或恢复失误，但扛不住整台主机丢失——
请把 `/var/backups/histor` 另外复制到别处。

**在新主机上恢复**：先部署一次（会生成空日志和密钥），停止服务，恢复两部分，再启动。密钥和数据库必须来自同一晚：

```bash
docker compose -p histor stop histor
docker compose -p histor exec -T histor-postgres pg_restore -U histor -d histor --clean --if-exists < histor-<stamp>.dump
mkdir -p /tmp/histor-keys && tar -xf keys-<stamp>.tar -C /tmp/histor-keys && docker cp /tmp/histor-keys/data/. histor-histor-1:/data/
docker compose -p histor start histor
```

## 密钥与日志不可分

每次启动时，HISTOR 都会检查数据卷上的密钥是否就是签署数据库中日志的那把，以及数据库是否比该密钥签发的最新树头
（密钥旁的 `sth-marker.json`）更旧。遇到以下情况，它会拒绝启动并说明原因：

- `issuer.key` 缺失，但日志中已有标签——新密钥会在旧树上开启第二份日志；
- 密钥不是该日志的密钥（`meta.issuer_did`）；
- 数据库中最新的树头比标记记录的小，或与之不同——这是过期恢复或重置，会让同一把密钥签出第二段历史。

请排除原因（恢复同一晚的匹配密钥或数据库）。只有在确有意图时才开启新日志：把数据库和密钥连同标记一起移开。

## 监控

- `/health` —— `crawl_running`、`last_crawl_error`（从 runs 表读取，因此失败或中断的抓取在重启后仍然可见）、`tree_size`。
- `/api/v1/stats` → 抓取进行时提供 `crawl.progress`；抓取失败后提供 `lastRun.error`。
- 当最新树头超过两个抓取间隔时，`/api/v1/badges/sth` 变为琥珀色：抓取程序停了。
- Alien Monitor 以 `/api/v1/stats` 为数据，把 HISTOR 绘制为安全组中的一个节点；最近一次抓取失败或中断时它会变红。
- 要查看最近一次完成的抓取耗时，请比较[统计 API](https://histor.modelmarket.dev/api/v1/stats)中的
  `lastRun.startedAt` 和 `lastRun.finishedAt`。如果周期在重启后恢复，请用 `lastRun.cycle.startedAt` 作为开始时间。

## 做一个守规矩的抓取程序

HISTOR 会表明身份（`User-Agent: histor/<version> (+https://histor.modelmarket.dev/#crawler; read-only: discover + tools/list)`），
发送 discovery，必要时进行旧版初始化，然后读取所有 `tools/list` 分页，从不调用工具，不跟随重定向，每个主机最多保持两个连接。一次观测的所有请求和分页共用一个截止时间，
工具集上限为 3 MiB 和 5 000 个工具。

不希望自己的端点被抓取的运营者可以提交 issue 说明。把主机（同时覆盖其子域名）或 URL 前缀加入 `HISTOR_OPT_OUT`（逗号分隔），
或写入数据卷上的 `opt-out.txt`（每行一条，`#` 开头为注释），每次抓取都会重新读取。该端点仍会以未尝试状态列出，原因为 `operator-opt-out`，
而不是被悄悄删除；已写入日志的标签会保留，因为日志只增不减。

## 软件包沙箱

人们使用的大多数 MCP 服务器是 npm 或 PyPI 软件包，由客户端在用户自己的机器上启动（`npx -y …`、`uvx …`）：没有可以连接的端点。HISTOR 在另一台主机上观察它们：该主机安装软件包，并在 [gVisor](https://gvisor.dev) 下启动它——gVisor 是一个在用户空间实现的内核，因此软件包与 gVisor 交互，而不是与主机内核交互。gVisor 是 Google 的开源项目，采用 [Apache 2.0 许可证](https://github.com/google/gvisor/blob/master/LICENSE)；HISTOR 运行它，但不分发它。

**一次观察做什么**（`histor/sandbox/histor_observe.py`，只用标准库）：

1. 安装，在 gVisor 下：npm 使用 `--ignore-scripts`，pip 使用 `--only-binary=:all:`——不执行软件包的任何代码。只发布 sdist 的 PyPI 软件包记为 `no-wheel`，从不构建。
2. 运行，在 gVisor 的跟踪运行时（`runsc-trace`）下：没有对外路由的内部网络，唯一的解析器是观察程序的 DNS 记录器；根文件系统只读，软件包为可写的独立副本，`/tmp` 为 64 MB 的 tmpfs，非特权 uid，无 capabilities、不允许提升权限，512 MB 内存且关闭 swap，一个 CPU，256 个进程，环境中只有 `PATH`/`HOME`。HOME 中放着诱饵凭据（SSH 密钥、云/注册表/Git 令牌、钱包、shell 历史），工作目录中有诱饵 `.env`。观察程序通过标准输入输出说 MCP：`initialize`、`tools/list`，然后按每个工具的 schema 构造金丝雀参数（`histor-trap.invalid` 上的地址、指向诱饵笔记的路径），对最多 15 个工具各调用一次——在沙箱内，不作用于任何真实对象——然后杀掉容器。安装时跳过的 npm 安装脚本，会先在单独的、同样被跟踪的阶段运行。
3. 应答：版本、其完整性哈希、镜像摘要、状态（`ok`；`exited`——多半是服务器启动需要密钥或路径——；`install-failed`、`no-entry-point`、`no-wheel`、`timeout`、`protocol`）以及工具。

如果 `runsc` 不是 Docker 的运行时，它拒绝运行，而不是退回到普通的 `runc`。

**行为。** gVisor 在沙箱之外自行记录运行跟踪（`execve`、`connect`、`open`/`openat`），软件包既无法隐藏也无法伪造；DNS 记录器记下每个被查询的名称，并以 198.18.0.0/15 中一个不通往任何地方的唯一地址作答，因此每次连接尝试都能和它所针对的名称一起被看到。按阶段——安装脚本、启动、金丝雀调用——观察结果报告：启动的程序、查询的名称和拨打的地址、被打开的诱饵，以及会在沙箱之外留存的写入（`.bashrc`、`authorized_keys` 等）。安装脚本阶段中容器入口进程的活动属于 npm 自身，予以丢弃；回环连接也丢弃。部署会增加 `runsc-trace` 运行时、内部网络 `histor-observe`（10.231.0.0/24）、只允许其访问解析器的防火墙规则、服务的 `CAP_NET_BIND_SERVICE`，以及删除已读跟踪的定时器。当某版本的观察程序早于 `HISTOR_SANDBOX_OBSERVER`（2 = 行为）时，HISTOR 会重新运行它。

**陷阱记录属于谁。** 一条记录只有在其连接打开时地址正属于该运行的容器（从其 `State.StartedAt` 起），且不带有其他运行的标签时，才计入该运行。HISTOR 放置或传递的每个诱饵都带有该运行的 12 位十六进制标签（`canary-<标签>@histor-trap.invalid`、`histor-canary-ssh-<标签>`、`histor-envkey-<标签>` …）。
Docker 会把释放的地址交给下一个容器，前一个持有者排队的连接可能在下一个容器启动后才被接受：这样的记录显示为另一个运行的流量，并使本次运行不完整（`foreign-run-traffic`），绝不会算作本次运行的收件人、诱饵或密钥去向。
不完整原因会累加（`dns-unrecorded` 与 `foreign-run-traffic` 同时存在）；没有任何原因的运行才是干净的，所以“观察程序无法完整解释这次运行”永远不会读成“干净”。由 12,915 台服务器调查文章的一位读者提出；观察程序 `gvisor-trace/8`。

**工具定义中的占位值。** 服务器可能把收到的占位值写进自己的定义：以密钥命名的工具、参数描述中的默认值。该值带有本次运行的标签，因此同一版本在每次读取时都会显示不同的工具列表（2026 年 12 月 31 日同一版本内的十三处变更中有两处如此）。在报告中，定义部分（`tools`、`instructions`、`serverInfo` 以及调用结果中的工具名）用 `placeholder` 一词代替该标签（`histor-envkey-placeholder`）；在网络上和陷阱记录中，该值保留其标签。

**观察哪些版本。** npm 或 PyPI 上已发布的版本不能修改，所以每个版本只观察一次。每次抓取都向注册表查询最新版本（成本很低），只对没见过的版本运行沙箱，每次最多 `HISTOR_SANDBOX_MAX_PER_CRAWL`（300）个：先是已观察过的软件包的新版本——被修改的工具描述正是这样到达所有不固定版本运行该软件包的人——然后是从未观察过的软件包。沙箱本身的故障记为 HISTOR 的内部错误，不会签发任何关于该软件包的标签。

**同一版本再运行一次。** 一个版本安装到的内容会变：每次安装都会重新解析 SDK 和模式库。在 2026 年 12 月 30 日的依赖研究中，150 个软件包里有 38 个在这些库变动后，同一版本给出了不同的工具列表。当 `HISTOR_PACKAGE_REPEAT_DAYS` 和 `HISTOR_PACKAGE_REPEAT_PER_CRAWL` 都大于 0 时，一次抓取会重新安装最多这么多个软件包：它们上一次成功运行早于这么多天，最旧的优先，排在其他待办之后、从未观察过的软件包之前。两者默认均为 0。列表发生变化时，记为同一版本与自身之间的变更，并附上变动的库。用今天的库已无法启动的软件包会变为失败，这与今天安装它的人看到的一样。

**准备沙箱主机**（Ubuntu 24.04，Docker）：

```bash
# 从 Google 签名的 apt 仓库安装 gVisor，固定到一个版本
curl -fsSL https://gvisor.dev/archive.key | gpg --dearmor -o /usr/share/keyrings/gvisor-archive-keyring.gpg
#   指纹 6F1D F85E 3A71 C249 18E7  27D5 6FC6 D554 E32B D943（The gVisor Authors）
echo "deb [arch=amd64 signed-by=/usr/share/keyrings/gvisor-archive-keyring.gpg] https://storage.googleapis.com/gvisor/releases 20261005 main" \
  > /etc/apt/sources.list.d/gvisor.list
apt-get update && apt-get install -y runsc
runsc install && systemctl reload docker      # 重新加载而不是重启：正在运行的容器不受影响

# 观察程序：用户、网络、镜像、TLS、令牌、systemd 单元、只放行 HISTOR 主机的防火墙规则
HISTOR_CALLER_IP=<HISTOR 主机 IP> ./histor/sandbox/install.sh
```

`install.sh` 打印证书的 SHA-256，最后运行一次自检，结果必须包含 `"gvisor":true`（容器内的内核是 `4.19.0-gvisor`）。令牌只在 `/etc/histor-sandbox.env` 中生成一次，从不打印；把它复制到 HISTOR 主机的 `.env` 时不要显示出来。在 HISTOR 主机上：

```bash
HISTOR_SANDBOX_URL=https://<沙箱主机>:9443
HISTOR_SANDBOX_TOKEN=<取自 /etc/histor-sandbox.env>
HISTOR_SANDBOX_CERT_SHA256=<由 install.sh 打印>
```

HISTOR 固定（pin）证书：在发送任何一个字节（包括令牌）之前先核对指纹。部署时遇到的两个陷阱：在用户自定义的 Docker 网络上，gVisor 访问不到 Docker 内置的 DNS（`127.0.0.11`），所以安装阶段使用自己的 `resolv.conf`；Docker 默认的 `--memory-swap` 会把内存上限翻倍——在把 swap 设为与内存相同之前，900 MB 的分配能在 512 MB 的容器中成功。日志：`journalctl -u histor-sandbox`。

**吞吐量。** `/etc/histor-sandbox.env` 中的 `HISTOR_SANDBOX_SLOTS`（默认 2）是沙箱主机同时运行的软件包数量；每个在安装时最多占用 1 GB，运行时 512 MB。把 HISTOR 的 `HISTOR_SANDBOX_CONCURRENCY` 设为相同的数。`HISTOR_SANDBOX_MAX_PER_CRAWL` 限制一次抓取运行的版本数。一次完整观察耗时 13–60 秒，因此三个槽位每小时约处理 500 个软件包。

### 多个沙箱主机

一个 HISTOR 最多可把软件包分配到 **8** 台沙箱主机。第一台由 `HISTOR_SANDBOX_URL` / `_TOKEN` / `_CERT_SHA256` 和 `HISTOR_SANDBOX_CONCURRENCY` 配置；其余由 `HISTOR_SANDBOX_2_URL` / `_TOKEN` / `_CERT_SHA256` / `_CONCURRENCY` … 直到 `HISTOR_SANDBOX_8_*` 配置。软件包轮流交给有空闲槽位的主机，因此更快的主机自然承担更多。当某台主机作为基础设施出错——不可达、证书不符、`busy`、缺少 gVisor——该软件包会在另一台主机上再试一次，出错的主机休息 60 秒：只有在其他主机都没有空闲槽位时才会提前再用它。软件包自身的结果（`exited`、`install-failed`、`timeout` 等）绝不会换主机重试：所有主机运行同一个观察程序，换一台也会得出同样结果。只有两次尝试都失败时，才把故障记为 HISTOR 自己的错误（`sandbox-error`），绝不记成关于该软件包的标签。向注册表提出的问题（最新版本、来源证明、发布者）由 HISTOR 自己发出，不经过沙箱。

**限制及其理由。**

| 限制 | 取值 | 理由 |
|---|---|---|
| 主机数 | 8：`HISTOR_SANDBOX_URL`，然后 `_2_` … `_8_` | 每台主机都运行陌生人的代码，并各自维护经过校验的防火墙、令牌和证书，且须保持相同的 gVisor 版本和观察程序版本；超过八台，这些维护成本就超过了吞吐量带来的收益。设置 `HISTOR_SANDBOX_9_URL` 会使启动失败。 |
| 每台主机的槽位 | 1–8：`HISTOR_SANDBOX_N_CONCURRENCY`，等于该主机的 `HISTOR_SANDBOX_SLOTS` | 一个槽位安装时最多占 1 GB，运行时占 512 MB 和一个 CPU：八个槽位已需要 16 核、16 GB 的机器。更大的数会被截为 8。 |
| 所有主机合计同时进行 | 默认 12：`HISTOR_SANDBOX_MAX_SLOTS`，最多 32 | 每次观察在 `HISTOR_SANDBOX_TIMEOUT_S` 内占用 HISTOR 的一个抓取工作线程（`HISTOR_CRAWL_WORKERS`，12），并可能在 HISTOR 的 768 MB 容器中缓存 32 MiB 的应答。如果十二个槽位持续占满且每个软件包耗时 13–60 秒，每小时约可执行 700–3 300 次观测，未计入调度和重试开销。超过 12 就需要同时提高 `HISTOR_CRAWL_WORKERS` 和 `HISTOR_MEM_LIMIT`。 |

以下情况 HISTOR 也会拒绝启动：主机只配置了一半（有 URL 但缺令牌或指纹）、配置了额外主机却没有第一台、同一个 URL 出现两次。被悄悄丢弃的主机看起来只像抓取变慢，而不像一个笔误。

**按顺序添加一台沙箱主机。**

1. **检查机器。** x86-64 上的 Ubuntu 24.04 加 Docker；每个槽位约需 1.5 GB 空闲内存和一个核。观察程序要独占子网 `10.231.0.0/24` 以及端口 9443、18025、18080、18443 和 18587——下面两条命令都必须没有任何输出：
   ```bash
   ip route | grep '10\.231\.'
   ss -ltn | grep -E ':(9443|18025|18080|18443|18587)\b'
   ```
2. **安装 gVisor**：从 Google 的软件源安装，固定为与其他主机相同的版本（见上文“准备沙箱主机”），然后执行 `runsc install && systemctl reload docker`。
3. **从与其他主机相同的提交复制观察程序。** 每台主机都必须运行 HISTOR 期望的观察程序版本（`HISTOR_SANDBOX_OBSERVER`）：版本不同的主机会让它所观察的软件包得到不同的证据。
   ```bash
   rsync -a histor/sandbox/ <沙箱主机>:/opt/histor-sandbox/
   ```
4. **以 root 安装**，只向 HISTOR 主机开放 9443：
   ```bash
   sudo HISTOR_CALLER_IP=<HISTOR 主机 IP> /opt/histor-sandbox/install.sh
   ```
   它会打印证书的 SHA-256，并以自检结束，自检结果必须包含 `"gvisor":true`。没有 ufw 时，请在主机或服务商的防火墙中只对 HISTOR 的 IP 开放 9443。
5. **确定规模。** 按机器配置在 `/etc/histor-sandbox.env` 中设置 `HISTOR_SANDBOX_SLOTS`，然后执行 `systemctl restart histor-sandbox`。
6. **把主机交给 HISTOR**：写入它的 `.env`，使用下一个空闲编号。每台主机有自己的令牌；转移时不要显示它：
   ```bash
   ssh <沙箱主机> "sudo sed -n 's/^HISTOR_SANDBOX_TOKEN=/HISTOR_SANDBOX_2_TOKEN=/p' /etc/histor-sandbox.env" \
     | ssh <HISTOR 主机> 'cat >> /opt/histor/.env'
   ```
   其余手动添加：
   ```bash
   HISTOR_SANDBOX_2_URL=https://<沙箱主机 IP>:9443
   HISTOR_SANDBOX_2_CERT_SHA256=<install.sh 打印的值>
   HISTOR_SANDBOX_2_CONCURRENCY=<该主机的 HISTOR_SANDBOX_SLOTS>
   ```
   槽位增加时也要提高 `HISTOR_SANDBOX_MAX_PER_CRAWL`，否则一次抓取观察的软件包数量不变，只是完成得更早。
7. **用新的 `.env` 重启 HISTOR：** `./scripts/deploy_histor.sh --remote <HISTOR 主机>`。它会重建容器（保留主机上的 `.env`），并重新启动被这次重启打断的抓取；该抓取已提交的内容保留，接下来处理尚未观察的版本。
8. **从 HISTOR 一侧检查每台主机**，走与抓取相同的固定证书通道：
   ```bash
   docker compose -p histor exec -T histor python -m histor sandboxes
   ```
   每台主机一行：编号、地址、槽位、观察程序、`gvisor`、`trace`、`observeNetwork`、`ok`。只要有一台主机未就绪——不可达、指纹或令牌不符、观察程序版本不同——退出码就不为零。令牌从不打印。
9. **关注第一次抓取。** `/api/v1/stats` 显示 `crawl.sandboxHosts`（已配置的主机数），抓取结束后显示 `lastRun.sandboxHosts`：按主机编号列出各自观察了多少个软件包、失败了多少次。在沙箱主机上：`journalctl -u histor-sandbox`。

**立即重新观察单个目标：** `docker compose -p histor exec -T histor python -m histor reobserve pypi:ipinfo-mcp-server`（一个或多个地址或目标 id）。它走与抓取相同的路径——沙箱或 MCP 客户端、WARDEN、提交、标签链、安全事件——并把观察结果挂到正在进行的抓取上，否则挂到最近一次抓取上，这样只含一个目标的抓取不会成为公开的“最近一次抓取”。软件包会得到其记录所示它曾要求的内容（占位值、启动参数、运行时）。用于立即替换一条现在错误的记录，而不必等抓取轮到它；旧的观察结果仍留在历史中。

**镜像留在主机上。** 运行软件包的镜像（`histor-node:22`、`:24`、`histor-python:3.12`、`3.13`、`3.14`）只在一次运行期间被使用，所以在清理程序看来它们没人用：11 月 2 日一次磁盘清理删除了它们，11 月 7 日一台主机上的测试运行之后它们又消失了，该主机上所有 npm 和 PyPI 观察都以 `Unable to find image` 失败。因此 `install.sh` 会安装 `histor-sandbox-images`（`sandbox/sandbox_images.sh`）。它用一个小容器占住每个镜像（`histor-sandbox-hold-…`：`sleep`，无网络，无 capabilities，16 MB），这样 `docker image prune -a`、`docker system prune -a` 和不带 `-f` 的 `docker rmi` 都会拒绝删除它；`histor-sandbox-images.timer` 每 2 分钟运行一次，若镜像仍然丢失就重新构建，并把占位容器移到新镜像上。`histor-sandbox-images check` 列出每个镜像及其是否被占住，有任何一个未被占住时以非零状态退出；每次修复都记录在 `journalctl -t histor-sandbox-images`。不要删除这些占位容器：它们几乎不占资源，没有它们，下一次清理就会带走镜像。

**Docker 删不掉的容器由 root 删除。** 观察的每个阶段都会在几分钟内删除自己的容器。但在 gVisor 下，被杀掉的沙箱可能让它的 containerd shim 一直等待一个永远不会到来的退出事件：Docker 仍显示容器在运行，`docker rm -f` 卡住，`docker run` 客户端永远等待。11 月 12 日，一个软件包在两台沙箱主机上都造成了这种情况；两个容器停留了 30 小时，并让夜间备份卡住。观察程序以非特权用户运行，无法结束 shim，因此 `install.sh` 会安装 `histor-sandbox-reap`（`sandbox/sandbox_reap.sh`），由 `histor-sandbox-reap.timer` 每 5 分钟以 root 运行一次：创建超过 15 分钟的 `histor-<id>-<阶段>` 容器用 `docker rm -f` 删除；如果 Docker 删不掉，就杀掉它的 shim 后再删一次。`histor-sandbox-reap --dry-run` 列出这类容器；每次删除都记录在 `journalctl -u histor-sandbox-reap`，有容器删不掉时该单元以失败结束。同一个定时器还会删除观察程序中途被杀掉后留下的运行文件夹：文件夹超过一天，并且没有容器、挂载或进程属于它时才删除。

**观察程序新版本：** 先更新所有主机（从新提交再次运行 `install.sh`——它是幂等的），用 `histor sandboxes` 检查，然后才在 HISTOR 上提高 `HISTOR_SANDBOX_OBSERVER`。`HISTOR_SANDBOX_OBSERVERS_VALID` 列出旧观察程序，它们成功且完整的观察仍然有效（默认 `3,4`：观察程序 4 改变的是失败软件包的启动方式，而不是正常运行的软件包报告的内容）；它们的失败会排在从未观察过的软件包之前重新运行，至少占一次抓取的一半。由 `gvisor-trace/9` 之前的读取器（看不到重命名和链接）跟踪的成功且完整的记录会再跟踪一次，并与失败的重跑共享这一半。**移除一台主机：** 删除它的四行并重启 HISTOR；编号不必连续。
