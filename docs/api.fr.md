# API

> 🌐 [English](api.md) · [Русский](api.ru.md) · [Español](api.es.md) · **Français** · [中文](api.zh.md)

URL de base : `https://histor.modelmarket.dev`. Tout est public, sans authentification et en lecture
seule, sauf `POST /api/v1/check` (à débit limité) et la route opérateur. Les lectures publiques
envoient `Access-Control-Allow-Origin: *`. OpenAPI : [`/api/openapi.json`](https://histor.modelmarket.dev/api/openapi.json).

```mermaid
flowchart LR
    subgraph Read["lecture (GET, public)"]
        S["/api/v1/servers<br/>/api/v1/servers/&lt;id&gt;"]
        C["/api/v1/changes · /feed.xml"]
        L["/api/v1/labels/&lt;id&gt;<br/>/api/v1/labels/&lt;id&gt;/proof"]
        E["/api/v1/toolsets/&lt;sri&gt;<br/>/api/v1/descriptors/&lt;sri&gt;<br/>/api/v1/pattern-sets/&lt;sri&gt;<br/>/api/v1/record-sets/&lt;sri&gt;"]
        G["/api/v1/log/sth · /log/entries<br/>/log/proof/inclusion · /log/proof/consistency"]
        ST["/api/v1/stats · /stats/hosts<br/>/api/v1/badges/&lt;name&gt; · /badge/&lt;id&gt;.svg"]
    end
    subgraph Write["écriture"]
        K["POST /api/v1/check<br/>à débit limité"]
        A["POST /api/v1/admin/crawl<br/>x-histor-operator"]
        F["POST /ai-market/v2/invoke<br/>fédération Hub"]
    end
```

## Serveurs

| Méthode | Chemin | Renvoie |
|---|---|---|
| GET | `/api/v1/servers?q=&state=&limit=&offset=` | les entrées de points de terminaison distants et de paquets, avec `total` avant pagination ; `state` ∈ `all`, `pinned`, `changed`, `flagged`, `unobserved` (aucune liste d’outils lue), `undigested` (liste lue, sans empreinte) ; `q` cherche dans le nom, le point de terminaison et le titre |
| GET | `/api/v1/servers/<id>` | une cible : ensemble d’outils actuel, correspondances WARDEN avec leurs positions, étiquettes, chronologie condensée, changements, signalements de clients sur 30 jours, ensembles que déclare l’éditeur (`declaredToolSets`) |
| GET | `/badge/<id>.svg` | badge pour README : `pinned ‹date›`, `unchanged Nd`, `changed ‹date›`, `not observed`, `not listed` |

`<id>` est formé des 16 premiers caractères hexadécimaux de `sha256(name + "\n" + endpoint)`. `endpoint` contient l’URL distante ou l’identifiant du paquet.

**À travers le changement de journal (0.14.21).** Le journal de HISTOR est passé à `logs.modelmarket.dev/log/v2` le 20 décembre 2026 ; le journal d’origine est figé et reste lisible sous `/log/`. Les identifiants de serveur sont les mêmes dans les deux. `firstPinned`, `unchangedSince` et `changes` dans la liste et la fiche d’un serveur, dans `observed` de `/check` et dans le bloc `observed` du sous-registre couvrent les deux journaux : `firstPinned` est la première fixation dans l’un ou l’autre ; `unchangedSince` remonte dans le journal d’origine quand v2 a lu en premier le même ensemble d’outils que le dernier du journal d’origine et n’a enregistré aucun changement depuis ; `changes` ajoute ceux du journal d’origine (plus un si l’ensemble a changé pendant la bascule). `thisLog` donne les valeurs propres à v2, et `predecessor` dans la fiche celles du journal d’origine (`firstPinned`, `unchangedSince`, `toolSetDigest`, `toolCount`, `changes`, `lastObserved`) à côté de `record`, le lien vers la fiche du serveur dans le journal d’origine avec sa chronologie et ses changements. Labels, preuves, numéros de changement et instantanés restent propres à chaque journal. Les valeurs du journal d’origine viennent de son instantané final signé du 20 décembre 2026 (https://histor.modelmarket.dev/datasets/2026-12-20/).

Dans la fiche, depuis 0.14.22, les lignes de `timeline` et de `changes` du journal d’origine suivent celles de v2 et portent `log`, l’origine du journal dont elles viennent ; les lignes de v2 restent inchangées (une ligne sans `log` est de v2) (au plus 100 lignes de chronologie et 20 changements) : la fiche contient toute l’histoire du serveur ; avec `?at=` avant la première lecture de v2, la chronologie du journal d’origine autour de ce moment est incluse de la même façon. `predecessor.included` indique si ces lignes sont incluses (`false` : le journal d’origine n’a pas pu être lu à ce moment).

**Un serveur que seul le journal d’origine a connu (0.14.36).** v2 suit les serveurs que le registre officiel énumère depuis le changement ; un serveur qui en est sorti avant le 20 décembre 2026 n’est donc dans aucune de ses tables. Sa fiche et sa page (`/s/{id}`) sont servies depuis le journal d’origine au lieu d’un 404 : la fiche entière telle que le journal d’origine la conserve, avec `log` (l’origine de ce journal) sur la fiche elle-même et sur chaque ligne de `timeline`, `changes`, `labels` et `extrasChanges`, `server.thisLog` et `server.badgeText` nuls et `predecessor.included` vrai. Les étiquettes et les preuves sont celles du journal d’origine : elles se lisent sous la base de `predecessor.record` (`/log/api/v1/labels/{id}`). `?at=` donne la réponse du journal d’origine pour ce moment, marquée de la même façon ; `?event=` désigne l’un des changements de la fiche. Le flux, `/check?sample=`, le badge, `/card`, `/cost`, `/fingerprints` et `?approval_relaxing` répondent toujours 404 pour un tel serveur. La réponse est 503 avec `Retry-After` quand le journal d’origine ne peut pas être lu à cet instant, et 404 quand aucun des deux journaux ne connaît l’id.

Dans la fiche du serveur, `server.toolExtrasDigestScheme` vaut `legacy` (JSON aux clés triées) ou `rfc8785` selon l’encodage de `toolExtras` utilisé pour calculer `server.toolExtrasDigest`. Les deux schémas utilisent le corps `toolExtras` soumis aux limites de stockage. Le champ vaut `null` si l’empreinte manque ou si le corps conservé ne permet pas de vérifier le schéma. Si les deux schémas reproduisent l’empreinte, l’API indique celui que le journal utilise actuellement. `oversized` et `omitted` recensent les outils écartés par les limites de taille. Deux empreintes `extras` identiques peuvent donc masquer un changement d’annotation et ne suffisent pas à vérifier une approbation antérieure. Les étiquettes MTL/1 et `/check` couvrent l’empreinte du contrat.

`extrasChanges` liste les 20 derniers changements de ce corps, du plus récent au plus ancien. `summary.tools` donne chaque annotation modifiée sous la forme `[avant, après]` (`null` = absente). `summary.escalations` nomme les outils qui ont cessé de déclarer `readOnlyHint: true` ou commencé à déclarer `destructiveHint: true` : un client qui demande sur ces indications demande désormais davantage. `summary.relaxations` nomme les outils déjà listés qui ont commencé à déclarer `readOnlyHint: true` ou `destructiveHint: false` (absente, l’indication vaut « pas en lecture seule » et « destructif ») : un client qui saute la confirmation sur ces indications cesse de demander, ce sont donc les changements qui doivent alerter. Un outil nouveau n’apparaît dans aucune des deux listes. Les indications sont la parole du serveur, pas la preuve de ce que fait un appel. `relaxations` existe depuis HISTOR 0.12.0 (23 novembre 2026) ; les changements antérieurs ont reçu la leur le même jour, à partir des corps conservés. Le filtre `approval_relaxing=true` (docs/watch.md) est plus étroit : il ne montre que les passages explicites, `readOnlyHint` de `false` à `true` et `destructiveHint` de `true` à `false` ; une indication qui apparaît sur un outil déjà listé figure dans `relaxations`, pas dans le filtre.

Pour un paquet, chaque ligne de `timeline` porte `packageVersion`, la version exécutée lors de cette observation (`serverVersion` est ce que le serveur a annoncé dans `initialize`, souvent différent de la version du paquet), et deux versions font deux lignes même si elles servaient la même liste. Enregistré depuis le 2026-10-26 ; les lignes plus anciennes ont `null`. `launch` indique comment cette exécution a été lancée : `observer`, `image`, `entry`, `network` (`no route out`) et, quand HISTOR a fourni une configuration, `supplied` avec les noms des variables d’environnement (jamais leurs valeurs), les arguments et les pins. La même version peut lister d’autres outils avec d’autres arguments de lancement ou avec le réseau.

`/fingerprints` permet à un client de comparer ce qu’on lui a servi avec ce que HISTOR a observé, dans le format du client. Avec le Vercel AI SDK : `detectToolDrift(await fingerprintTools(await mcpClient.tools()), (await (await fetch(url)).json()).fingerprints)` ; ce qui apparaît dans `changed` ou `added` diffère de l’observation publique. Les formats couvrent des membres différents (celui de Vercel ignore `outputSchema` et les indications d’annotation), et un serveur peut servir d’autres définitions à un autre client : autre version du protocole, autre environnement de lancement ou autre configuration. `lastObserved` indique quand HISTOR a vu le jeu pour la dernière fois.

## Changements

| Méthode | Chemin | Renvoie |
|---|---|---|
| GET | `/api/v1/changes?limit=&before=` | du plus récent au plus ancien ; chacun avec `summary.added`, `summary.removed`, `summary.modified[].fields` (diff mot à mot des descriptions, diff par chemin JSON des schémas) |
| GET | `/api/v1/changes/<id>` | un changement |
| GET | `/api/v1/changes/<id>/cost` | ce que le changement a fait au coût en tokens de la liste d’outils : chaque total avant et après (`sent`, réparti en `names`, `descriptions`, `inputSchemas` et `structure` ; à côté, `outputSchemas` et `listed`), les outils ajoutés et retirés, et chaque outil dont le compte a bougé, description, schéma d’entrée et chaque propriété de premier niveau de ce schéma à part |
| GET | `/api/v1/servers/<id>/cost?limit=` | le coût de la liste actuelle par outil, et les totaux de ses derniers changements (jusqu’à 50) |
| GET | `/api/v1/servers/<id>/fingerprints?format=` | le jeu d’outils actuel sous forme d’une empreinte par outil dans un autre format : `vercel-ai` (`fingerprintTools` du Vercel AI SDK, par défaut), `heldfast` (empreinte du fichier de verrouillage de heldfast) ou `agentavow-v1` (`agentavow.mcp-tool-definition.v1`) ; les outils dont les membres supplémentaires ont dépassé les limites de stockage sont listés dans `incomplete` au lieu d’une empreinte |
| GET | `/api/v1/cost/toolsets/<digest>` | le coût d’un ensemble d’outils enregistré |
| GET | `/feed.xml` | flux Atom des 50 derniers changements ; `?watch=<id>,<id>,…` (jusqu’à 100 identifiants de cible, tels que `/check` et les pages de serveur les donnent) ne garde que ces serveurs et paquets — un abonnement dans n’importe quel lecteur de flux |

Compté comme dans [tool-list-cost.fr.md](tool-list-cost.fr.md) (`o200k_base`). Un déploiement sans l’extra `cost` répond 503 à ces trois chemins.

Pour un paquet, un changement porte aussi `from_package_version` et `to_package_version` (dans `/cost`, `fromPackageVersion` et `toPackageVersion`) : la dernière version qui servait l’ancienne liste et la version qui sert la nouvelle. Les deux valent `null` pour un serveur distant ; `from_package_version` vaut `null` quand l’ancienne liste a été servie pour la dernière fois avant le 2026-10-26.

Un changement de paquet porte aussi `libraries` : les bibliothèques du SDK et de schémas (`mcp`, `fastmcp`, `pydantic`, `@modelcontextprotocol/sdk`, `zod` et quelques autres) que les deux installations ont résolues dans des versions différentes, sous la forme d’une liste de `{name, from, to}`. Chaque installation les résout à nouveau : la liste peut donc changer alors que la version du paquet reste la même. `[]` signifie que les deux exécutions ont indiqué leurs bibliothèques et qu’aucune ne diffère ; `null`, qu’au moins une ne les a pas indiquées (un serveur distant ou une exécution antérieure à HISTOR 0.14.35). Les versions de chaque exécution figurent dans son `launch.libraries`.

Chaque changement, de serveur distant ou de paquet, porte aussi `from_server_version` et `to_server_version` (dans `/cost`, `fromServerVersion` et `toServerVersion`) : la version que le serveur annonçait de lui-même (`serverInfo`) lors de la dernière observation qui servait l’ancienne liste et lors de celle qui a vu la nouvelle ; et `from_registry_version` et `to_registry_version` (`fromRegistryVersion`, `toRegistryVersion`) : la version que le registre MCP indiquait pour l’entrée lors de ces deux observations. Quand les deux paires sont égales, la liste a changé à version inchangée, ce qu’un enregistrement indexé sur la version ne peut pas voir. Les versions du serveur sont renseignées pour tous les changements (`null` si le serveur n’en annonçait aucune) ; celles du registre sont enregistrées depuis le 2026-10-28 et valent `null` avant cette date et pour les entrées de la liste curée. Chaque ligne de `timeline` porte aussi `registryVersion`, et une nouvelle version du serveur ou du registre ouvre une nouvelle ligne.

## Étiquettes et éléments de preuve

| Méthode | Chemin | Renvoie |
|---|---|---|
| GET | `/api/v1/labels/<id>` | l’étiquette signée, `application/vc`, immuable |
| GET | `/api/v1/labels/<id>/proof?tree_size=` | l’index de la feuille, la tête d’arbre signée (STH) et la preuve d’inclusion |
| GET | `/api/v1/toolsets/<sri>` · `/descriptors/<sri>` · `/pattern-sets/<sri>` · `/record-sets/<sri>` | éléments de preuve adressés par contenu, immuables |
| GET | `/api/v1/issuer` | le `did:key` du journal, la clé publique brute, les empreintes (digest) actuelles de l’ensemble de motifs et de l’ensemble d’enregistrements, le paquet WARDEN |

## Journal

| Méthode | Chemin | Renvoie |
|---|---|---|
| GET | `/api/v1/log/sth` | la dernière tête d’arbre signée |
| GET | `/api/v1/log/sth/<size>` | la tête signée à cette taille |
| GET | `/api/v1/log/checkpoint/cosigned` | la plus grande tête que les témoins ont cosignée, en checkpoint avec toutes leurs lignes de cosignature ; la taille aussi dans `Histor-Tree-Size`, le nombre de témoins dans `Histor-Witnesses` (depuis le 20/11/2026) |
| GET | `/api/v1/log/entries?start=&end=` | les feuilles dans l’ordre (≤ 1000 par appel) |
| GET | `/api/v1/log/proof/inclusion?leaf_index=&tree_size=` | preuve d’inclusion RFC 9162, en hexadécimal |
| GET | `/api/v1/log/proof/consistency?first=&second=` | preuve de cohérence RFC 9162, en hexadécimal |

## Journal des reçus

Un second journal, indépendant : les ancres des reçus de travail du marché (AWR/2), soumises par
les hubs qui les ont émis. Une ancre porte quatre faits — l'empreinte du reçu, le `did:key` de
l'émetteur, l'heure d'émission et la signature de l'émetteur sur ces faits — et jamais le reçu
lui-même. Ses têtes sont des `histor.receipts-sth/v1`, signées par la même clé que celles du
journal des étiquettes, sur un arbre distinct.

| Méthode | Chemin | Renvoie |
|---|---|---|
| POST | `/api/v1/receipts/anchors` | `{"anchors": [...]}` (1–100) → un résultat par ancre : `logged`, `duplicate` ou `refused` avec la raison |
| GET | `/api/v1/receipts/sth` | la dernière tête signée du journal des reçus |
| GET | `/api/v1/receipts/sth/<size>` | la tête signée à cette taille |
| GET | `/api/v1/receipts/proof?digest=&tree_size=` | l'ancre, son indice de feuille et une preuve d'inclusion RFC 9162 par rapport à une tête signée |
| GET | `/api/v1/receipts/proof/consistency?first=&second=` | preuve de cohérence RFC 9162, en hex |

Les soumissions ne sont acceptées que des émetteurs listés dans `HISTOR_RECEIPT_ISSUERS`
(`did:key` séparés par des virgules ; vide = fermé, la valeur par défaut) et seulement sous la
signature Ed25519 de l'émetteur lui-même sur les octets RFC 8785 de `type`, `issuer`,
`receiptDigest` et `issuedAt`. `issuedAt` peut avoir jusqu'à 30 jours de retard (un arriéré après
une panne) et au plus 5 minutes d'avance.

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

`match` vaut `same`, `different`, `previously-observed` (avec `seenBefore`),
`same-other-revision`, `not-observed`, `not-listed`, `no-digest` ou `undigestible`.
`same-other-revision` : le serveur répond à MCP 2026-07-28 et à la poignée de main `initialize`, et
liste des définitions différentes dans chacune ; l’ensemble envoyé est celui que le serveur a donné à
HISTOR après une poignée de main. Le journal contient la lecture 2026-07-28 (`observed`) ; la lecture
après poignée de main est conservée à côté du journal et figure dans `otherRevision`
(`protocolVersion`, `toolSetDigest`, `toolCount`, `readAt`, `besideToolSetDigest`) chaque fois que les
deux listes diffèrent. La réponse est signée comme une tête d’arbre (`type` `histor.check/v1`).
Si l’ensemble n’a jamais été analysé et que votre adresse dispose encore d’un budget d’analyse, le
sidecar WARDEN l’analyse sur-le-champ. Limites : 120 contrôles par minute et 20 nouvelles analyses par
heure, par adresse ; les corps de plus de 2 MiB sont refusés. Avec `contribute`, rien d’autre que le
décompte du jour pour cette empreinte n’est stocké.

En l’absence d’`endpoint`, le champ `url` est lu comme `endpoint`. La même consultation répond aussi
à un GET, pour les liens et les clients d’une ligne : `GET /api/v1/check?endpoint=https://example.com/mcp`
(ou `url=`, `package=`, `name=`, plus un `toolSetDigest=` facultatif). Une liste d’outils ne tient pas
dans une URL : un GET compare une empreinte ou indique ce que HISTOR a observé. Un GET n’écrit rien
(ni contribution ni décompte d’hôtes non listés), partage les limites ci-dessus et est servi avec
`Cache-Control: no-store`. Un navigateur qui ne nomme aucun serveur est redirigé vers le formulaire
`/check` ; tout autre client reçoit un 400 qui dit quoi envoyer.

Pour un serveur stdio (un paquet npm ou PyPI que votre client lance), envoyez `package` — `npm:<nom>` ou `pypi:<nom>` — au lieu d’`endpoint` ; les noms PyPI sont normalisés pour vous. `target.packageVersion` est la dernière version qu’HISTOR a observée dans son [bac à sable des paquets](operations.fr.md#bac-à-sable-des-paquets). `observed.pins` (`["mcp<2"]`) signifie qu’une nouvelle installation du paquet ne démarre pas, car il a été écrit pour la version 1 du SDK MCP, et qu’HISTOR a lu ses outils avec l’ancienne version ; cette lecture est conservée à côté du journal, donc `firstPinned`, `unchangedSince` et `changes` sont absents et `lastStatus` reste `exited`. Un nom de paquet n’est jamais compté comme hôte inconnu. Deux réponses de plus pour un paquet. `packageLookalike` (`of`, `weekly`, `how`, `ownWeekly`), pour tout paquet demandé, listé ou non, nomme le paquet populaire auquel ce nom ressemble — à un caractère près, le même nom sous un autre scope, ou d’autres séparateurs — quand celui-ci est téléchargé au moins 100 fois plus ; les noms génériques comme `mcp-server` ne sont à personne. `target.packageSignals` est ce que dit le registre de la version qu’HISTOR a observée : `provenance` (une compilation attestée en CI), `publisher` (jamais un e-mail), `installScripts`, et `flags` pour ce qui a changé depuis la version observée avant : `provenance-lost`, `publisher-changed`, `install-scripts-added`, `new-dependencies` — les marques d’un jeton de publication volé.

`declared` apparaît quand l’ensemble envoyé est un ensemble que déclare l’éditeur du serveur (section suivante) : `toolSetDigest`, `toolCount`, `when` (la condition de l’éditeur, dans ses mots), `source` — `registry` s’il est dans l’entrée du registre elle-même, `url` s’il est dans le fichier de déclaration vers lequel elle pointe (alors avec `url`) —, `registryVersion`, `firstDeclared`, `lastDeclared`. `match` dit toujours ce qu’HISTOR a observé : un ensemble déclaré qu’HISTOR n’a jamais vu reste `different`, ou `not-observed` quand HISTOR n’a aucun ensemble, et la note ajoute que l’éditeur le déclare, et où.

## Déclarer des ensembles d’outils (éditeurs)

Un serveur peut lister des outils différents sur des machines différentes. Un lanceur passe stdio à un programme installé à côté et, là où le programme manque (comme dans le bac à sable d’HISTOR), ne liste qu’un outil « installez-moi » ; une vraie clé peut débloquer des outils qu’une valeur factice ne débloque pas. HISTOR enregistre ce qu’il observe. Un éditeur qui connaît les autres ensembles les nomme par leur condensé MTL/1 dans le `server.json` qu’il publie au registre MCP officiel, dans le champ que le registre conserve pour les registres en aval :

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

`sets`, `url` ou les deux.

- `sets` : 8 au plus (le registre conserve ici environ 4 Ko). Chacun a `digest` (obligatoire : le condensé MTL/1 du résultat de `tools/list`), `count` (facultatif : le nombre d’outils, pour l’affichage) et `when` (facultatif, 200 caractères au plus : la condition dans vos mots, affichée comme la vôtre ; les caractères de contrôle et invisibles sont supprimés).
- `url` : un fichier de déclaration sur votre propre domaine, pour des ensembles qui changent sans nouvelle entrée au registre — un runner publié à part du paquet, un par système d’exploitation. Le fichier est le même objet, `{"mtl": "1", "sets": [...]}`, avec jusqu’à 64 ensembles. HISTOR le lit à chaque passage et toutes les heures entre deux passages : un ensemble ajouté avec une version du runner est connu dans l’heure. Un `"sets": []` explicite retire tous les ensembles que le fichier listait.

**Où le fichier peut se trouver.** Sur le domaine que le registre a vérifié pour l’espace de noms du serveur, ou un sous-domaine : `ai.example/server` → `example.com`, `docs.example.com`. Pour `io.github.<user>/…` : `<user>.github.io`, ou sous `/<user>/` sur `raw.githubusercontent.com` ou `gist.githubusercontent.com`. https sur le port par défaut, sans redirection, 64 Kio au plus, adresses publiques uniquement. Une `url` ailleurs est ignorée : personne d’autre ne peut parler au nom de l’éditeur par un fichier.

**L’écrire.** WARDEN 0.16 le fait sur une machine qui reçoit l’ensemble :

```bash
npx -y @aimarket/warden declare --when "runner 1.4, macOS" --out mcp-tool-sets.json -- npx -y @example/launcher
```

démarre le serveur comme le ferait un client, calcule le condensé de son `tools/list` et ajoute l’ensemble au fichier (créé s’il n’existe pas ; les autres ensembles sont gardés, le même condensé remplacé). Lancez-le sur chaque système et chaque version du runner, puis publiez le fichier. `--server-json --link URL` affiche le bloc ci-dessus pour l’entrée du registre ; `--check URL --name SERVER` lit le fichier publié comme HISTOR le lira et dit ce qu’HISTOR en retiendra. Avec un WARDEN plus ancien, `npx -y @aimarket/warden scan --json` affiche le condensé dans `mtlDigest`.

**Ce qu’HISTOR en fait.** Il applique la déclaration à chaque endpoint et paquet du serveur, d’après la dernière entrée du serveur au registre, et garde le premier et le dernier jour où il a lu chaque ensemble ; un ensemble qui n’est plus nommé est marqué retiré, pas supprimé. Un fichier illisible garde ce qu’il déclarait jusqu’à la prochaine lecture réussie — un échec de lecture n’est pas un retrait — et la page du serveur montre quand le fichier a été lu pour la dernière fois et pourquoi une lecture a échoué. Quand l’entrée cesse de pointer vers un fichier, ce que seul le fichier déclarait est retiré. Un condensé nommé aux deux endroits compte comme celui de l’entrée du registre. Ce qui enfreint les règles est ignoré, et le passage dit pourquoi (`lastRun.declaredToolSets.ignored`, et `unread` pour un fichier illisible, dans `/api/v1/stats`).

Une déclaration est la parole de l’éditeur : le registre garantit qu’elle vient de qui contrôle l’espace de noms du serveur, et le fichier est lié au même domaine ou compte. HISTOR ne la compte jamais comme une observation, n’émet aucun label à son sujet et ne voit jamais les outils derrière. WARDEN signale un ensemble déclaré comme `HISTOR_DECLARED_TOOLSET` (low ; info quand HISTOR n’a pas d’ensemble à lui) au lieu de `HISTOR_UNSEEN_TOOLSET`, dit où se trouve la déclaration et applique toujours toutes ses propres vérifications aux outils.

## Statistiques et badges en direct

| Chemin | Renvoie |
|---|---|
| `/api/v1/stats` | la dernière exploration (crawl) — taille du registre, ce qu’ont répondu les points de terminaison, ce qui n’a pas été contacté, étiquettes émises —, les décomptes actuels, les changements des dernières 24 h / 7 j / 30 j, la taille du journal, les signalements de clients sur 7 j ; `lastRun.declaredToolSets` : serveurs qui déclarent des ensembles d’outils, et entrées ignorées avec la raison |
| `/api/v1/stats/hosts?limit=` | points de terminaison par hôte, parmi ceux contactés |
| `/api/v1/stats/robots` | serveurs distants qu’HISTOR ne lit pas parce que leur robots.txt l’interdit (ou ne répond pas), et les règles qui le font, avec le nombre de serveurs et de sites pour chacune |
| `/api/v1/stats/robots/servers?offset=&limit=` | ces serveurs : id, nom, endpoint, statut, la règle et son groupe, la note d’HISTOR ; les lectures des autres observateurs sont dans `/datasets/peers/unread/<id>.json` |
| `/api/v1/badges/log` · `pinned` · `changes` · `sth` | JSON au format [endpoint de shields.io](https://shields.io/badges/endpoint-badge) pour les badges de README |
| `/health` | vivacité, backend de stockage, taille de l’arbre, exploration en cours ou non, dernière erreur d’exploration |

- `lastRun.registryServers` compte les noms de serveurs distincts du registre officiel lors de la dernière exploration terminée.
- `lastRun.registryEndpoints` compte les entrées de points de terminaison distants de ce registre lors de la même exploration.
- `targets.listed` compte toutes les entrées de l’index actuel, dont les points de terminaison distants et les paquets des différentes sources. Ce chiffre correspond au `total` renvoyé par `/api/v1/servers` sans filtre au même moment.
- `targets.pinned` compte les entrées de l’index actuel qui ont un ensemble d’outils épinglé.

## La liste signée des logiciels malveillants (hors ligne)

`/datasets/malware/warden-malware-list.gz` contient les paquets npm et PyPI que deux sources publiques recensent comme malveillants. Elle est reconstruite toutes les heures et son en-tête est signé avec la clé du journal (`warden.malware-list/v1`). Le client télécharge le fichier entier et cherche les noms sur sa propre machine ; HISTOR n'apprend donc pas quels paquets il exécute.

```mermaid
%%{init: {"flowchart": {"wrappingWidth": 340}}}%%
flowchart TD
  A["OpenSSF malicious-packages<br/>fiches npm et PyPI"] --> J["toutes les heures : restent les noms,<br/>versions et identifiants"]
  B["jeu de Datadog<br/>ce qu'OpenSSF n'a pas"] --> J
  J --> G["un fichier gzip, signé avec la clé du journal"]
  G --> W["WARDEN 0.45.0 et suivants,<br/>au plus toutes les 6 heures"]
  G --> Y["votre propre script"]
  W --> R["le paquet est cherché<br/>sur la machine du client"]
  Y --> R
```

```bash
curl -sO https://histor.modelmarket.dev/datasets/malware/warden-malware-list.gz
gunzip -c warden-malware-list.gz | awk -F'\t' '$1 == "pypi" && $2 == "zotero-mcp-server"'
```

- La première ligne est un en-tête JSON : la date, le nombre de paquets, le commit et la date de chaque source, ainsi que la taille et le SHA-256 de tout ce qui suit cette ligne. La signature Ed25519 couvre l'en-tête sous sa forme RFC 8785 ; la clé se trouve à `/api/v1/issuer`. `warden-malware-list.json`, à côté du fichier, ne contient que l'en-tête.
- Les autres lignes sont séparées par des tabulations : écosystème, paquet, source (`ossf` ou `datadog`), versions, plages de versions, identifiants. `*` signifie toutes les versions, `-` un champ vide.
- HISTOR n'ajoute aucun jugement. La signature dit ce que contenaient les deux sources aux commits de l'en-tête. WARDEN bloque une correspondance `ossf` et se contente de signaler une correspondance `datadog` (WARDEN 0.45 ignore ces lignes).
- Un paquet absent de la liste n'est pas sûr pour autant.

Page, format et limites : <https://histor.modelmarket.dev/datasets/malware/>.

## Fédération (AIMarket Hub)

HISTOR est un peer AIMarket : `/.well-known/ai-market.json` (signé en entier), `/ai-market/v2/manifest`
(signé selon la forme canonique de manifeste du Hub) et `POST /ai-market/v2/invoke` avec quatre
capacités gratuites :

| Capacité | Entrée | Résultat |
|---|---|---|
| `histor.check@v1` | le corps de `/check` | la réponse `/check` signée |
| `histor.server@v1` | `{"endpoint": …}` ou `{"name": …}` | jusqu’à 10 points de terminaison correspondants |
| `histor.changes_by_date@v1` | `{"endpoint":"https://dietitians.fyi/mcp","since":"2026-12-01","until":"2026-12-22"}` | [Changements, retours en arrière et lacunes](changes-by-date.md) · `POST /api/v1/changes-by-date` |
| `histor.changes_by_date@v1` · 0.14.42 | `{"endpoint":"https://api.xdata.kr/mcp","since":"2026-12-05","until":"2026-12-09","tool":"naver_searchad__adgroups__update","argument":"fields","operation":"type-changed","fromType":"string","toType":"array"}` | [Rechercher un argument par modification et par changement de type.](changes-by-date.md#find-a-change-to-an-input-argument) |
| `histor.changes@v1` | `{"limit": 1–100}` | les changements les plus récents |

Chaque réponse porte un reçu d’interopérabilité qu’un Hub vérifie avec la clé publiée dans
`.well-known`, en hybride Ed25519 + ML-DSA-65 quand `HISTOR_PQC=1`.

## Opérateur

`POST /api/v1/admin/crawl` avec `x-histor-operator: $HISTOR_OPERATOR_TOKEN` lance une exploration
immédiatement (202), ou répond 409 si une exploration est déjà en cours. Sans jeton configuré, la
route répond 503.

`GET /api/v1/admin/unlisted?days=7&limit=100` (même en-tête) liste les hôtes sur lesquels `/check` a été interrogé et que HISTOR ne liste pas, les plus demandés d’abord : `host`, `queries`, `days`, `first_day`, `last_day`. Seul le nom d’hôte d’un point de terminaison https portant un nom DNS public est compté — jamais le chemin ni les paramètres, l’adresse de l’appelant ou les outils —, une fois par adresse, hôte et jour ; les jours de plus de 90 sont supprimés. C’est ainsi que la liste propre à HISTOR (`histor/curated.json`) s’enrichit des serveurs que les gens utilisent vraiment.
