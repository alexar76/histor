# Кто сверяется с HISTOR

[English](who-checks.md) · [Русский](who-checks.ru.md) · [Español](who-checks.es.md) · [Français](who-checks.fr.md) · [中文](who-checks.zh.md)

Запись стоит столько, сколько могут найти те, кто её проверяет. Здесь перечислены сторонние участники, которые
сверяют свои данные с HISTOR, подписывают его журнал, реализуют его дайджест или называют его в своей работе. Каждая
строка ведёт на их собственную публикацию, чтобы утверждение можно было прочитать там, где они его сделали. Место в
этом списке ничего не говорит о том, что они думают о HISTOR. Обновлено 2026-12-09.

## Наблюдатели, которые каждый день сверяют свои чтения с HISTOR

Каждый читает серверы реестра MCP сам. HISTOR ежедневно сравнивает две записи и публикует каждую сверку вместе с
расхождениями: https://histor.modelmarket.dev/datasets/peers/ ([метод](cross-check.ru.md)).

| Наблюдатель | Что публикует | Сверка с |
|---|---|---|
| [CrawlCheck](https://crawlcheck.io/spec/mcp-lockfile) | дайджесты наборов инструментов (его `jcs_v1` — это дайджест MTL/1) | 2026-11-07 |
| [ScraperWatch](https://scraperwatch.com/mcp-changes/) | изменения определений инструментов по полям | 2026-11-01 |
| [MCP Transparency Log](https://github.com/yassinht/mcp-transparency-log) | дайджесты наборов инструментов удалённых серверов реестра | 2026-11-27 |
| [heldfast](https://github.com/rufat325/heldfast-feed) | отпечатки отдельных инструментов | 2026-11-27 |
| [mcpwatch](https://www.mcpwatch.io) | дайджесты наборов инструментов, посчитанные эталонной реализацией ([попросился сам](https://github.com/alexar76/histor/issues/15)) | 2026-12-09 |

Где HISTOR не может прочитать сервер, потому что его robots.txt этого не разрешает, чтения других наблюдателей —
единственные. Страница сервера показывает их как чужие, а не как чтения HISTOR, а `/api/v1/stats/robots` считает такие
серверы.

## Свидетели, которые подписывают журнал HISTOR

HISTOR отправляет каждую новую контрольную точку журнала сторонним свидетелям (C2SP tlog-witness). Свидетель
подписывает только точку, которая продолжает уже известную ему, поэтому журнал, переписавший историю, получает отказ.
8 декабря 2026 года так и случилось, и они отказали (запись: `artifacts/histor-host-move-2026-12-08` в репозитории
aicom). Последняя подписанная точка: https://histor.modelmarket.dev/api/v1/log/checkpoint/cosigned

| Свидетель | |
|---|---|
| witness.stagemole.eu | подписывает |
| markovianprotocol.com/witness | подписывает |
| staging.witness.transparency.goog/ring-any-bells (Google, тестовый) | подписывает, два ключа |
| crawlcheck.io/witness | подписывает |
| witness.navigli.sunlight.geomys.org | подписывает |
| krabbel.ct.ipng.ch | подписывает |
| witness.gdbsecurity.com | не подписывает с 2026-12-08: у него точка той истории, от которой HISTOR в тот день отказался |

HISTOR в свою очередь каждый день проверяет чужой журнал — журнал Canari (https://histor.modelmarket.dev/peer-logs/canari/).

## Реализации дайджеста

Дайджест набора инструментов ([mcp-tool-set-digest/1](https://github.com/alexar76/mcp-tool-set-digest), в метках HISTOR — MTL/1)
и есть то значение, которое сравнивают все перечисленные выше.

- Независимая реализация на Node от bcrypto0 совпадает на всех тестовых векторах ([отчёт](https://github.com/alexar76/mcp-tool-set-digest/issues/1)).
- mcpwatch использует эталонную реализацию и прогоняет все 93 вектора в CI ([histor#15](https://github.com/alexar76/histor/issues/15)).
- Lock-файл CrawlCheck хранит то же значение как `jcs_v1.tools_sha256`; проверено 2026-11-07 на его тестовых векторах и
  шести наборах инструментов ([cross-check.ru.md](cross-check.ru.md)).
- Lock-файл WARDEN хранит его как `mtlDigest`; 2 и 9 декабря 2026 года он совпал с lock-файлом CrawlCheck для каждого
  сервера, который прочитали оба.

## Спецификации и предложения, где назван HISTOR или его дайджест

- **AMEP**, привязка к MCP, раздел 4.1: определение, на которое опиралась интерпретация, называется дайджестами
  mcp-tool-set-digest/1 по инструментам, а метки HISTOR указываются по ID ([stafordtituss/amep#109](https://github.com/stafordtituss/amep/pull/109), принят 2026-12-07).
  На странице свидетельств AMEP названы HISTOR и WARDEN ([amep#131](https://github.com/stafordtituss/amep/pull/131)).
- **AAIF, рабочая группа по безопасности и приватности**, руководство: разобранный пример `readOnlyHint`, который
  сменился, пока инструмент продолжал писать, по записям HISTOR ([aaif/wg-security-and-privacy#58](https://github.com/aaif/wg-security-and-privacy/pull/58), открыт).
- **A2A**, предложение расширения «Delegated Authority Evidence»: среди реализаций, которые уже выдают читаемые им
  свидетельства, названы записи вызовов WARDEN ([a2aproject/A2A#2585](https://github.com/a2aproject/A2A/issues/2585), открыто).
- **OWASP Agentic-Evidence**: ADR-0016 даёт дайджесту описания именованный профиль (принят 2026-12-06 со статусом
  Proposed); в обсуждении MTL/1 назван среди внешних профилей ([OWASP/Agentic-Evidence#4](https://github.com/OWASP/Agentic-Evidence/issues/4)).

## Инструменты, которые спрашивают HISTOR

- «MCP tool check» на minia2a.uk отправляет список инструментов в `/api/v1/check` HISTOR и показывает ответ.
- README сервера может нести значок HISTOR; так сделал `viveka-oracle` от Homo Universalis, и каталоги, которые
  показывают README, переносят значок вместе с ним.

## Как попасть в список

Наблюдателю, который публикует дайджесты MTL/1, нужна одна запись в списке HISTOR ([cross-check.ru.md](cross-check.ru.md),
«Добавить наблюдателя»); откройте issue на https://github.com/alexar76/histor . Так же — оператору свидетеля, которому
нужны контрольные точки HISTOR, или проекту, который называет HISTOR и которого здесь нет.
