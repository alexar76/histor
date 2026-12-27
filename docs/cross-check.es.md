# Contrastes con otros observadores

[English](cross-check.md) · [Русский](cross-check.ru.md) · [Español](cross-check.es.md) · [Français](cross-check.fr.md) · [中文](cross-check.zh.md)

Quién contrasta con HISTOR, testigos e implementaciones incluidos: [who-checks.es.md](who-checks.es.md).

HISTOR no es el único servicio que lee las listas de herramientas de los servidores del MCP Registry. Los
observadores que leen los mismos servidores de forma independiente se comprueban mutuamente: cuando discrepan, un
servidor les respondió distinto (según el cliente, la región o el momento) o uno de ellos tiene un error. HISTOR
contrasta sus registros con esos observadores según un calendario y publica cada contraste, desacuerdos incluidos,
en https://histor.modelmarket.dev/datasets/peers/.

## Los observadores

| Observador | Método | Calendario | Publicado en | Desde |
|---|---|---|---|---|
| CrawlCheck (crawlcheck.io) | resúmenes (digests) de conjuntos de herramientas | cada día, 12:00 UTC | `/datasets/peers/crawlcheck/` | 2026-11-07 |
| ScraperWatch (scraperwatch.com) | cambios por campo | cada día, 12:00 UTC | `/datasets/peers/scraperwatch/` | 2026-11-01 |
| MCP Transparency Log (yassinht/mcp-transparency-log) | resúmenes de conjuntos de herramientas, 1.000 servidores al día | cada día, 12:00 UTC | `/datasets/peers/mcp-transparency-log/` | 2026-11-27 |
| heldfast (rufat325/heldfast-feed) | huellas por herramienta, 1.000 servidores al día | cada día, 12:00 UTC | `/datasets/peers/heldfast/` | 2026-11-27 |
| mcpwatch (mcpwatch.io) | resúmenes de conjuntos de herramientas, 1.000 servidores al día | cada día, 12:00 UTC | `/datasets/peers/mcpwatch/` | 2026-12-09 |

La lista es un único archivo de configuración, `/etc/histor/peers.json` en el host (`deploy/peers.json` en este
repositorio). Su forma pública es https://histor.modelmarket.dev/datasets/peers/index.json: cada observador, su
método, fuentes y calendario, y el día más reciente contrastado. Cada día es una carpeta,
`/datasets/peers/<observador>/<AAAA-MM-DD>/`, y `latest/` apunta a la más reciente. `/datasets/xcheck-crawlcheck/`,
la dirección usada antes de que existiera la lista, lleva al mismo sitio.

## Añadir un observador

Un observador que publique resúmenes de conjuntos de herramientas MTL/1 (ver abajo) solo necesita una entrada en la
lista:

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

Una fuente es cualquier archivo que el observador publique por https con una fila por lectura de servidor: `name` (el
nombre en el registro), `endpoint`, `digest` (SRI o hex) y `read_at` (RFC 3339), en JSON, JSON Lines o CSV. El feed
de cambios de CrawlCheck se lee tal como se publica. Una fila con `digest` null y un campo `outcome` indica que el
observador no pudo leer ese servidor. `histor-peers.timer` ejecuta cada día todas las entradas
(`deploy/peers_check.sh`, `histor/peers.py`); véase [operations.es.md](operations.es.md). Un observador con un registro de cambios por campo en el formato de ScraperWatch se añade con el método `field-diff` y los parámetros que muestra la entrada de ScraperWatch en `deploy/peers.json`.

Una fuente que lista todo el registro, y no solo sus cambios, se compara por partes diarias. Con `"max_rows": 1000`
en su entrada, un archivo de N filas se divide en ceil(1,1 × N / 1000) partes según el SHA-256 de `name`, un salto de línea
y `endpoint` (los ocho primeros bytes, big-endian, módulo el número de partes), y cada día se compara la parte cuyo
número es el ordinal del día módulo el número de partes. Cada servidor vuelve una vez en ese número de días; el
informe indica qué parte se comparó y cualquiera puede recalcular qué filas la forman. Cada fila comparada es una
petición a la API de HISTOR, por eso la parte está acotada.

## Método: resúmenes de conjuntos de herramientas

