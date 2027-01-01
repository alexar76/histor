# API

> 🌐 [English](api.md) · [Русский](api.ru.md) · **Español** · [Français](api.fr.md) · [中文](api.zh.md)

URL base: `https://histor.modelmarket.dev`. Todo es público, sin autenticación y de solo lectura,
excepto `POST /api/v1/check` (con límite de frecuencia) y la ruta del operador. Las lecturas públicas
envían `Access-Control-Allow-Origin: *`. OpenAPI: [`/api/openapi.json`](https://histor.modelmarket.dev/api/openapi.json).

```mermaid
flowchart LR
    subgraph Read["lectura (GET, público)"]
        S["/api/v1/servers<br/>/api/v1/servers/&lt;id&gt;"]
        C["/api/v1/changes · /feed.xml"]
        L["/api/v1/labels/&lt;id&gt;<br/>/api/v1/labels/&lt;id&gt;/proof"]
        E["/api/v1/toolsets/&lt;sri&gt;<br/>/api/v1/descriptors/&lt;sri&gt;<br/>/api/v1/pattern-sets/&lt;sri&gt;<br/>/api/v1/record-sets/&lt;sri&gt;"]
        G["/api/v1/log/sth · /log/entries<br/>/log/proof/inclusion · /log/proof/consistency"]
        ST["/api/v1/stats · /stats/hosts<br/>/api/v1/badges/&lt;name&gt; · /badge/&lt;id&gt;.svg"]
    end
    subgraph Write["escritura"]
        K["POST /api/v1/check<br/>con límite de frecuencia"]
        A["POST /api/v1/admin/crawl<br/>x-histor-operator"]
        F["POST /ai-market/v2/invoke<br/>federación del Hub"]
    end
```

## Servidores

| Método | Ruta | Devuelve |
|---|---|---|
| GET | `/api/v1/servers?q=&state=&limit=&offset=` | entradas de endpoints remotos y paquetes, con `total` antes de paginar; `state` ∈ `all`, `pinned`, `changed`, `flagged`, `unobserved` (ninguna lista de herramientas leída), `undigested` (lista leída, sin digest); `q` busca en el nombre, el endpoint y el título |
| GET | `/api/v1/servers/<id>` | un destino: conjunto de herramientas actual, coincidencias de WARDEN con sus fragmentos, etiquetas, cronología compactada, cambios e informes de clientes de 30 días y conjuntos que declara el editor (`declaredToolSets`) |
| GET | `/badge/<id>.svg` | insignia para README: `pinned ‹date›`, `unchanged Nd`, `changed ‹date›`, `not observed`, `not listed` |

`<id>` son los primeros 16 caracteres hexadecimales de `sha256(name + "\n" + endpoint)`. `endpoint` contiene la URL remota o el identificador del paquete.

**A través del cambio de registro (0.14.21).** El registro de HISTOR pasó a `logs.modelmarket.dev/log/v2` el 20 de diciembre de 2026; el registro original está congelado y sigue legible en `/log/`. Los identificadores de servidor son los mismos en ambos. `firstPinned`, `unchangedSince` y `changes` en la lista y la ficha de un servidor, en `observed` de `/check` y en el bloque `observed` del subregistro abarcan los dos registros: `firstPinned` es la primera fijación en cualquiera de ellos; `unchangedSince` se remonta al registro original cuando v2 leyó primero el mismo conjunto de herramientas que el último del original y no ha registrado cambios desde entonces; `changes` suma los del original (más uno si el conjunto cambió durante el traspaso). `thisLog` da los valores propios de v2, y `predecessor` en la ficha los del original (`firstPinned`, `unchangedSince`, `toolSetDigest`, `toolCount`, `changes`, `lastObserved`) junto a `record`, el enlace a la ficha del servidor en el original con su cronología y sus cambios. Etiquetas, pruebas, números de cambio e instantáneas siguen siendo de cada registro. Los valores del original proceden de su instantánea final firmada del 20 de diciembre de 2026 (https://histor.modelmarket.dev/datasets/2026-12-20/).

En la ficha, desde 0.14.22 las filas de `timeline` y `changes` del registro original siguen a las de v2 y llevan `log`, el origen del registro del que proceden; las filas de v2 no cambian (una fila sin `log` es de v2) (como mucho 100 filas de cronología y 20 cambios), así que la ficha contiene toda la historia del servidor; con `?at=` anterior a la primera lectura de v2, la cronología del original en torno a ese momento se incluye igual. `predecessor.included` dice si esas filas están incluidas (`false`: el original no se pudo leer en ese momento).

**Un servidor que solo conoció el registro original (0.14.36).** v2 lleva los servidores que el registro oficial enumera desde el cambio, así que un servidor que salió de él antes del 20 de diciembre de 2026 no está en ninguna de sus tablas. Su ficha y su página (`/s/{id}`) se responden desde el registro original en lugar de 404: la ficha entera tal como la guarda el original, con `log` (el origen del original) en la propia ficha y en cada fila de `timeline`, `changes`, `labels` y `extrasChanges`, `server.thisLog` y `server.badgeText` nulos y `predecessor.included` verdadero. Las etiquetas y las pruebas son del original: se leen bajo la base de `predecessor.record` (`/log/api/v1/labels/{id}`). `?at=` da la respuesta del original para ese momento, marcada igual; `?event=` nombra uno de los cambios de la ficha. El feed, `/check?sample=`, la insignia, `/card`, `/cost`, `/fingerprints` y `?approval_relaxing` siguen respondiendo 404 para un servidor así. La respuesta es 503 con `Retry-After` cuando el original no puede leerse en ese momento, y 404 cuando ninguno de los dos registros conoce el id.

En el detalle del servidor, `server.toolExtrasDigestScheme` vale `legacy` (JSON con claves ordenadas) o `rfc8785` según cómo se codificó `toolExtras` para calcular `server.toolExtrasDigest`. Ambos esquemas usan el cuerpo `toolExtras` sujeto a los límites de almacenamiento. El campo es `null` si no hay digest o si el cuerpo guardado no permite verificar el esquema. Si ambos lo reproducen, la API indica el esquema que usa actualmente el registro. `oversized` y `omitted` enumeran las herramientas descartadas por los límites de tamaño. Por eso, dos digests `extras` iguales pueden ocultar un cambio de anotación y no bastan para verificar una aprobación previa. Las etiquetas MTL/1 y `/check` cubren el digest del contrato.

`extrasChanges` lista los últimos 20 cambios de ese cuerpo, del más reciente al más antiguo. `summary.tools` da cada anotación que cambió como `[antes, después]` (`null` = ausente). `summary.escalations` nombra las herramientas que dejaron de declarar `readOnlyHint: true` o empezaron a declarar `destructiveHint: true`: un cliente que pregunta según esas indicaciones ahora pregunta más. `summary.relaxations` nombra las herramientas ya listadas que empezaron a declarar `readOnlyHint: true` o `destructiveHint: false` (ausente equivale a «no es de solo lectura» y «destructiva»): un cliente que omite la confirmación según esas indicaciones deja de preguntar, así que son los cambios que deben alertar. Una herramienta nueva no está en ninguna de las dos listas. Las indicaciones son la palabra del servidor, no prueba de lo que hace una llamada. `relaxations` existe desde HISTOR 0.12.0 (23 de noviembre de 2026); los cambios anteriores recibieron la suya el mismo día a partir de los cuerpos guardados. El filtro `approval_relaxing=true` (docs/watch.md) es más estrecho: solo muestra cambios explícitos, `readOnlyHint` de `false` a `true` y `destructiveHint` de `true` a `false`; una indicación que aparece en una herramienta ya listada está en `relaxations`, pero no en el filtro.

Para un paquete, cada fila de `timeline` lleva `packageVersion`, la versión que se ejecutó en esa observación (`serverVersion` es lo que el servidor dijo en `initialize`, a menudo distinto de la versión del paquete), y dos versiones son dos filas aunque sirvieran la misma lista. Se registra desde el 2026-10-26; las filas anteriores tienen `null`. `launch` indica cómo se inició esa ejecución: `observer`, `image`, `entry`, `network` (`no route out`) y, cuando HISTOR aportó configuración, `supplied` con los nombres de las variables de entorno (nunca sus valores), los argumentos y los pins. La misma versión puede listar otras herramientas con otros argumentos de arranque o con red.

`/fingerprints` permite a un cliente comparar lo que recibió con lo que HISTOR observó, en el formato del propio cliente. Con el Vercel AI SDK: `detectToolDrift(await fingerprintTools(await mcpClient.tools()), (await (await fetch(url)).json()).fingerprints)`; lo que aparezca en `changed` o `added` difiere de la observación pública. Los formatos cubren miembros distintos (el de Vercel no incluye `outputSchema` ni las pistas de anotación), y un servidor puede servir otras definiciones a otro cliente: con otra versión del protocolo, otro entorno de arranque u otra configuración. `lastObserved` indica cuándo HISTOR vio el conjunto por última vez.

## Cambios

| Método | Ruta | Devuelve |
|---|---|---|
| GET | `/api/v1/changes?limit=&before=` | primero los más recientes; cada uno con `summary.added`, `summary.removed`, `summary.modified[].fields` (diff por palabras de las descripciones, diff por JSON-path de los esquemas) |
| GET | `/api/v1/changes/<id>` | un cambio |
| GET | `/api/v1/changes/<id>/cost` | qué hizo el cambio con el coste en tokens de la lista de herramientas: cada total antes y después (`sent`, desglosado en `names`, `descriptions`, `inputSchemas` y `structure`; al lado `outputSchemas` y `listed`), herramientas añadidas y quitadas, y cada herramienta cuyo recuento se movió, con su descripción, su esquema de entrada y cada propiedad de primer nivel de ese esquema por separado |
| GET | `/api/v1/servers/<id>/cost?limit=` | el coste de la lista actual por herramienta y los totales de sus últimos cambios (hasta 50) |
| GET | `/api/v1/servers/<id>/fingerprints?format=` | el conjunto de herramientas actual como una huella por herramienta en otro formato: `vercel-ai` (`fingerprintTools` del Vercel AI SDK, por defecto), `heldfast` (resumen del lockfile de heldfast) o `agentavow-v1` (`agentavow.mcp-tool-definition.v1`); las herramientas cuyos miembros adicionales superaron los límites de almacenamiento aparecen en `incomplete` en lugar de una huella |
| GET | `/api/v1/cost/toolsets/<digest>` | el coste de un conjunto de herramientas guardado |
| GET | `/feed.xml` | feed Atom de los últimos 50 cambios; `?watch=<id>,<id>,…` (hasta 100 ids de destino, como los dan `/check` y las páginas de servidor) deja solo esos servidores y paquetes: una suscripción en cualquier lector de feeds |

Contado como en [tool-list-cost.es.md](tool-list-cost.es.md) (`o200k_base`). Un despliegue sin el extra `cost` responde 503 a estas tres rutas.

Para un paquete, un cambio lleva además `from_package_version` y `to_package_version` (en `/cost`, `fromPackageVersion` y `toPackageVersion`): la última versión que sirvió la lista anterior y la versión que sirvió la nueva. Ambas son `null` en un servidor remoto; `from_package_version` es `null` cuando la lista anterior se sirvió por última vez antes del 2026-10-26.

Un cambio de un paquete lleva además `libraries`: las bibliotecas del SDK y de esquemas (`mcp`, `fastmcp`, `pydantic`, `@modelcontextprotocol/sdk`, `zod` y algunas más) que las dos instalaciones resolvieron en versiones distintas, como lista de `{name, from, to}`. Cada instalación las resuelve de nuevo, así que la lista puede cambiar con la misma versión del paquete. `[]` significa que ambas ejecuciones informaron sus bibliotecas y ninguna difiere; `null`, que al menos una no las informó (un servidor remoto o una ejecución anterior a HISTOR 0.14.35). Las versiones de cada ejecución están en su `launch.libraries`.

Todo cambio, de servidor remoto o de paquete, lleva además `from_server_version` y `to_server_version` (en `/cost`, `fromServerVersion` y `toServerVersion`): la versión que el servidor declaró de sí mismo (`serverInfo`) en la última observación que sirvió la lista anterior y en la que vio la nueva; y `from_registry_version` y `to_registry_version` (`fromRegistryVersion`, `toRegistryVersion`): la versión que el registro MCP indicaba para la entrada en esas dos observaciones. Si ambos pares coinciden, la lista cambió con la versión intacta, algo que un registro indexado por versión no puede ver. Las versiones del servidor están en todos los cambios (`null` si el servidor no declaró ninguna); las del registro se guardan desde el 2026-10-28 y son `null` antes de esa fecha y en las entradas curadas. Cada fila de `timeline` lleva también `registryVersion`, y una nueva versión del servidor o del registro abre una fila nueva.

## Etiquetas y evidencia

| Método | Ruta | Devuelve |
|---|---|---|
| GET | `/api/v1/labels/<id>` | la etiqueta firmada, `application/vc`, inmutable |
| GET | `/api/v1/labels/<id>/proof?tree_size=` | el índice de la hoja, el encabezado de árbol firmado (STH) y la prueba de inclusión |
| GET | `/api/v1/toolsets/<sri>` · `/descriptors/<sri>` · `/pattern-sets/<sri>` · `/record-sets/<sri>` | evidencia direccionada por contenido, inmutable |
| GET | `/api/v1/issuer` | el `did:key` del registro, la clave pública en bruto, los resúmenes criptográficos (digests) actuales del conjunto de patrones y del conjunto de registros, y el paquete de WARDEN |

## Registro

| Método | Ruta | Devuelve |
|---|---|---|
| GET | `/api/v1/log/sth` | el último encabezado de árbol firmado |
| GET | `/api/v1/log/sth/<size>` | el encabezado firmado con ese tamaño |
| GET | `/api/v1/log/checkpoint/cosigned` | el mayor encabezado que cofirmaron los testigos, como checkpoint con todas sus líneas de cofirma; el tamaño también en `Histor-Tree-Size`, el número de testigos en `Histor-Witnesses` (desde el 20-11-2026) |
| GET | `/api/v1/log/entries?start=&end=` | hojas en orden (≤ 1000 por llamada) |
| GET | `/api/v1/log/proof/inclusion?leaf_index=&tree_size=` | prueba de inclusión RFC 9162, en hex |
| GET | `/api/v1/log/proof/consistency?first=&second=` | prueba de consistencia RFC 9162, en hex |

## Registro de recibos

Un segundo registro, independiente: anclas de recibos de trabajo del mercado (AWR/2), enviadas
por los hubs que los emitieron. Un ancla lleva cuatro hechos — el digest del recibo, el `did:key`
del emisor, la hora de emisión y la firma del emisor sobre ellos — y nunca el recibo en sí. Sus
encabezados son `histor.receipts-sth/v1`, firmados con la misma clave que los del registro de
etiquetas, sobre un árbol aparte.

| Método | Ruta | Devuelve |
|---|---|---|
| POST | `/api/v1/receipts/anchors` | `{"anchors": [...]}` (1–100) → un resultado por ancla: `logged`, `duplicate` o `refused` con el motivo |
| GET | `/api/v1/receipts/sth` | el último encabezado firmado del registro de recibos |
| GET | `/api/v1/receipts/sth/<size>` | el encabezado firmado con ese tamaño |
| GET | `/api/v1/receipts/proof?digest=&tree_size=` | el ancla, su índice de hoja y una prueba de inclusión RFC 9162 frente a un encabezado firmado |
| GET | `/api/v1/receipts/proof/consistency?first=&second=` | prueba de consistencia RFC 9162, en hex |

Solo se aceptan envíos de los emisores listados en `HISTOR_RECEIPT_ISSUERS` (`did:key` separados
por comas; vacío = cerrado, que es el valor por defecto) y solo con la firma Ed25519 del propio
emisor sobre los bytes RFC 8785 de `type`, `issuer`, `receiptDigest` e `issuedAt`. `issuedAt`
puede ir hasta 30 días por detrás (un atraso tras una caída) y como mucho 5 minutos por delante.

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

`match` es uno de `same`, `different`, `previously-observed` (con `seenBefore`),
`same-other-revision`, `not-observed`, `not-listed`, `no-digest`, `undigestible`.
`same-other-revision`: el servidor responde a MCP 2026-07-28 y al saludo `initialize`, y enumera
definiciones distintas en cada uno; el conjunto enviado es el que el servidor dio a HISTOR tras un
saludo. El registro guarda la lectura de 2026-07-28 (`observed`); la lectura tras el saludo se conserva
junto al registro y aparece en `otherRevision` (`protocolVersion`, `toolSetDigest`, `toolCount`,
`readAt`, `besideToolSetDigest`) siempre que las dos listas difieran. La respuesta se firma igual que un encabezado de árbol (`type` `histor.check/v1`).
Si el conjunto nunca se escaneó y su dirección aún tiene presupuesto de escaneo, el sidecar de WARDEN
lo escanea en el acto. Límites: 120 comprobaciones por minuto y 20 escaneos nuevos por hora por
dirección; los cuerpos de más de 2 MiB se rechazan. Con `contribute` no se guarda nada salvo el
recuento del día para ese resumen.

Si falta `endpoint`, el campo `url` se lee como `endpoint`. La misma consulta también responde a un
GET, para enlaces y clientes de una línea: `GET /api/v1/check?endpoint=https://example.com/mcp` (o
`url=`, `package=`, `name=`, más un `toolSetDigest=` opcional). Una lista de herramientas no cabe en
una URL, así que un GET compara un resumen o informa de lo que HISTOR observó. Un GET no escribe nada
(ni contribución ni recuento de hosts no listados), comparte los límites anteriores y se envía con
`Cache-Control: no-store`. Un navegador que no nombra ningún servidor se redirige al formulario de
`/check`; cualquier otro cliente recibe un 400 que dice qué enviar.

Para un servidor stdio (un paquete de npm o PyPI que arranca tu cliente), envía `package` —`npm:<nombre>` o `pypi:<nombre>`— en lugar de `endpoint`; los nombres de PyPI se normalizan por ti. `target.packageVersion` es la última versión que HISTOR observó en su [sandbox de paquetes](operations.es.md#sandbox-de-paquetes). `observed.pins` (`["mcp<2"]`) significa que una instalación nueva del paquete no arranca, porque se escribió para la versión 1 del SDK de MCP, y que HISTOR leyó sus herramientas con la versión antigua; esa lectura se guarda junto al registro, así que faltan `firstPinned`, `unchangedSince` y `changes`, y `lastStatus` sigue en `exited`. Un nombre de paquete nunca se cuenta como host desconocido. Dos respuestas más para un paquete. `packageLookalike` (`of`, `weekly`, `how`, `ownWeekly`), para cualquier paquete consultado, esté listado o no, nombra el paquete popular al que se parece este nombre —a un carácter, el mismo nombre bajo otro scope u otros separadores— cuando ese se descarga al menos 100 veces más; los nombres genéricos como `mcp-server` no son de nadie. `target.packageSignals` es lo que dice el registro sobre la versión que HISTOR observó: `provenance` (una compilación atestiguada en CI), `publisher` (nunca un correo), `installScripts` y `flags` con lo que cambió desde la versión observada antes: `provenance-lost`, `publisher-changed`, `install-scripts-added`, `new-dependencies`, las marcas de un token de publicación robado.

`declared` aparece cuando el conjunto que enviaste es uno que declara el editor del servidor (sección siguiente): `toolSetDigest`, `toolCount`, `when` (la condición del editor, con sus palabras), `source` — `registry` si está en la propia entrada del registro, `url` si está en el archivo de declaración al que apunta (entonces con `url`) —, `registryVersion`, `firstDeclared`, `lastDeclared`. `match` sigue diciendo lo que HISTOR observó: un conjunto declarado que HISTOR nunca vio sigue siendo `different`, o `not-observed` si HISTOR no tiene ningún conjunto, y la nota añade que el editor lo declara, y dónde.

## Declarar conjuntos de herramientas (editores)

Un servidor puede listar herramientas distintas en máquinas distintas. Un lanzador cede stdio a un programa instalado a su lado y, donde el programa falta (como en el sandbox de HISTOR), lista solo una herramienta de «instálame»; una clave real puede desbloquear herramientas que un valor de relleno no. HISTOR registra lo que observa. Un editor que conoce los otros conjuntos los nombra por su digest MTL/1 en el `server.json` que publica en el registro oficial de MCP, en el campo que el registro guarda para registros posteriores:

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

`sets`, `url` o ambos.

- `sets`: como máximo 8 (aquí el registro guarda unos 4 KB). Cada uno tiene `digest` (obligatorio: el digest MTL/1 del resultado de `tools/list`), `count` (opcional: el número de herramientas, para mostrarlo) y `when` (opcional, como máximo 200 caracteres: la condición con tus palabras, mostrada como tuya; se descartan los caracteres de control e invisibles).
- `url`: un archivo de declaración en tu propio dominio, para conjuntos que cambian sin una nueva entrada en el registro: un runner publicado aparte del paquete, uno por sistema operativo. El archivo es el mismo objeto, `{"mtl": "1", "sets": [...]}`, con hasta 64 conjuntos. HISTOR lo lee en cada rastreo y cada hora entre rastreos, así que un conjunto añadido con una versión del runner se conoce en menos de una hora. Un `"sets": []` explícito retira todos los conjuntos que listaba el archivo.

**Dónde puede estar el archivo.** En el dominio que el registro verificó para el espacio de nombres del servidor, o en un subdominio: `ai.example/server` → `example.com`, `docs.example.com`. Para `io.github.<user>/…`: `<user>.github.io`, o bajo `/<user>/` en `raw.githubusercontent.com` o `gist.githubusercontent.com`. https en el puerto por defecto, sin redirecciones, como máximo 64 KiB, solo direcciones públicas. Una `url` en cualquier otro sitio se omite: nadie más puede hablar por el editor a través de un archivo.

**Cómo escribirlo.** WARDEN 0.16 lo hace en una máquina que recibe el conjunto:

```bash
npx -y @aimarket/warden declare --when "runner 1.4, macOS" --out mcp-tool-sets.json -- npx -y @example/launcher
```

arranca el servidor como lo haría un cliente, calcula el digest de su `tools/list` y añade el conjunto al archivo (lo crea si no existe; conserva los demás y reemplaza el mismo digest). Ejecútalo en cada sistema operativo y versión del runner y publica el archivo. `--server-json --link URL` imprime el bloque de arriba para la entrada del registro; `--check URL --name SERVER` lee el archivo publicado como lo leerá HISTOR y dice qué tomará de él. Con un WARDEN anterior, `npx -y @aimarket/warden scan --json` imprime el digest como `mtlDigest`.

**Qué hace HISTOR con ello.** Aplica la declaración a cada endpoint y paquete del servidor, según la última entrada del servidor en el registro, y guarda el primer y el último día en que leyó cada conjunto; un conjunto que deja de nombrarse se marca como retirado, no se borra. Un archivo que no se puede leer conserva lo que declaró hasta la siguiente lectura correcta —una lectura fallida no es una retirada— y la página del servidor muestra cuándo se leyó el archivo por última vez y por qué falló una lectura. Cuando la entrada deja de apuntar a un archivo, se retira lo que solo declaraba el archivo. Un digest nombrado en ambos sitios cuenta como de la entrada del registro. Todo lo que incumple las reglas se omite, y el rastreo dice por qué (`lastRun.declaredToolSets.ignored`, y `unread` para un archivo que no pudo leer, en `/api/v1/stats`).

Una declaración es la palabra del editor: el registro garantiza que viene de quien controla el espacio de nombres del servidor, y el archivo está ligado al mismo dominio o cuenta. HISTOR nunca la cuenta como observación, no emite etiquetas sobre ella y nunca ve las herramientas que hay detrás. WARDEN informa de un conjunto declarado como `HISTOR_DECLARED_TOOLSET` (low; info cuando HISTOR no tiene un conjunto propio) en lugar de `HISTOR_UNSEEN_TOOLSET`, dice dónde está la declaración y sigue ejecutando todas sus comprobaciones sobre las herramientas.

## Estadísticas e insignias en vivo

| Ruta | Devuelve |
|---|---|
| `/api/v1/stats` | el último rastreo (tamaño del registro de MCP, qué respondieron los endpoints, qué no se contactó, etiquetas emitidas), recuentos actuales, cambios en las últimas 24 h / 7 d / 30 d, tamaño del registro de transparencia, informes de clientes en 7 d; `lastRun.declaredToolSets`: servidores que declaran conjuntos de herramientas y entradas omitidas con el motivo |
| `/api/v1/stats/hosts?limit=` | endpoints por host entre los contactados |
| `/api/v1/stats/robots` | servidores remotos que HISTOR no lee porque su robots.txt lo prohíbe (o no responde), y las reglas que lo hacen, con el número de servidores y sitios de cada una |
| `/api/v1/stats/robots/servers?offset=&limit=` | esos servidores: id, nombre, endpoint, estado, la regla y su grupo, la nota de HISTOR; las lecturas de otros observadores están en `/datasets/peers/unread/<id>.json` |
| `/api/v1/badges/log` · `pinned` · `changes` · `sth` | JSON de [endpoint de shields.io](https://shields.io/badges/endpoint-badge) para insignias de README |
| `/health` | estado de vida (liveness), backend de almacenamiento, tamaño del árbol, si hay un rastreo en curso, último error de rastreo |

- `lastRun.registryServers` cuenta los nombres de servidor distintos del registro oficial en el último rastreo completo.
- `lastRun.registryEndpoints` cuenta las entradas de endpoints remotos de ese registro en el mismo rastreo.
- `targets.listed` cuenta todas las entradas del índice actual, incluidos los endpoints remotos y paquetes de las distintas fuentes. Coincide con el `total` de `/api/v1/servers` sin filtros en el mismo momento.
- `targets.pinned` cuenta las entradas actuales del índice con un conjunto de herramientas fijado.

## La lista firmada de malware (sin conexión)

`/datasets/malware/warden-malware-list.gz` contiene los paquetes de npm y PyPI que dos fuentes públicas registran como malware. Se reconstruye cada hora y su cabecera va firmada con la clave del registro (`warden.malware-list/v1`). El cliente descarga el archivo entero y busca los nombres en su propia máquina, así que HISTOR no sabe qué paquetes ejecuta.

```mermaid
%%{init: {"flowchart": {"wrappingWidth": 340}}}%%
flowchart TD
  A["OpenSSF malicious-packages<br/>registros de npm y PyPI"] --> J["cada hora: quedan nombres,<br/>versiones e identificadores"]
  B["conjunto de Datadog<br/>lo que OpenSSF no tiene"] --> J
  J --> G["un archivo gzip, firmado con la clave del registro"]
  G --> W["WARDEN 0.45.0 y posteriores,<br/>como mucho cada 6 horas"]
  G --> Y["tu propio script"]
  W --> R["el paquete se busca<br/>en la máquina del cliente"]
  Y --> R
```

```bash
curl -sO https://histor.modelmarket.dev/datasets/malware/warden-malware-list.gz
gunzip -c warden-malware-list.gz | awk -F'\t' '$1 == "pypi" && $2 == "zotero-mcp-server"'
```

- La primera línea es una cabecera JSON: la fecha, el número de paquetes, el commit y la fecha de cada fuente, y el tamaño y el SHA-256 de todo lo que sigue a esa línea. La firma Ed25519 cubre la cabecera en forma RFC 8785; la clave está en `/api/v1/issuer`. `warden-malware-list.json`, junto al archivo, es solo la cabecera.
- Las demás líneas van separadas por tabuladores: ecosistema, paquete, fuente (`ossf` o `datadog`), versiones, rangos de versiones, identificadores. `*` significa todas las versiones y `-` un campo vacío.
- HISTOR no añade ningún juicio propio. La firma dice qué contenían las dos fuentes en los commits de la cabecera. WARDEN bloquea una coincidencia de `ossf` y solo informa de una de `datadog` (WARDEN 0.45 omite esas líneas).
- Que un paquete no esté en la lista no significa que sea seguro.

Página, formato y límites: <https://histor.modelmarket.dev/datasets/malware/>.

## Federación (AIMarket Hub)

HISTOR es un peer de AIMarket: `/.well-known/ai-market.json` (firmado entero), `/ai-market/v2/manifest`
(firmado con la forma canónica de manifiesto del Hub) y `POST /ai-market/v2/invoke` con cuatro
capacidades gratuitas:

| Capacidad | Entrada | Resultado |
|---|---|---|
| `histor.check@v1` | el cuerpo de `/check` | la respuesta firmada de `/check` |
| `histor.server@v1` | `{"endpoint": …}` o `{"name": …}` | hasta 10 endpoints coincidentes |
| `histor.changes_by_date@v1` | `{"endpoint":"https://dietitians.fyi/mcp","since":"2026-12-01","until":"2026-12-22"}` | [Cambios, reversiones y lagunas](changes-by-date.md) · `POST /api/v1/changes-by-date` |
| `histor.changes_by_date@v1` · 0.14.42 | `{"endpoint":"https://api.xdata.kr/mcp","since":"2026-12-05","until":"2026-12-09","tool":"naver_searchad__adgroups__update","argument":"fields","operation":"type-changed","fromType":"string","toType":"array"}` | [Busca un argumento por operación y por cambio de tipo.](changes-by-date.md#find-a-change-to-an-input-argument) |
| `histor.changes@v1` | `{"limit": 1–100}` | los cambios más recientes |

Cada respuesta lleva un recibo de interoperabilidad que un Hub verifica con la clave de `.well-known`,
híbrido Ed25519 + ML-DSA-65 cuando `HISTOR_PQC=1`.

## Operador

`POST /api/v1/admin/crawl` con `x-histor-operator: $HISTOR_OPERATOR_TOKEN` inicia un rastreo en ese
momento (202), o responde 409 si ya hay uno en curso. Sin un token configurado, la ruta responde 503.

`GET /api/v1/admin/unlisted?days=7&limit=100` (la misma cabecera) lista los hosts por los que se preguntó a `/check` y que HISTOR no lista, los más consultados primero: `host`, `queries`, `days`, `first_day`, `last_day`. Solo se cuenta el nombre de host de un endpoint https con un nombre DNS público — nunca la ruta ni los parámetros, la dirección de quien pregunta ni las herramientas —, una vez por dirección, host y día; los días de más de 90 se eliminan. Así crece la lista propia de HISTOR (`histor/curated.json`) con los servidores que la gente usa de verdad.
