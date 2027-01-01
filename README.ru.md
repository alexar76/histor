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
  <strong>HISTOR</strong> (ἵστωρ, «тот, кто знает, потому что видел») — публичный журнал прозрачности определений инструментов MCP<br>
  Что объявлял каждый удалённый MCP-эндпоинт из официального реестра · когда это изменилось · подписано, добавлено, открыто для аудита
</p>

<p align="center">
  <a href="README.md">English</a> ·
  <a href="README.ru.md"><b>Русский</b></a> ·
  <a href="README.es.md">Español</a> ·
  <a href="README.fr.md">Français</a> ·
  <a href="README.zh.md">中文</a>
</p>

<!-- histor-try -->
**Попробуйте.** Спросите публичный журнал, что он видел у удалённого MCP-сервера. Без аккаунта и ключа, нужны только `curl` и `jq`:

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

Это ответ от 15 ноября 2026 года. Полный ответ подписан Ed25519 и содержит текущую вершину журнала; отправьте свой результат `tools/list`, чтобы сравнить его с тем, что видел HISTOR ([API](docs/api.ru.md)).
<!-- /histor-try -->

<!-- star-line -->
Код, задачи и выпуски: [github.com/alexar76/histor](https://github.com/alexar76/histor). Если HISTOR вам пригодился, звезда там помогает другим его найти.
<!-- /star-line -->

**Сервис:** [histor.modelmarket.dev](https://histor.modelmarket.dev) ·
**Лендинг:** [alexar76.github.io/histor](https://alexar76.github.io/histor/) ·
**Capabilities:** `histor.check@v1` · `histor.server@v1` · `histor.changes@v1` · `histor.changes_by_date@v1` ·
**Порт:** `9490`

[Сравните инструменты за период без заранее сохранённого хеша.](docs/changes-by-date.md) `histor_changes_by_date` · `POST /api/v1/changes-by-date`

0.14.42 · [Поиск по входному аргументу, операции и направлению изменения типа.](docs/changes-by-date.md#find-a-change-to-an-input-argument) `argument` · `operation` · `fromType` · `toType`

**[Исследования и интеграции](https://histor.modelmarket.dev/datasets/research/ru.html)**

- В препринте [ToolVisor](https://arxiv.org/abs/2612.17637) исследователи из **Microsoft** цитируют данные HISTOR
  о том, как часто меняются определения инструментов MCP (декабрь 2026 года, [источник № 5](https://arxiv.org/pdf/2612.17637v1#page=13)).
- В препринте [The Name Is Not the Tool](https://arxiv.org/abs/2612.25397) исследователи из **Meta** цитируют
  и используют снимок HISTOR от 20 октября 2026 года. Авторы изучили, что происходит, когда инструмент меняется,
  а его имя и выданное пользователем разрешение сохраняются (декабрь 2026 года, [источник № 50](https://arxiv.org/pdf/2612.25397v1#page=13)).
- В препринте [Written Under Policy, Executed Later](https://arxiv.org/abs/2612.30297) та же группа **Meta**
  считает 38 126 серверов из этого снимка, чтобы оценить, сколько из них объявляют инструменты, записывающие
  файлы на машину разработчика (декабрь 2026 года, [источник № 11](https://arxiv.org/pdf/2612.30297v1#page=12)).
- [RugSnare](https://github.com/Paraphern/rugsnare/blob/eb14ab2920b413165045b110534ce028bc84d505/docs/research/meta-replay-2026-12.md#a-return-in-the-public-record),
  одна из защит, которые проверяла Meta, проверяет свои разрешения на случае возвращения инструмента из данных
  HISTOR и ссылается на подписанное наблюдение HISTOR за своим выпуском.

[Список работ и BibTeX для каждого снимка](https://histor.modelmarket.dev/datasets/cite/#works)

## Проблема в одном абзаце

MCP-сервер может пройти вашу проверку с безобидными описаниями инструментов, а потом их поменять:
промпт-инъекции достаточно одного нового предложения в описании, и клиент передаст его модели,
не спрашивая вас ещё раз. В MCP нет адресации по содержимому для определений инструментов,
официальный реестр верифицирует пространства имён, а не содержимое, а сканер на вашем ноутбуке
видит только то, что сервер показывает вашему ноутбуку. HISTOR — недостающая публичная память: он
записывает, что объявлял каждый сервер, подписывает это и отвечает любому, кто спросит, совпадает
ли полученное им с тем, что видят все остальные.

## Что он делает

```mermaid
flowchart LR
    R["Официальный реестр MCP"] --> C["Обходчик<br/>server/discover + tools/list<br/>ни одного вызова инструмента"]
    C --> D["Дайджест MTL/1<br/>RFC 8785 + SHA-256"]
    D --> L["Четыре подписанные метки<br/>AWR/2 · did:key"]
    W["Сайдкар WARDEN<br/>опубликованный набор шаблонов"] --> L
    L --> M["Журнал на дереве Меркла<br/>RFC 9162"]
    M --> S["Подписанная вершина дерева (STH)<br/>после каждого обхода"]
    M --> API["Веб-интерфейс · API · бейдж · Atom-лента"]
    CL["Ваш клиент"] -- "полученные инструменты" --> K["/api/v1/check"]
    K -- "подписано: совпадает · отличается · встречался раньше" --> CL
    K -. "добровольный счётчик дайджестов" .-> M
```

В [актуальной статистике](https://histor.modelmarket.dev/stats?lang=ru) указаны число удалённых эндпоинтов официального реестра по итогам последнего завершённого обхода и текущий размер указателя эндпоинтов и пакетов.

- **Читает** каждый удалённый эндпоинт официального реестра: `server/discover`, затем `tools/list` (старые серверы используют инициализацию)
  со всеми страницами. Ни один инструмент не вызывается, ничего не устанавливается и не
  запускается, частные адреса отклоняются до открытия соединения.
- **Читает также** короткий список популярных удалённых серверов, которых нет в реестре ([`histor/curated.json`](histor/curated.json), среди них DeepWiki), в собственном пространстве имён HISTOR `urn:awr:mtl:1:registry:histor.modelmarket.dev/curated`, чтобы ни одна метка не приписывала серверу запись в реестре. Когда такой сервер публикуется в реестре, его запись из реестра заменяет нашу.
- **Запускает пакеты npm и PyPI** — серверы, которые люди стартуют у себя через `npx` или `uvx`, — в [песочнице](docs/operations.ru.md#песочница-для-пакетов): установка без запуска их кода, старт под gVisor с приманками вместо секретов и без маршрута наружу, чтение через discovery и `tools/list` (со старой инициализацией при необходимости), затем каждый инструмент вызывается один раз с подставными аргументами, внутри песочницы. Трасса самого gVisor показывает, что пакет делал — запускал программы, запрашивал имена, открывал приманки — при установке, при запуске и при вызове инструментов. Один раз на каждую опубликованную версию; новая версия, которая меняет то, что инструменты говорят модели, попадает в журнал как изменение — так же, как у любого эндпоинта.
- **Вычисляет дайджест** набора инструментов ровно так, как его определяет [MTL/1](https://github.com/alexar76/aicom/blob/main/awr/adoption/mcp-trust-label/PROFILE.md):
  имя, описание, схемы входа и выхода, порядок по кодовым единицам UTF-16, RFC 8785.
- **Подписывает** метки четырёх видов, каждая — самостоятельный `VerificationVerdict` AWR/2: что
  наблюдалось, с чем совпал набор шаблонов WARDEN, изменились ли определения с предыдущей метки
  и есть ли имя в списке угроз.
- **Добавляет** каждую метку в журнал на дереве Меркла по RFC 9162 и после каждого обхода
  подписывает вершину дерева, так что доказательство согласованности показывает: история только
  пополнялась.
- **Отвечает** на `/check`: отправьте инструменты, которые получил ваш клиент, и получите
  подписанный ответ — наблюдал ли HISTOR на этом эндпоинте тот же набор, один из прежних или никакой.

**MCP 2026-07-28:** [совместимость нового и старого протоколов](docs/mcp-compatibility.md).
**Локальный разбор обновлений:** выбранные зависимости → изменения используемых инструментов → список перепроверок ваших сценариев.
Язык отчётов и чеклистов: `--lang ru|en|es|fr|zh`, по умолчанию английский (`en`).
[Руководство](docs/upgrade-brief.ru.md) · [воспроизводимый синтетический пример](examples/upgrade-brief/README.ru.md) — доступны на пяти языках.

## Чего метка не утверждает

Профиль запрещает слова *«безопасный», «защищённый», «проверенный аудитом», «сертифицированный»,
«одобренный»* и *«доверенный»*, и этот README их тоже не использует. Совпадение шаблона — повод
прочитать определение, а не находка. Три метода из четырёх никогда не могут вернуть `fail`;
четвёртый (непрерывность) возвращает его только в механическом смысле: два дайджеста различаются.
Исходники не читаются, пакеты не разрешаются, поведение не наблюдается. Изменение показывается
датой и диффом, а не обвинением. Подробности: [docs/labels.ru.md](docs/labels.ru.md).

**Сколько стоит список инструментов.** В [срезе от 19 октября 2026 года](docs/tool-list-cost.ru.md) HISTOR посчитал токены в именах, описаниях и входных схемах всех инструментов 18 204 пакетов и 16 170 удалённых серверов с помощью `o200k_base`. Медиана составила 1 272 токена для пакетов и 1 328 для удалённых серверов, а 90-й перцентиль — 8 361 и 7 425 соответственно. У 31 пакета список превысил 100 000 токенов. Что получает модель и сколько выставит к оплате провайдер, зависит от выбора инструментов, формата запроса и кэша. Разницу в токенах для каждого изменения можно получить по `/api/v1/changes/<id>/cost`, а `histor tool-cost check` позволяет проверять бюджет в CI.

**Скачать данные.** Раз в неделю всё, что видит журнал, выкладывается файлами на [histor.modelmarket.dev/datasets/](https://histor.modelmarket.dev/datasets/): каждый сервер из реестра, каждый показанный им набор инструментов, каждое записанное изменение и сканы WARDEN. Формат — JSON Lines (gzip) и манифест, подписанный ключом журнала; лицензия на подборку — CC BY 4.0. README каждого снимка описывает поля и показывает загрузку в pandas или DuckDB ([histor/dataset.py](histor/dataset.py)). Тот же набор есть на [Hugging Face](https://huggingface.co/datasets/alexar76/histor-mcp-tool-definitions); цифру цитируйте по DOI версии того снимка, на котором она посчитана (у каждого архивного снимка свой, список на странице датасетов); [doi:10.5281/zenodo.23512759](https://doi.org/10.5281/zenodo.23512759) обозначает все снимки и открывает самый новый.

**Сверки с другими наблюдателями.** HISTOR сверяет свои записи с другими сервисами, которые читают те же серверы, — с CrawlCheck, ScraperWatch, MCP Transparency Log, heldfast и mcpwatch, каждый день — и публикует каждую сверку вместе с расхождениями на [histor.modelmarket.dev/datasets/peers/](https://histor.modelmarket.dev/datasets/peers/). Наблюдатели — один список в настройках, новый добавляется одной записью: [docs/cross-check.ru.md](docs/cross-check.ru.md). Все, кто сверяется с HISTOR, включая свидетелей и реализации: [docs/who-checks.ru.md](docs/who-checks.ru.md).

**Признаки поведения плательщиков.** Команда `histor payer-audit` (с версии 0.4.1)
проверяет receipts в Base USDC и показывает основания для оценки поведения кошельков, сохраняя
суммы платежей и категорию unknown. Ей не нужны производственная база или кошелёк:
[docs/payer-audit.md](docs/payer-audit.md).

## Быстрый старт

```bash
cd histor
npm ci --prefix scanner                     # the WARDEN sidecar (node >= 20)
uv sync --extra dev --project .
HISTOR_CRAWL_LIMIT=40 uv run --project . python -m histor crawl   # observe 40 endpoints
uv run --project . python -m histor serve   # desk + API on :9490 (SQLite under ./data)
```

В продакшене используется Postgres, и с `HISTOR_PROFILE=prod` сервис без него не запускается:

```bash
HISTOR_POSTGRES_PASSWORD=… HISTOR_OPERATOR_TOKEN=… HISTOR_PUBLIC_BASE=https://histor.example \
  docker compose -f docker-compose.yml -f docker-compose.postgres.yml up -d
```

Изменения схемы — нумерованные миграции (`python -m histor migrate up|status`), которые
применяются до того, как сервис начинает слушать порт; см. [docs/operations.ru.md](docs/operations.ru.md).

## Спросить журнал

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

Все эндпоинты описаны в [docs/api.ru.md](docs/api.ru.md). Как провести аудит журнала, не доверяя
HISTOR, — в [docs/log.ru.md](docs/log.ru.md); сам формат (вход листа, дерево, подписанная голова, правило проверки) — спецификация [docs/spec/transparency-log.md](docs/spec/transparency-log.md) (краткое содержание: [docs/spec/README.ru.md](docs/spec/README.ru.md)) с нормативными векторами в [test-vectors/](test-vectors/). Внутреннее устройство — в [docs/architecture.ru.md](docs/architecture.ru.md).

### Результаты по пакетам в формате SARIF; журналы других проектов

```bash
histor sarif pypi:geoproje-mcp > geoproje.sarif   # подписанный ответ HISTOR о пакете в формате SARIF 2.1.0
```

`histor sarif npm:<имя>|pypi:<имя>` превращает подписанный ответ проверки HISTOR в SARIF 2.1.0 для реестра, который
записывает результаты других инструментов к дайджесту артефакта (сделано для `canari-ingest-sarif` из Canari).
Команда проверяет подпись ответа и называет артефакт только там, где он однозначен: tarball npm, сверенный с
`dist.integrity` и захешированный SHA-256, или wheel `*-none-any` из PyPI; иначе отказывается. Совпадения с шаблонами
и то, что пакет делал в песочнице, становятся результатами с `security-severity`; совпадение уровня `advise` остаётся
ниже 7.0. Совпадение — повод прочитать определение, а не установленный факт.

HISTOR также проверяет журналы прозрачности других проектов. Раз в день он скачивает весь журнал Canari,
пересчитывает каждую подписанную вершину дерева и проверяет, что вчерашняя копия — начало сегодняшней; с 6 декабря
2026 года свидетель HISTOR ставит соподпись под контрольными точками Canari после доказательства согласованности.
Отчёт: https://histor.modelmarket.dev/peer-logs/canari/ — код в монорепозитории aicom, `scripts/ops/peer-log-witness`.

## Тесты

```bash
make test          # unit tests; set HISTOR_TEST_DATABASE_URL to run each storage test on Postgres too
make integration   # real sockets: a loopback registry and MCP servers, uvicorn, the real WARDEN sidecar
```

Бейджи тестов и покрытия показывают результаты модульных тестов с последнего деплоя
[Pages](https://github.com/alexar76/histor/actions/workflows/pages.yml). Результаты линтера,
тестов на Postgres, интеграционных тестов и проверки Docker для конкретного коммита смотрите
в [CI](https://github.com/alexar76/histor/actions/workflows/ci.yml). Бейджи журнала запрашивают данные у работающего сервиса.

## Идентичность ERC-8004

HISTOR — агент ERC-8004 [`96683` в сети Base](https://8004scan.io/agents/base/96683),
зарегистрированный 2026-10-01 в каноническом IdentityRegistry `0x8004A169…a432`; владелец —
кошелёк оператора AIMarket `0x1218ff36…Ad0a`. Его
[файл регистрации](https://modelmarket.dev/.well-known/erc-8004/histor.json) перечисляет
веб-страницу, размещённый эндпоинт `histor-check` и `did:key`, которым подписывается каждая метка,
так что подпись метки можно связать с зарегистрированным агентом. Транзакции и как их проверить:
[Идентичности ERC-8004](https://github.com/alexar76/aicom/blob/main/docs/erc-8004-identities.ru.md).

## Место в экосистеме

| Компонент | Роль |
|---|---|
| [WARDEN](https://github.com/alexar76/warden) | проверяет определения инструментов при подключении, на стороне клиента |
| **HISTOR** | публично помнит, что объявляли серверы |
| [THEMIS](https://github.com/alexar76/themis) | допускает capability при публикации в Hub |
| [AIMarket Hub](https://modelmarket.dev) | держит `histor.check@v1` в каталоге |
| [AWR](https://github.com/alexar76/aicom/tree/main/awr) | формат подписанного документа, в котором выпускается каждая метка |

> [Цикл контроля качества WARDEN: MOMUS → AI-Factory → SKOPOS → общий нод-агент → деплой](https://github.com/alexar76/momus/blob/main/docs/quality-cycle.ru.md).

## Лицензия

MIT — см. [LICENSE](LICENSE). Часть [экосистемы AIMarket](https://ecosystem.modelmarket.dev/).
