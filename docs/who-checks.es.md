# Quién contrasta con HISTOR

[English](who-checks.md) · [Русский](who-checks.ru.md) · [Español](who-checks.es.md) · [Français](who-checks.fr.md) · [中文](who-checks.zh.md)

Un registro vale lo que pueden encontrar quienes lo comprueban. Esta página reúne a las partes externas que contrastan
sus propios datos con HISTOR, cofirman su registro, implementan su digest o lo nombran en su trabajo. Cada fila enlaza
a su propia publicación, para leer la afirmación donde la hicieron. Figurar aquí no dice nada de lo que piensan de
HISTOR. Actualizado el 2026-12-09.

## Observadores que contrastan sus lecturas con las de HISTOR cada día

Cada uno lee por su cuenta los servidores del registro de MCP. HISTOR compara ambos registros a diario y publica cada
contraste, desacuerdos incluidos, en https://histor.modelmarket.dev/datasets/peers/ ([método](cross-check.es.md)).

| Observador | Qué publica | Contrastado desde |
|---|---|---|
| [CrawlCheck](https://crawlcheck.io/spec/mcp-lockfile) | digests de conjuntos de herramientas (su `jcs_v1` es el digest MTL/1) | 2026-11-07 |
| [ScraperWatch](https://scraperwatch.com/mcp-changes/) | cambios campo a campo en las definiciones de herramientas | 2026-11-01 |
| [MCP Transparency Log](https://github.com/yassinht/mcp-transparency-log) | digests de los servidores remotos del registro | 2026-11-27 |
| [heldfast](https://github.com/rufat325/heldfast-feed) | huellas por herramienta | 2026-11-27 |
| [mcpwatch](https://www.mcpwatch.io) | digests calculados con la implementación de referencia ([pidió entrar](https://github.com/alexar76/histor/issues/15)) | 2026-12-09 |

Cuando HISTOR no puede leer un servidor porque su robots.txt no lo permite, las lecturas de los demás observadores son
las únicas que hay. La página del servidor las muestra como suyas, no de HISTOR, y `/api/v1/stats/robots` cuenta esos
servidores.

## Testigos que cofirman el registro de HISTOR

HISTOR envía cada nuevo checkpoint de su registro a testigos externos (C2SP tlog-witness). Un testigo solo cofirma un
checkpoint que extiende el que ya tiene, así que un registro que reescribe su historia es rechazado. El 8 de diciembre
de 2026 ocurrió, y lo rechazaron (registro: `artifacts/histor-host-move-2026-12-08` en el repositorio aicom). El último
checkpoint cofirmado: https://histor.modelmarket.dev/api/v1/log/checkpoint/cosigned

| Testigo | |
|---|---|
| witness.stagemole.eu | cofirma |
| markovianprotocol.com/witness | cofirma |
| staging.witness.transparency.goog/ring-any-bells (Google, staging) | cofirma, dos claves |
| crawlcheck.io/witness | cofirma |
| witness.navigli.sunlight.geomys.org | cofirma |
| krabbel.ct.ipng.ch | cofirma |
| witness.gdbsecurity.com | no cofirma desde el 2026-12-08: guarda un checkpoint de la historia que HISTOR abandonó ese día |

HISTOR, a su vez, comprueba cada día otro registro: el de Canari (https://histor.modelmarket.dev/peer-logs/canari/).

## Implementaciones del digest

El digest del conjunto de herramientas ([mcp-tool-set-digest/1](https://github.com/alexar76/mcp-tool-set-digest), MTL/1 en
las etiquetas de HISTOR) es el valor que comparan todos los anteriores.

- Una implementación independiente en Node de bcrypto0 coincide en todos los vectores de prueba ([informe](https://github.com/alexar76/mcp-tool-set-digest/issues/1)).
- mcpwatch usa la implementación de referencia y pasa los 93 vectores en su CI ([histor#15](https://github.com/alexar76/histor/issues/15)).
- El lockfile de CrawlCheck guarda el mismo valor como `jcs_v1.tools_sha256`; comprobado el 2026-11-07 con sus vectores
  y seis conjuntos de herramientas ([cross-check.es.md](cross-check.es.md)).
- El archivo lock de WARDEN lo guarda como `mtlDigest`; el 2 y el 9 de diciembre de 2026 coincidió con el lock de
  CrawlCheck en cada servidor que ambos habían leído.

## Especificaciones y propuestas que nombran HISTOR o su digest

- **AMEP**, vinculación con MCP, sección 4.1: la definición en la que se apoyó una interpretación se nombra por sus
  digests por herramienta de mcp-tool-set-digest/1, y las etiquetas de HISTOR se citan por ID ([stafordtituss/amep#109](https://github.com/stafordtituss/amep/pull/109), fusionado el 2026-12-07).
  La página de evidencias de AMEP cita HISTOR y WARDEN ([amep#131](https://github.com/stafordtituss/amep/pull/131)).
- **AAIF, grupo de seguridad y privacidad**, guía de buenas prácticas: un ejemplo de `readOnlyHint` que cambió mientras
  la herramienta seguía escribiendo, a partir de los registros de HISTOR ([aaif/wg-security-and-privacy#58](https://github.com/aaif/wg-security-and-privacy/pull/58), abierto).
- **A2A**, propuesta de extensión «Delegated Authority Evidence»: cita los registros de llamadas de WARDEN entre las
  implementaciones que ya emiten la evidencia que lee ([a2aproject/A2A#2585](https://github.com/a2aproject/A2A/issues/2585), abierta).
- **OWASP Agentic-Evidence**: el ADR-0016 da a un digest de descriptor un perfil con nombre (fusionado el 2026-12-06
  como Proposed); la discusión cita MTL/1 entre los perfiles externos ([OWASP/Agentic-Evidence#4](https://github.com/OWASP/Agentic-Evidence/issues/4)).

## Herramientas que preguntan a HISTOR

- «MCP tool check» de minia2a.uk envía una lista de herramientas a `/api/v1/check` de HISTOR y muestra la respuesta.
- El README de un servidor puede llevar la insignia de HISTOR; `viveka-oracle` de Homo Universalis la lleva, y los
  directorios que muestran el README la llevan consigo.

## Cómo figurar aquí

Un observador que publica digests MTL/1 necesita una entrada en la lista de HISTOR ([cross-check.es.md](cross-check.es.md),
«Añadir un observador»); abre un issue en https://github.com/alexar76/histor . Igual el operador de un testigo que quiera
los checkpoints de HISTOR, o un proyecto que nombra HISTOR y falta aquí.
