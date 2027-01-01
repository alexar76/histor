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
  <strong>HISTOR</strong> (ἵστωρ, «quien sabe porque lo vio») — un registro de transparencia público de las definiciones de herramientas MCP<br>
  Lo que anunció cada endpoint MCP remoto del registro oficial · cuándo cambió · firmado, añadido al registro, auditable
</p>

<p align="center">
  <a href="README.md">English</a> ·
  <a href="README.ru.md">Русский</a> ·
  <a href="README.es.md"><b>Español</b></a> ·
  <a href="README.fr.md">Français</a> ·
  <a href="README.zh.md">中文</a>
</p>

<!-- histor-try -->
**Pruébalo.** Pregunta al registro público qué ha visto en un servidor MCP remoto. Sin cuenta ni clave; solo necesitas `curl` y `jq`:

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

Esa fue la respuesta del 15 de noviembre de 2026. La respuesta completa está firmada con Ed25519 e incluye la cabeza actual del árbol del registro; envía tu propio resultado de `tools/list` para compararlo con lo que observó HISTOR ([API](docs/api.es.md)).
<!-- /histor-try -->

<!-- star-line -->
Código, incidencias y versiones: [github.com/alexar76/histor](https://github.com/alexar76/histor). Si HISTOR te ha sido útil, una estrella allí ayuda a que otras personas lo encuentren.
<!-- /star-line -->

**En vivo:** [histor.modelmarket.dev](https://histor.modelmarket.dev) ·
**Sitio:** [alexar76.github.io/histor](https://alexar76.github.io/histor/) ·
**Capacidades:** `histor.check@v1` · `histor.server@v1` · `histor.changes@v1` · `histor.changes_by_date@v1` ·
**Puerto:** `9490`

[Compara las herramientas entre fechas sin un hash previo.](docs/changes-by-date.md) `histor_changes_by_date` · `POST /api/v1/changes-by-date`

0.14.42 · [Busca un argumento por operación y por cambio de tipo.](docs/changes-by-date.md#find-a-change-to-an-input-argument) `argument` · `operation` · `fromType` · `toType`

**[Investigación y adopción](https://histor.modelmarket.dev/datasets/research/es.html)**

- En [ToolVisor](https://arxiv.org/abs/2612.17637), investigadores de **Microsoft** citan los datos de HISTOR sobre
  la frecuencia con que cambian las definiciones de las herramientas MCP (diciembre de 2026, [referencia 5](https://arxiv.org/pdf/2612.17637v1#page=13)).
- En [The Name Is Not the Tool](https://arxiv.org/abs/2612.25397), investigadores de **Meta** citan y utilizan
  la instantánea de HISTOR del 20 de octubre de 2026 para estudiar qué ocurre cuando una herramienta cambia
  pero conserva su nombre y el permiso del usuario (diciembre de 2026, [referencia 50](https://arxiv.org/pdf/2612.25397v1#page=13)).
- En [Written Under Policy, Executed Later](https://arxiv.org/abs/2612.30297), el mismo grupo de **Meta**
  cuenta los 38 126 servidores de esa instantánea para estimar cuántos declaran herramientas que escriben archivos
  en la máquina del desarrollador (diciembre de 2026, [referencia 11](https://arxiv.org/pdf/2612.30297v1#page=12)).
- [RugSnare](https://github.com/Paraphern/rugsnare/blob/eb14ab2920b413165045b110534ce028bc84d505/docs/research/meta-replay-2026-12.md#a-return-in-the-public-record),
  una de las defensas que reprodujo Meta, prueba sus aprobaciones con una herramienta que reaparece, tomada de los
  datos de HISTOR, y enlaza una observación firmada de HISTOR sobre su propia versión.

[Publicaciones y BibTeX de cada instantánea](https://histor.modelmarket.dev/datasets/cite/#works)

## El problema, en un párrafo

Un servidor MCP puede superar su revisión con descripciones de herramientas inofensivas y cambiarlas
más tarde: una frase nueva en una descripción es todo lo que necesita una inyección de prompt, y su
cliente se la pasará al modelo sin volver a preguntarle. MCP no tiene direccionamiento por contenido
para las definiciones de herramientas, el registro oficial de MCP verifica espacios de nombres y no
contenidos, y un escáner en su portátil solo ve lo que el servidor le muestra a su portátil. HISTOR
es la memoria pública que faltaba: deja constancia de lo que anunció cada servidor, lo firma y le
dice a quien pregunte si lo que recibió es lo mismo que está viendo todo el mundo.

## Qué hace

```mermaid
flowchart LR
    R["Registro oficial de MCP"] --> C["Rastreador<br/>server/discover + tools/list<br/>nunca una llamada a una herramienta"]
    C --> D["Resumen MTL/1<br/>RFC 8785 + SHA-256"]
    D --> L["Cuatro etiquetas firmadas<br/>AWR/2 · did:key"]
    W["Sidecar de WARDEN<br/>conjunto de patrones publicado"] --> L
    L --> M["Registro Merkle<br/>RFC 9162"]
    M --> S["Encabezado de árbol firmado<br/>tras cada rastreo"]
    M --> API["Panel · API · insignia · feed Atom"]
    CL["Su cliente"] -- "herramientas que recibió" --> K["/api/v1/check"]
    K -- "firmado: igual · distinto · visto antes" --> CL
    K -. "recuento voluntario de resúmenes" .-> M
```

Las [estadísticas en vivo](https://histor.modelmarket.dev/stats?lang=es) muestran los endpoints remotos del registro oficial en el último rastreo completo y el tamaño actual del índice de endpoints remotos y paquetes.

- **Lee** cada endpoint remoto del registro oficial de MCP: `server/discover` y después `tools/list` (inicialización para servidores legacy),
  recorriendo todas las páginas. No se llama a ninguna herramienta, no se instala ni se ejecuta
  nada, y las direcciones privadas se rechazan antes de abrir una conexión.
- **Lee además** una lista corta de servidores remotos populares que el registro no incluye ([`histor/curated.json`](histor/curated.json), DeepWiki entre ellos), bajo el espacio de nombres propio de HISTOR `urn:awr:mtl:1:registry:histor.modelmarket.dev/curated`, para que ninguna etiqueta atribuya una entrada de registro que no existe. Cuando un servidor así se publica en el registro, la entrada del registro sustituye a la nuestra.
- **Ejecuta paquetes de npm y PyPI** —los servidores que la gente arranca en local con `npx` o `uvx`— en un [sandbox](docs/operations.es.md#sandbox-de-paquetes): instalados sin ejecutar su código, arrancados bajo gVisor con credenciales señuelo y sin ruta hacia fuera, leídos con discovery y `tools/list` (inicialización legacy cuando sea necesaria), y luego cada herramienta llamada una vez con argumentos canario, dentro del sandbox. La traza del propio gVisor dice lo que hizo el paquete —programas lanzados, nombres consultados, señuelos abiertos— al instalarse, al arrancar y al llamar a sus herramientas. Una vez por versión publicada; una versión nueva que cambia lo que sus herramientas le dicen al modelo es un cambio en el registro, como el de cualquier endpoint.
- **Calcula el resumen criptográfico (digest)** del conjunto de herramientas exactamente como lo define [MTL/1](https://github.com/alexar76/aicom/blob/main/awr/adoption/mcp-trust-label/PROFILE.md):
  nombre, descripción, esquema de entrada y de salida, orden por unidades de código UTF-16, RFC 8785.
- **Firma** cuatro tipos de etiqueta, cada una un `VerificationVerdict` AWR/2 independiente: qué se
  observó, con qué coincidió el conjunto de patrones de WARDEN, si las definiciones cambiaron desde
  la etiqueta anterior y si el nombre figura en una lista de amenazas.
- **Añade** cada etiqueta a un registro Merkle RFC 9162 y firma un encabezado de árbol tras cada
  rastreo, de modo que una prueba de consistencia muestra que a la historia solo se le ha ido añadiendo contenido.
- **Responde** a `/check`: envíe las herramientas que recibió su cliente y obtendrá, con firma, si
  HISTOR observó ese mismo conjunto en ese endpoint, uno anterior o ninguno.

**Análisis local de actualizaciones:** seleccione dependencias y flujos, compare observaciones
guardadas y obtenga una lista de comprobaciones. Los informes y las comprobaciones admiten
`--lang ru|en|es|fr|zh`, con inglés (`en`) por defecto. [Guía](docs/upgrade-brief.es.md) ·
[ejemplo reproducible](examples/upgrade-brief/README.es.md).

## Lo que una etiqueta no dice

El perfil prohíbe las palabras «seguro», «protegido», «auditado», «certificado», «aprobado» y «de
confianza», y este README también. Una coincidencia de patrón es un motivo para leer una definición,
no un hallazgo. Tres de los cuatro métodos nunca pueden devolver `fail`; el cuarto (continuidad)
solo falla en el sentido mecánico de que dos resúmenes difieren. No se lee código fuente, no se
resuelve ningún paquete, no se observa ningún comportamiento. Un cambio se muestra como una fecha y
un diff, nunca como una acusación. Detalles: [docs/labels.es.md](docs/labels.es.md).

**Cuánto cuesta una lista de herramientas.** En la [captura del 19 de octubre de 2026](docs/tool-list-cost.es.md), HISTOR contó con `o200k_base` los nombres, las descripciones y los esquemas de entrada de todas las herramientas de 18 204 paquetes y 16 170 servidores remotos. La mediana fue de 1 272 tokens para los paquetes y de 1 328 para los servidores remotos. Los percentiles 90 fueron 8 361 y 7 425, respectivamente, y 31 paquetes superaron los 100 000 tokens. Lo que recibe el modelo y lo que cobra el proveedor depende de la selección de herramientas, el formato de la petición y la caché. Cada cambio registra la diferencia de tokens en `/api/v1/changes/<id>/cost`, y `histor tool-cost check` permite comprobar el presupuesto en CI.

**Descargar los datos.** Una vez por semana, todo lo que ve el registro se publica como archivos en [histor.modelmarket.dev/datasets/](https://histor.modelmarket.dev/datasets/): cada servidor listado, cada conjunto de herramientas que mostró, cada cambio registrado y los escaneos de WARDEN. Son JSON Lines (gzip) con un manifiesto firmado por la clave del registro; la compilación es CC BY 4.0. El README de cada instantánea describe los campos y cómo cargarlos en pandas o DuckDB ([histor/dataset.py](histor/dataset.py)). También en [Hugging Face](https://huggingface.co/datasets/alexar76/histor-mcp-tool-definitions); para citar una cifra, use el DOI de versión de la instantánea en la que se contó (cada instantánea archivada tiene el suyo, listado en la página de los conjuntos de datos); [doi:10.5281/zenodo.23512759](https://doi.org/10.5281/zenodo.23512759) designa todas y abre la más reciente.

**Contrastado con otros observadores.** HISTOR contrasta sus registros con otros servicios que leen los mismos servidores — CrawlCheck, ScraperWatch, el MCP Transparency Log, heldfast y mcpwatch, cada día — y publica cada contraste, desacuerdos incluidos, en [histor.modelmarket.dev/datasets/peers/](https://histor.modelmarket.dev/datasets/peers/). Los observadores son una lista en la configuración, y añadir uno es una entrada: [docs/cross-check.es.md](docs/cross-check.es.md). Todos los que contrastan con HISTOR, testigos e implementaciones incluidos: [docs/who-checks.es.md](docs/who-checks.es.md).

## Inicio rápido

```bash
cd histor
npm ci --prefix scanner                     # the WARDEN sidecar (node >= 20)
uv sync --extra dev --project .
HISTOR_CRAWL_LIMIT=40 uv run --project . python -m histor crawl   # observe 40 endpoints
uv run --project . python -m histor serve   # desk + API on :9490 (SQLite under ./data)
```

En producción se usa Postgres, y `HISTOR_PROFILE=prod` se niega a arrancar sin él:

```bash
HISTOR_POSTGRES_PASSWORD=… HISTOR_OPERATOR_TOKEN=… HISTOR_PUBLIC_BASE=https://histor.example \
  docker compose -f docker-compose.yml -f docker-compose.postgres.yml up -d
```

Los cambios de esquema son migraciones numeradas (`python -m histor migrate up|status`) que se
aplican antes de que el servicio empiece a escuchar; consulte [docs/operations.es.md](docs/operations.es.md).

## Consultar el registro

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

Todos los endpoints están en [docs/api.es.md](docs/api.es.md). Cómo auditar el registro sin confiar
en HISTOR se explica en [docs/log.es.md](docs/log.es.md); el formato en sí (entrada de la hoja, árbol, cabeza firmada, regla de verificación) está especificado en [docs/spec/transparency-log.md](docs/spec/transparency-log.md) (resumen: [docs/spec/README.es.md](docs/spec/README.es.md)) con vectores normativos en [test-vectors/](test-vectors/). El funcionamiento interno está en [docs/architecture.es.md](docs/architecture.es.md).

### Resultados por paquete en SARIF; registros de otros proyectos

```bash
histor sarif pypi:geoproje-mcp > geoproje.sarif   # la respuesta firmada de HISTOR sobre un paquete, en SARIF 2.1.0
```

`histor sarif npm:<nombre>|pypi:<nombre>` convierte la respuesta firmada de la comprobación de HISTOR en SARIF 2.1.0
para un registro que guarda los resultados de otras herramientas junto al resumen (digest) de un artefacto (pensado
para `canari-ingest-sarif` de Canari). Verifica la firma de la respuesta y solo nombra el artefacto cuando no hay
ambigüedad: el tarball de npm, cotejado con `dist.integrity` y resumido con SHA-256, o la wheel `*-none-any` de PyPI;
en otro caso se niega. Las coincidencias de patrones y lo que hizo el paquete en el sandbox pasan a ser resultados
con `security-severity`; una coincidencia de nivel `advise` queda por debajo de 7.0. Una coincidencia es un motivo
para leer la definición, no un hecho comprobado.

HISTOR también audita los registros de transparencia de otros proyectos. Una vez al día descarga el registro
completo de Canari, recalcula cada encabezado de árbol firmado y comprueba que la copia de ayer es un prefijo de la de
hoy; desde el 6 de diciembre de 2026 su testigo añade su cofirma a los puntos de control de Canari tras una prueba de
consistencia. Informe: https://histor.modelmarket.dev/peer-logs/canari/ — código en el monorrepositorio aicom,
`scripts/ops/peer-log-witness`.

## Pruebas

```bash
make test          # unit tests; set HISTOR_TEST_DATABASE_URL to run each storage test on Postgres too
make integration   # real sockets: a loopback registry and MCP servers, uvicorn, the real WARDEN sidecar
```

Las insignias de pruebas y cobertura muestran los resultados de las pruebas unitarias del último
despliegue de [Pages](https://github.com/alexar76/histor/actions/workflows/pages.yml). Consulta
el flujo de [CI](https://github.com/alexar76/histor/actions/workflows/ci.yml) para ver el análisis
estático y las pruebas de Postgres, integración y Docker de un commit. Las insignias del registro
consultan el servicio en vivo.

## Identidad ERC-8004

HISTOR es el agente ERC-8004 [`96683` en Base](https://8004scan.io/agents/base/96683), registrado el
2026-10-01 en el IdentityRegistry canónico `0x8004A169…a432` y propiedad de la cartera del operador
de AIMarket `0x1218ff36…Ad0a`. Su [archivo de registro](https://modelmarket.dev/.well-known/erc-8004/histor.json)
enumera la página web, el endpoint `histor-check` alojado y el `did:key` que firma cada etiqueta, de
modo que la firma de una etiqueta puede vincularse con el agente registrado. Transacciones y cómo
comprobarlas: [Identidades ERC-8004](https://github.com/alexar76/aicom/blob/main/docs/erc-8004-identities.es.md).

## Dónde encaja

| Componente | Función |
|---|---|
| [WARDEN](https://github.com/alexar76/warden) | comprueba las definiciones de herramientas al conectar, en el cliente |
| **HISTOR** | recuerda, públicamente, lo que anunciaron los servidores |
| [THEMIS](https://github.com/alexar76/themis) | admite una capacidad al publicarla en un Hub |
| [AIMarket Hub](https://modelmarket.dev) | ofrece `histor.check@v1` en el catálogo |
| [AWR](https://github.com/alexar76/aicom/tree/main/awr) | el formato de documento firmado que usa cada etiqueta |

> [Ciclo de control de calidad de WARDEN: MOMUS → AI-Factory → SKOPOS → agente de nodo compartido → despliegue](https://github.com/alexar76/momus/blob/main/docs/quality-cycle.es.md).

## Licencia

MIT — consulte [LICENSE](LICENSE). Forma parte del [ecosistema AIMarket](https://ecosystem.modelmarket.dev/).
