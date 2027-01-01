# Qué dice una etiqueta — y qué no

> 🌐 [English](labels.md) · [Русский](labels.ru.md) · **Español** · [Français](labels.fr.md) · [中文](labels.zh.md)

Cada etiqueta que emite HISTOR es una etiqueta [MTL/1](https://github.com/alexar76/aicom/blob/main/awr/adoption/mcp-trust-label/PROFILE.md):
un `VerificationVerdict` AWR/2 independiente, firmado con el `did:key` del registro y verificable
sin conexión con cualquier verificador AWR/2. Hasta donde sabemos, HISTOR es el primer emisor de ese
perfil sobre servidores reales.

## El sujeto

Las vistas de números enmascarados o espacios ayudan a revisar, sin sustituir el digest MTL canónico literal. Una edición numérica no es necesariamente cosmética: puede cambiar el precio sin cambiar el esquema. Separe descripciones, esquemas, composición, indicadores solapados y evidencia ausente: [límites de medición](measurement-limits.es.md).

Una etiqueta trata sobre el par **(identidad del servidor, conjunto de herramientas anunciado)**: no
sobre el código, ni sobre el paquete, ni sobre quien lo publica. El sujeto es un MCP Server Descriptor:

```json
{
  "mtl": "1",
  "server": { "name": "io.example/weather", "registry": "urn:awr:mtl:1:registry:registry.modelcontextprotocol.io" },
  "toolSet": { "count": 2, "names": ["get_weather", "list_cities"], "digestSRI": "sha256-…" },
  "artifact": { "transport": "streamable-http", "endpoint": "https://example.com/mcp" }
}
```

El descriptor no lleva hora y, en HISTOR, tampoco versión: un servidor sin cambios produce cada día
el mismo resumen criptográfico (digest) del sujeto, así que detectar un cambio consiste en comparar
dos resúmenes. (Una subida de versión en el registro de MCP con herramientas idénticas no debe
leerse como «las definiciones cambiaron».)

```mermaid
flowchart LR
    T["resultado de tools/list<br/>(todas las páginas)"] --> N["normalizar cada herramienta<br/>name · description ·<br/>inputSchema · outputSchema?"]
    N --> O["ordenar por unidades de código UTF-16<br/>(ni por configuración regional ni por puntos de código)"]
    O --> J["JSON canónico RFC 8785"]
    J --> H["SHA-256 → resumen del conjunto de herramientas"]
    H --> D["descriptor"]
    D --> J2["RFC 8785"] --> H2["SHA-256 → resumen del sujeto<br/>= verifiedWork.digestSRI"]
```

Los números se leen como dobles IEEE 754 y se escriben como manda RFC 8785, que es como los escribe
`JSON.stringify`: `0.5`, `1e+21`, `5` para `5.0`. Hasta MTL/1.1 (31 de octubre de 2026) un conjunto
con un número fraccionario en sus esquemas no recibía resumen (`MTL-NUM-001`), y tampoco un conjunto
vacío ni uno con nombres repetidos; ese día 5.159 servidores leídos por HISTOR estaban así, 4.941
por una fracción. Ahora solo una entrada sin nombre (`MTL-SUBJ-001`) o un número sin doble (`1e400`,
`MTL-NUM-001`) deja un conjunto sin resumen, y un conjunto con solo enteros conserva los mismos bytes
y el mismo resumen que antes. Un conjunto que recibe su primer resumen no cuenta como cambio.
Desde el 22 de noviembre de 2026 hay un tercer caso: un esquema anidado a más de 512 niveles, contando
el array de herramientas como nivel 1 (`mcp-tool-set-digest/1`, sección 12; `MTL-SUBJ-005`); antes
HISTOR rechazaba como error de protocolo toda respuesta anidada a más de 128 niveles.

## Los cuatro métodos

| Método | Se emite | `pass` | `fail` | `inconclusive` |
|---|---|---|---|---|
| `tool-set-observation` | la primera vez que un destino muestra un conjunto de herramientas | conjunto recorrido por completo, con resumen | **nunca** | una entrada sin nombre; un número sin doble |
| `tool-def-pattern-scan` | con cada observación nueva, y de nuevo cuando cambia el conjunto de patrones de WARDEN | ningún patrón coincidió | **nunca** | una o más coincidencias, cada una listada con su nivel |
| `tool-set-continuity` | en cada rastreo (con ≥ 20 h de separación) una vez que existe una etiqueta previa | el mismo resumen del sujeto que la etiqueta previa | los resúmenes difieren | falta el resumen en uno de los lados; la observación actual falló |
| `name-threat-match` | con cada observación nueva | el nombre y el endpoint no figuran en ningún registro | **nunca** | coincidió un registro (una señal sobre el nombre, no evidencia sobre el código) |

`fail` solo existe para la continuidad, porque es una afirmación mecánica sobre dos resúmenes ya
consignados. Una coincidencia de patrón no puede establecer que una definición sea incorrecta —el
conjunto de patrones distribuido marca una herramienta que recibe legítimamente un `api_key`—, así
que el resultado honesto distinto de `pass` es `inconclusive`, y cada coincidencia lleva su nivel de
WARDEN: las reglas `block` pueden rechazar una conexión en WARDEN; las reglas `advise`, nunca. Las
etiquetas **no llevan puntuación**: el único número disponible sería un producto de constantes de
las puertas, y publicarlo como una puntuación de seguridad de 0 a 1 sería lo más engañoso que podría
hacer una etiqueta.

## Cómo las muestra el panel

MTL/1 §9.2 obliga a cualquier registro de MCP que muestre etiquetas, y el propio panel y las
insignias de HISTOR lo cumplen.

| Resultado | Se muestra como | Nunca como |
|---|---|---|
| observación `pass` | «Definiciones de herramientas fijadas ‹fecha›» | «Verificado», «Auditado» |
| continuidad `pass` | «sin cambios desde ‹fecha›» | «Estable y seguro» |
| continuidad `fail` | «las definiciones de herramientas cambiaron ‹fecha›», en ámbar, con el diff | «Comprometido», «rug pull detectado» |
| escaneo `inconclusive` | «N patrones coincidieron — lea la definición», en tono neutro | «Fallido», «Peligroso», en rojo |
| sin etiqueta | «no observado» + el estado | «Fallido», o clasificado por debajo de un `inconclusive` |

## Verificar una etiqueta por su cuenta

```bash
curl -sS https://histor.modelmarket.dev/api/v1/labels/<label-id> -o label.json
pip install awr                                 # the AWR/2 reference implementation
python -m awr verify label.json                 # "valid": true, "profile": null (a verdict is not a receipt)

# Recompute the subject digest from the evidence, as MTL/1 §4.6 asks a registry to:
curl -sS https://histor.modelmarket.dev/api/v1/descriptors/<subject-digest> -o msd.json
python -m awr digest msd.json                    # must equal credentialSubject.verifiedWork.digestSRI
```

La evidencia que cita una etiqueta se sirve por resumen y nunca cambia: `/api/v1/toolsets/<sri>`,
`/api/v1/descriptors/<sri>`, `/api/v1/pattern-sets/<sri>`, `/api/v1/record-sets/<sri>`. Un
consumidor debería guardarla en caché por resumen al recibir una etiqueta, para que la etiqueta
conserve su significado aunque HISTOR desaparezca.

## Indicaciones (hints): el digest de extras (desde el 5 de diciembre de 2026)

El digest del sujeto cubre nombres, descripciones y esquemas. Las anotaciones como `readOnlyHint`, los títulos y
`_meta` quedan fuera. Desde la revisión 1.3 del perfil (5 de diciembre de 2026), cada etiqueta de observación y de
continuidad nombra también el digest de extras del conjunto en `mcpTrustLabel.toolSet.extras` (perfil
`mcp-tool-set-digest/1#8.1`, o `"none": true` para un conjunto cuyas herramientas no llevan ninguno), con la evidencia
`mcp-tool-extras`. Una etiqueta de continuidad lleva el de la etiqueta anterior como `priorExtras`, y una indicación
que cambia mientras las definiciones se mantienen recibe su propia etiqueta de continuidad en la lectura que lo vio. El
veredicto sigue cubriendo solo el digest del sujeto. Una etiqueta anterior a 1.3 no nombra digest de extras, y su
silencio no dice nada sobre las indicaciones.

El cuerpo de extras se sirve por digest, como el resto de las evidencias: `/api/v1/tool-extras/<sri>`. Junto con el
conjunto (`/api/v1/toolsets/<sri>`) da los digests por herramienta de cada herramienta (`mcp-tool-set-digest/1`,
sección 9), de modo que un registro que nombra una herramienta por esos dos digests, como un registro de
interpretación de AMEP o el log de una pasarela, puede cotejarse con exactamente el conjunto que cubre una etiqueta:

```bash
python3 pair_in_label.py --digest-lib mcp-tool-set-digest/implementations/python \
  <label id> <tool> <contract hex> <extras hex>
```

Un registro que da la hora de una llamada en lugar de una etiqueta se comprueba con la etiqueta que habla por ese
momento. `/api/v1/servers/<id>?at=<hora>` devuelve, en `labelsAt`, las etiquetas de observación y de continuidad de la
última lectura de HISTOR en esa hora o antes (`atOrBefore`) y de su primera lectura después (`after`), por lejos que
quede la hora. Una lectura dice lo que el servidor servía cuando se hizo; entre dos lecturas el registro no dice nada, y
solo una etiqueta de la revisión 1.3 o posterior puede resolver una indicación (hint). El script toma el id del
servidor y la hora en lugar de la etiqueta, e imprime el intervalo entre la lectura y la hora:

```bash
python3 pair_in_label.py --digest-lib mcp-tool-set-digest/implementations/python \
  --server <server id> --at <RFC 3339 time> <tool> <contract hex> <extras hex>
```

El script y un ejemplo resuelto con una herramienta cuyo `readOnlyHint` pasó de false a true aunque su descripción dice
que escribe en disco: [amep-worked-example-2026-12-04](https://github.com/alexar76/aicom/tree/main/artifacts/amep-worked-example-2026-12-04) (monorrepositorio aicom).

## Desde qué cuenta: servidores leídos con sesión iniciada (desde el 1 de enero de 2027)

Algunos servidores solo listan sus herramientas tras iniciar sesión, y lo que listan puede depender de la cuenta, su
plan y sus permisos. HISTOR lee unos cuarenta de ellos con cuentas propias, creadas para esto y sin datos. Desde la
revisión 1.4 del perfil, una etiqueta sobre esa lectura lo dice dentro de la firma: `mcpTrustLabel.access`
(`signedIn`, `account`, `method`), y `scope` añade que el conjunto es el que se anunció a la cuenta de HISTOR con sesión
iniciada y que otra cuenta u otro plan pueden ver más o menos herramientas. Una etiqueta de continuidad cuya etiqueta
previa se leyó con otro acceso lleva el de la previa como `priorAccess`, y su scope dice que la diferencia puede ser de
vista. En una etiqueta 1.4, la ausencia de `access` significa que el conjunto se leyó sin credenciales; una etiqueta
anterior a 1.4 no dice nada al respecto. Las primeras lecturas con sesión del 1 de enero de 2027 se etiquetaron con la
1.3, así que cada uno de esos servidores recibe una etiqueta de continuidad con la cuenta en su siguiente lectura.

## Límites conocidos, declarados dentro de cada etiqueta

La frase `scope` de cada etiqueta está dentro de la firma, así que ninguna plantilla de página
puede suavizarla:

- solo texto anunciado: no se lee código fuente, no se resuelve ningún paquete, no se invoca ninguna herramienta;
- un servidor puede servir definiciones idénticas y cambiar su comportamiento;
- un servidor puede mostrar definiciones distintas a clientes distintos; un único rastreador no
  puede verlo, y por eso existe `/check` y por eso el siguiente paso es un segundo observador, operado por separado;
- la hora de observación es una afirmación de HISTOR; el registro hace imposible cambiarla después,
  no imposible haber mentido en su momento;
- los endpoints que exigen autenticación responden 401 a HISTOR y constan como no observados.