Es el resumen del conjunto de herramientas de MTL/1 ([labels.es.md](labels.es.md)). Para cada herramienta: `name`,
`description` (`""` si falta), `inputSchema` (`{}` si falta) y `outputSchema` solo cuando el servidor envió un
objeto; herramientas ordenadas por nombre en unidades de código UTF-16; JSON canónico según RFC 8785; SHA-256 escrito
como cadena SRI. En su especificación de lockfile, CrawlCheck lo llama `jcs_v1.tools_sha256`
(https://crawlcheck.io/spec/mcp-lockfile). Comprobado el 7 de noviembre de 2026: los dos vectores de prueba de
CrawlCheck, seis conjuntos de los registros de HISTOR calculados por el servicio de CrawlCheck y el propio servidor de
CrawlCheck dan resúmenes iguales en ambos lados.

Ambos servicios incluyen `annotations`, `title` e `icons` en un resumen de extras separado. El 7 de noviembre de 2026,
[CrawlCheck informó](https://github.com/modelcontextprotocol/registry/issues/82) de 30 coincidencias en los extras,
entre ellas `sha256-G44DGgW7…` para crawlcheck.io/mcp. El resultado se refiere a esas lecturas. Las comparaciones de
extras dependen de la codificación y los límites de almacenamiento. La ejecución diaria compara solo el resumen del
conjunto de herramientas, porque ninguna de las fuentes lleva un resumen de extras.

Cada fila publicada por el observador se compara con el historial de HISTOR para ese servidor (`/api/v1/servers/<id>`):

| Veredicto | Significado |
|---|---|
| `agree` | el resumen de HISTOR en el momento de la otra lectura es el mismo (entre dos lecturas de HISTOR, vale cualquiera de las dos) |
| `agree_nearby` | no es el que HISTOR tenía en ese momento, pero HISTOR lo vio dentro de la ventana: el servidor cambió entre las lecturas |
| `agree_other_revision` | no es un resumen del registro de HISTOR dentro de la ventana, pero es exactamente el conjunto que HISTOR leyó del servidor tras `initialize` (`otherRevision` en el registro del servidor): el servidor da otras definiciones a un cliente que abre con el saludo que a uno que envía 2026-07-28, y los dos observadores preguntaron de forma distinta. HISTOR guarda la última lectura de ese tipo, no una hecha en el momento de la otra lectura |
| `differ_numbers_only` | distintos, pero cada cambio de este servidor que HISTOR vio dentro de la ventana solo sustituyó números en las descripciones de herramientas: un contador vivo, como el tamaño del catálogo de una pasarela, y las dos lecturas cayeron entre dos de sus pasos. Se juzga con los cambios registrados por HISTOR; si falta un cambio de la ventana o sustituyó otra cosa, la fila queda `disagree` |
| `differ_other_revision` | distintos, y la fila nombra la revisión del protocolo en la que se leyó (`protocol_version`), que no es la de la lectura de HISTOR en ese momento; HISTOR no tiene una lectura en la revisión de la fila con la que compararla. El servidor puede dar otras definiciones según la revisión, y nada aquí distingue eso de una diferencia real, así que la fila no cuenta como desacuerdo |
| `disagree` | HISTOR tenía resúmenes dentro de la ventana y nunca este |
| `histor_no_digest` | HISTOR no tiene resumen del servidor dentro de la ventana (no lo leyó, o una lista que MTL/1 no puede resumir), o su intento en el momento de la otra lectura no dio ninguno (robots.txt prohíbe la dirección, un error) y no tiene uno posterior dentro de la ventana: el que guarda es anterior |
| `histor_robots` | como `histor_no_digest`, y la razón es el robots.txt del servidor: prohíbe la dirección a HISTOR o no responde (RFC 9309 dice entonces que se suponga prohibida). HISTOR no toca ese servidor, así que la lectura del otro observador es la única que hay; la fila guarda la regla que HISTOR registró (`robots`). Desde 2026-12-09; antes estas filas contaban como `histor_no_digest` |
| `histor_out_of_reach` | la lectura es anterior al historial que HISTOR devuelve para el servidor, así que no se comparó (solo en un HISTOR sin la forma `?at=`, véase abajo) |
| `not_listed` | HISTOR no registra este nombre y esta dirección |
| `theirs_no_digest` | el otro observador no pudo leer la lista (`digest` es null y `outcome` dice por qué) |
| `bad_row` | falta un campo o no se puede leer |

Dos añadidos del 1 de diciembre de 2026, de la conversación en [histor#13](https://github.com/alexar76/histor/issues/13). Una fuente puede dar a cada fila `protocol_version`, la revisión de MCP que el servidor eligió para esa lectura (MCP Transparency Log lo hace desde el 2 de diciembre); el informe lleva entonces `protocol` con ambas revisiones. Y el informe cuenta las filas `disagree` por host de la dirección (`disagree_by_host`, hosts con dos o más): una pasarela que sirve muchas entradas desde un mismo host y las cambia todas a la vez queda en una línea, no en decenas de servidores sin relación.

Cada fila `disagree` muestra las versiones disponibles para la comparación. En `protocol`, `theirs` es la versión de MCP que el servidor seleccionó para el otro observador, `histor` es la versión de la lectura de HISTOR y `theirs_requested` es la versión que solicitó el otro observador si la publica. Por ejemplo, el campo de entrada `protocol` de mcpwatch recoge la versión solicitada en `initialize`. Solo la versión negociada puede afectar a la comparación de los digests. Si se desconoce, se indica con `null` en JSON y `unknown` en Markdown.

La página del servidor (`/api/v1/servers/<id>`) lleva las 400 lecturas más recientes; para un servidor leído cada media
hora son unos ocho días. El feed de CrawlCheck da también la lista anterior a cada cambio, leída a veces semanas antes.
Una fila cuya ventana empieza antes de la lectura más antigua de una página llena se juzga con
`/api/v1/servers/<id>?at=<read_at>`, que devuelve la cronología alrededor de ese momento (hasta 200 lecturas a cada
lado), y en `labelsAt` las etiquetas que hablan por él ([labels.es.md](labels.es.md)). Hasta el 28-11-2026 esas filas se juzgaban solo con las lecturas más recientes: del 7 al 28 de noviembre eso
publicó 11 filas `disagree` y 172 `histor_no_digest` para lecturas con las que HISTOR coincidía, y ocultó 3 `disagree`
reales. Una petición que falla en la conexión o con 502, 503 o 504 se repite tras 2, 10, 30 y 60 segundos, para que un
reinicio del servicio durante una ejecución no la haga fallar.

Un evento del feed de CrawlCheck nombra una sola dirección, la que tiene la ficha en el momento del evento, y lleva
además el resumen anterior al cambio con la hora de esa lectura previa. Si la ficha del registro pasó a otra dirección
entre las dos lecturas, la lectura previa se hizo en la antigua. Esa fila se omite cuando el feed contiene la misma
lectura como el «después» de su propio evento; si no, y si no coincide en la dirección que nombra el evento, se juzga
también en las otras direcciones de la ficha, y una coincidencia se informa como `agree` con `endpoint_then`, que
nombra la dirección. Hasta el 28-11-2026 la lectura previa se ponía siempre junto a la dirección nueva: dos de los
desacuerdos publicados del 7 al 28 de noviembre eran lecturas así (com.evidentagents/reviews y com.odilelabs/gate).

La ventana, de 24 horas por defecto, hace falta porque algunos servidores cambian su lista en cada lectura: el 7 de
noviembre, cuatro de los siete servidores probados obtenían un resumen nuevo cada 30 minutos aproximadamente. Dos
observadores entonces solo coinciden «cerca».

Para CrawlCheck la ejecución lee dos fuentes: su feed público de cambios (https://crawlcheck.io/api/v1/mcp/changes,
los 500 eventos más recientes, unos dos días y medio, por eso la ejecución es diaria) y su lista compartida semanal
de 30 servidores, releída cada lunes antes de las 11:30 UTC (https://crawlcheck.io/data/xcheck/histor/latest.jsonl,
ediciones fechadas con una declaración firmada al lado). La carpeta de cada día guarda, por fuente, el archivo tal
como se leyó (`<fuente>.input.*`), la comparación (`<fuente>.report.json`, `<fuente>.report.md`) y `SHA256SUMS`.

Para ejecutar el contraste uno mismo, con Python 3.11 o posterior y sin instalar nada:

```bash
python3 scripts/xcheck_digests.py https://crawlcheck.io/data/xcheck/histor/latest.jsonl --out report.json --md report.md
```

Código de salida 0: ningún `disagree`; 1: al menos uno; 2: no se pudo leer la entrada.

Primeros resultados, 7 de noviembre de 2026: la primera edición de la lista compartida (sha256 `9271b8ac…`), 30
servidores, 30 `agree`; el feed de cambios, 16 filas con el resumen, 15 `agree`, 1 `histor_no_digest`, 0 `disagree`.

## Método: huellas por herramienta

heldfast (https://github.com/rufat325/heldfast) fija cada herramienta por separado, no la lista entera. Su resumen de
herramienta ([LOCK.md](https://github.com/rufat325/heldfast/blob/main/docs/LOCK.md)) es el SHA-256 de RFC 8785 sobre
`name`, `title`, `description`, `input_schema`, `annotations`, `output_schema` (se omite si está vacío) e `icons` (se
omite si está vacío). Su fuente pública, https://github.com/rufat325/heldfast-feed, guarda un archivo por servidor.
Para un servidor alojado es `state/remote__<nombre en el registro>.json`, con el endpoint (`url`), la hora de la
lectura que produjo la lista (`published`), la huella de cada herramienta (`tools`) y, si una lectura posterior falló,
`attempted`. HISTOR calcula las mismas huellas a partir de lo que guardó, títulos y anotaciones incluidos
(`/api/v1/servers/<id>/fingerprints?format=heldfast`), así que se comparan herramienta por herramienta, sin
conversión por ninguna de las dos partes (`histor/fingerprint_xcheck.py`).

Cada ejecución lista la carpeta en el commit al que apunta `main` en ese momento y guarda ese commit en el informe. Hay
unos 44.000 archivos, así que con `"max_rows": 1000` cada día se compara una parte, elegida por el SHA-256 del nombre
del archivo con la regla de arriba: cada servidor vuelve a compararse cada 49 días aproximadamente. La carpeta de cada
día guarda los archivos tal como se leyeron (`state.input.jsonl`), la comparación (`state.report.json`,
`state.report.md`) y `SHA256SUMS`.

La ruta da el conjunto de herramientas actual de HISTOR: sin cambios desde `unchangedSince`, leído por última vez en
`lastObserved`. Los títulos y las anotaciones pueden cambiar mientras el conjunto sigue igual, así que para un servidor
con huellas distintas se consulta una vez más su registro (`/api/v1/servers/<id>`) para obtener su último cambio de
títulos o anotaciones.

| Veredicto | Significado |
|---|---|
| `agree` | todas las huellas que calculan ambas partes coinciden, y ambas listan las mismas herramientas |
| `disagree` | distintas, aunque HISTOR leyó este conjunto, con títulos y anotaciones, antes y después de la lectura de heldfast |
| `changed_after` | distintas, y el conjunto actual de HISTOR o sus títulos y anotaciones son posteriores a la lectura de heldfast: el servidor cambió entre medias |
| `read_after` | distintas, y heldfast leyó después de la última lectura correcta de HISTOR: el servidor puede haber cambiado desde entonces |
| `histor_no_extras` | HISTOR leyó este conjunto antes de guardar títulos y anotaciones, así que no puede calcular la huella |
| `histor_no_toolset` | HISTOR lista el servidor pero no tiene conjunto de herramientas para él |
| `not_listed` | HISTOR no lista este nombre y endpoint |
| `theirs_no_tools` | el archivo de heldfast no lista herramientas; se conserva su `attempted.why` (por ejemplo, HTTP 401) |
| `bad_row` | falta un campo o el archivo no se pudo leer |

Las herramientas cuyos títulos o anotaciones HISTOR no pudo guardar (por encima de sus límites de tamaño) se omiten en
ambos lados y se listan.

Primeros resultados publicados, 2026-11-27 (fuente en el commit `0b36265b`, parte 48 de 49, 897 servidores): 427 `agree` (5.678 herramientas), 0 `disagree`, 57 `changed_after`, 37 `read_after`, 8 `histor_no_extras`, 21 `histor_no_toolset`, 10 `not_listed`, 337 `theirs_no_tools` (262 de ellos HTTP 401). En 33 de las 37 filas `read_after` el robots.txt del servidor prohíbe el endpoint, así que HISTOR no lo lee desde que empezó a respetar robots.txt (RFC 9309) el 2026-11-02, y heldfast sí.

## Método: cambios por campo

ScraperWatch publica un registro diario de cambios de herramientas en un panel fijo de endpoints remotos, como rutas
JSON con valores antiguos y nuevos. Cada día HISTOR contrasta el día más reciente de ese registro en ambos sentidos:
cada cambio de su registro frente a los registros de HISTOR ruta por ruta, y cada cambio de HISTOR en su panel que su
registro no recoge, con su motivo (`histor/peer_xcheck.py`, [operations.es.md](operations.es.md)). Lee la base de datos de HISTOR, así que se ejecuta en su propio contenedor con la configuración de la base. Sus
parámetros (direcciones del registro y del panel, agente de robots.txt, hora y primera ejecución) están en su entrada
de la lista. Hasta el 7 de noviembre de 2026 se ejecutaba cada semana, tras la exportación del dataset.

## Testigos

Siete testigos cofirman los checkpoints de HISTOR (c2sp.org/tlog-witness, cosignature/v1). HISTOR envía su checkpoint
a cada uno cada 15 minutos, 96 peticiones al día, por debajo de las 144 al día (`qpd`) con las que se listó el
registro; a un testigo que responde 429 se le deja en paz el tiempo que indique su `Retry-After`, o seis horas. El registro está en la lista staging de la witness network `log-list-10qps-4klogs.1`
(witness-network.org todavía no tiene lista de producción); seis de los testigos lo toman de esa lista y CrawlCheck
lo configuró directamente. Mullvad, Markovian y TrustFabric cofirman desde 2026-11-04, CrawlCheck desde 2026-11-07,
GDB Security, Geomys e IPng desde 2026-11-19.

| Testigo | Operador | vkey |
|---|---|---|
| `witness.stagemole.eu` | Mullvad VPN AB | `witness.stagemole.eu+67f7aea0+BEqSG3yu9YrmcM3BHvQYTxwFj3uSWakQepafafpUqklv` |
| `markovianprotocol.com/witness` | Markovian Protocol | `markovianprotocol.com/witness+41b8827f+BJKLl8rBYM0oUxSaWh9rjTldTprEpYj/SWVIGgacA9XC` |
| `staging.witness.transparency.goog/ring-any-bells` | TrustFabric | `staging.witness.transparency.goog/ring-any-bells+2e1a8dc9+BG5JTpLc3FJtwzgh1Uv+Qelz9qeOH2bfWjS1s0s+y4rL` |
| `crawlcheck.io/witness` | CrawlCheck | `crawlcheck.io/witness+f6b056e2+BCYE6WcaJVekqxEETT9IF/pKvxP7yZM6dLW65YDWpQpE` |
| `witness.gdbsecurity.com` | GDB Security | `witness.gdbsecurity.com+a1398f73+BAbIijGonVIk3ikDac+KKlSm1ELHOzcddhjjB6zB4BNf` |
| `witness.navigli.sunlight.geomys.org` | Geomys | `witness.navigli.sunlight.geomys.org+a3e00fe2+BNy/co4C1Hn1p+INwJrfUlgz7W55dSZReusH/GhUhJ/G` |
| `krabbel.ct.ipng.ch` | IPng Networks GmbH | `krabbel.ct.ipng.ch+4b10dbd8+BO4sLOtnhktlqMCejDx9C5LDd+/xZxbmBb6BP9ZD2Def` |

El checkpoint más reciente, https://histor.modelmarket.dev/log/checkpoint, lleva solo la firma del registro, porque
los testigos aún no han visto ese tamaño. Un checkpoint que los testigos cofirmaron se sirve con sus líneas en
`/api/v1/log/checkpoint/<tamaño>`, por ejemplo https://histor.modelmarket.dev/api/v1/log/checkpoint/2836615 (firma del registro y siete cofirmas). El más reciente de esos checkpoints está siempre en https://histor.modelmarket.dev/api/v1/log/checkpoint/cosigned (su tamaño en la cabecera `Histor-Tree-Size`): pruebe una entrada contra ese tamaño. El agente de HESTIA `histor.witnessed@v1` lo hace para un conjunto de herramientas. Cada línea se verifica con
la vkey del testigo de la tabla. TrustFabric, Geomys e IPng tienen además claves ML-DSA; HISTOR guarda solo las cofirmas Ed25519.
