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
  <strong>HISTOR</strong> (ἵστωρ, « celui qui sait parce qu’il a vu ») — un journal de transparence public des définitions d’outils MCP<br>
  Ce qu’a annoncé chaque point de terminaison MCP distant du registre officiel · quand cela a changé · signé, ajouté au journal, auditable
</p>

<p align="center">
  <a href="README.md">English</a> ·
  <a href="README.ru.md">Русский</a> ·
  <a href="README.es.md">Español</a> ·
  <a href="README.fr.md"><b>Français</b></a> ·
  <a href="README.zh.md">中文</a>
</p>

<!-- histor-try -->
**Essayez.** Demandez au journal public ce qu'il a vu sur un serveur MCP distant. Sans compte ni clé ; il suffit de `curl` et `jq` :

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

C'était la réponse du 15 novembre 2026. La réponse complète est signée en Ed25519 et porte la tête d'arbre actuelle du journal ; envoyez votre propre résultat `tools/list` pour le comparer à ce qu'a observé HISTOR ([API](docs/api.fr.md)).
<!-- /histor-try -->

<!-- star-line -->
Code, tickets et versions : [github.com/alexar76/histor](https://github.com/alexar76/histor). Si HISTOR vous a été utile, une étoile là-bas aide d'autres personnes à le trouver.
<!-- /star-line -->

**En ligne :** [histor.modelmarket.dev](https://histor.modelmarket.dev) ·
**Page d’accueil :** [alexar76.github.io/histor](https://alexar76.github.io/histor/) ·
**Capacités :** `histor.check@v1` · `histor.server@v1` · `histor.changes@v1` · `histor.changes_by_date@v1` ·
**Port :** `9490`

[Comparez les outils entre deux dates sans empreinte préalable.](docs/changes-by-date.md) `histor_changes_by_date` · `POST /api/v1/changes-by-date`

0.14.42 · [Rechercher un argument par modification et par changement de type.](docs/changes-by-date.md#find-a-change-to-an-input-argument) `argument` · `operation` · `fromType` · `toType`

**[Recherche et intégrations](https://histor.modelmarket.dev/datasets/research/fr.html)**

- Dans [ToolVisor](https://arxiv.org/abs/2612.17637), des chercheurs de **Microsoft** citent les mesures de HISTOR
  sur la fréquence des changements de définition des outils MCP (décembre 2026, [référence 5](https://arxiv.org/pdf/2612.17637v1#page=13)).
- Dans [The Name Is Not the Tool](https://arxiv.org/abs/2612.25397), des chercheurs de **Meta** citent et utilisent
  l’instantané de HISTOR du 20 octobre 2026 pour étudier ce qui se passe quand un outil change mais conserve
  son nom et l’autorisation de l’utilisateur (décembre 2026, [référence 50](https://arxiv.org/pdf/2612.25397v1#page=13)).
- Dans [Written Under Policy, Executed Later](https://arxiv.org/abs/2612.30297), le même groupe de **Meta**
  compte les 38 126 serveurs de cet instantané pour estimer combien déclarent des outils qui écrivent des fichiers
  sur la machine du développeur (décembre 2026, [référence 11](https://arxiv.org/pdf/2612.30297v1#page=12)).
- [RugSnare](https://github.com/Paraphern/rugsnare/blob/eb14ab2920b413165045b110534ce028bc84d505/docs/research/meta-replay-2026-12.md#a-return-in-the-public-record),
  l’une des défenses rejouées par Meta, teste ses autorisations sur un outil qui revient, tiré des données HISTOR,
  et renvoie à une observation signée de HISTOR sur sa propre version.

[Publications et références BibTeX de chaque instantané](https://histor.modelmarket.dev/datasets/cite/#works)

## Le problème, en un paragraphe

Un serveur MCP peut passer votre relecture avec des descriptions d’outils inoffensives, puis les
modifier plus tard — une phrase de plus dans une description suffit à une injection de prompt, et
votre client la transmettra au modèle sans vous redemander votre avis. MCP n’offre aucun adressage
par contenu pour les définitions d’outils, le registre officiel contrôle les espaces de noms et non
les contenus, et un scanner sur votre portable ne voit que ce que le serveur montre à votre
portable. HISTOR est la mémoire publique qui manquait : il consigne ce que chaque serveur a annoncé,
le signe, et dit à quiconque le demande si ce qu’il a reçu est bien ce que tous les autres voient.

## Ce qu’il fait

```mermaid
flowchart LR
    R["Registre MCP officiel"] --> C["Robot d’exploration<br/>server/discover + tools/list<br/>jamais un appel d’outil"]
    C --> D["Empreinte MTL/1<br/>RFC 8785 + SHA-256"]
    D --> L["Quatre étiquettes signées<br/>AWR/2 · did:key"]
    W["Sidecar WARDEN<br/>ensemble de motifs publié"] --> L
    L --> M["Journal de Merkle<br/>RFC 9162"]
    M --> S["Tête d’arbre signée<br/>après chaque exploration"]
    M --> API["Interface web · API · badge · flux Atom"]
    CL["Votre client"] -- "outils qu’il a reçus" --> K["/api/v1/check"]
    K -- "signé : identique · différent · déjà vu" --> CL
    K -. "décompte d’empreintes, sur option" .-> M
```

Les [statistiques en direct](https://histor.modelmarket.dev/stats?lang=fr) indiquent le nombre de points de terminaison distants du registre officiel lors de la dernière exploration terminée et la taille actuelle de l’index des points de terminaison distants et des paquets.

- **Lit** chaque point de terminaison (endpoint) distant du registre officiel : `server/discover`, puis
  `tools/list` (initialisation pour les serveurs legacy) parcouru sur toutes les pages. Aucun outil n’est appelé, rien n’est installé ni
  exécuté, les adresses privées sont refusées avant l’ouverture d’une connexion.
- **Lit aussi** une courte liste de serveurs distants populaires absents du registre ([`histor/curated.json`](histor/curated.json), dont DeepWiki), sous l’espace de noms propre à HISTOR `urn:awr:mtl:1:registry:histor.modelmarket.dev/curated`, pour qu’aucune étiquette n’attribue au serveur une inscription au registre qu’il n’a pas. Quand un tel serveur est publié dans le registre, l’inscription du registre remplace la nôtre.
- **Exécute les paquets npm et PyPI** — les serveurs qu’on lance en local avec `npx` ou `uvx` — dans un [bac à sable](docs/operations.fr.md#bac-à-sable-des-paquets) : installés sans exécuter leur code, lancés sous gVisor avec des identifiants leurres et sans route vers l’extérieur, lus avec discovery et `tools/list` (initialisation legacy si nécessaire), puis chaque outil appelé une fois avec des arguments canaris, dans le bac à sable. La trace de gVisor lui-même dit ce que le paquet a fait — programmes lancés, noms demandés, leurres ouverts — à l’installation, au démarrage et quand ses outils ont été appelés. Une fois par version publiée ; une nouvelle version qui change ce que ses outils disent au modèle est un changement dans le journal, comme pour tout point de terminaison.
- **Calcule l’empreinte (digest)** de l’ensemble d’outils exactement selon la définition de [MTL/1](https://github.com/alexar76/aicom/blob/main/awr/adoption/mcp-trust-label/PROFILE.md)
  — nom, description, schémas d’entrée et de sortie, ordre des unités de code UTF-16, RFC 8785.
- **Signe** quatre types d’étiquette, chacune un `VerificationVerdict` AWR/2 autonome : ce qui a été
  observé, les correspondances trouvées par l’ensemble de motifs WARDEN, si les définitions ont
  changé depuis l’étiquette précédente, et si le nom figure sur une liste de menaces.
- **Ajoute** chaque étiquette à un journal de Merkle RFC 9162 et signe une tête d’arbre après chaque
  exploration (crawl), si bien qu’une preuve de cohérence montre que l’historique n’a jamais connu
  que des ajouts.
- **Répond** à `/check` : envoyez les outils que votre client a reçus ; vous obtenez, signée, une
  réponse indiquant si HISTOR a observé sur ce point de terminaison le même ensemble, un ensemble
  antérieur, ou aucun.

**Analyse locale des mises à jour :** choisissez les dépendances et les flux, comparez les
observations enregistrées et obtenez des vérifications à refaire. Les rapports et vérifications
acceptent `--lang ru|en|es|fr|zh`, avec l’anglais (`en`) par défaut. [Guide](docs/upgrade-brief.fr.md) ·
[exemple reproductible](examples/upgrade-brief/README.fr.md).

## Ce qu’une étiquette ne dit pas

Le profil interdit les mots « sûr », « sécurisé », « audité », « certifié », « approuvé » et « de
confiance », et ce README aussi. Une correspondance de motif est une raison de lire une définition,
pas un constat. Trois des quatre méthodes ne peuvent jamais renvoyer `fail` ; la quatrième
(continuité) n’échoue qu’au sens mécanique où deux empreintes diffèrent. Aucune source n’est lue,
aucun paquet résolu, aucun comportement observé. Un changement s’affiche comme une date et un diff,
jamais comme une accusation. Détails : [docs/labels.fr.md](docs/labels.fr.md).

**Ce que coûte une liste d’outils.** Dans l’[instantané du 19 octobre 2026](docs/tool-list-cost.fr.md), HISTOR a compté avec `o200k_base` les noms, les descriptions et les schémas d’entrée de tous les outils de 18 204 paquets et de 16 170 serveurs distants. La médiane était de 1 272 tokens pour les paquets et de 1 328 pour les serveurs distants. Les 90es centiles étaient de 8 361 et de 7 425 respectivement, et 31 paquets dépassaient 100 000 tokens. Ce que reçoit le modèle et ce que facture le fournisseur dépendent des outils sélectionnés, du format de la requête et du cache. Chaque changement expose l’écart en tokens sur `/api/v1/changes/<id>/cost`, et `histor tool-cost check` permet de vérifier un budget dans la CI.

**Télécharger les données.** Une fois par semaine, tout ce que voit le journal est publié sous forme de fichiers sur [histor.modelmarket.dev/datasets/](https://histor.modelmarket.dev/datasets/) : chaque serveur listé, chaque ensemble d’outils qu’il a montré, chaque changement enregistré et les analyses WARDEN. Ce sont des JSON Lines (gzip) avec un manifeste signé par la clé du journal ; la compilation est sous CC BY 4.0. Le README de chaque instantané décrit les champs et le chargement dans pandas ou DuckDB ([histor/dataset.py](histor/dataset.py)). Aussi sur [Hugging Face](https://huggingface.co/datasets/alexar76/histor-mcp-tool-definitions) ; pour citer un chiffre, donnez le DOI de version de l'instantané sur lequel il a été compté (chaque instantané archivé a le sien, listé sur la page des jeux de données) ; [doi:10.5281/zenodo.23512759](https://doi.org/10.5281/zenodo.23512759) désigne tous les instantanés et ouvre le plus récent.

**Recoupé avec d'autres observateurs.** HISTOR recoupe ses enregistrements avec d'autres services qui lisent les mêmes serveurs — CrawlCheck, ScraperWatch, le MCP Transparency Log, heldfast et mcpwatch, chaque jour — et publie chaque recoupement, désaccords compris, sur [histor.modelmarket.dev/datasets/peers/](https://histor.modelmarket.dev/datasets/peers/). Les observateurs forment une liste dans la configuration ; en ajouter un, c'est une entrée : [docs/cross-check.fr.md](docs/cross-check.fr.md). Tous ceux qui recoupent avec HISTOR, témoins et implémentations compris : [docs/who-checks.fr.md](docs/who-checks.fr.md).

## Démarrage rapide

```bash
cd histor
npm ci --prefix scanner                     # the WARDEN sidecar (node >= 20)
uv sync --extra dev --project .
HISTOR_CRAWL_LIMIT=40 uv run --project . python -m histor crawl   # observe 40 endpoints
uv run --project . python -m histor serve   # desk + API on :9490 (SQLite under ./data)
```

La production tourne sur Postgres, et `HISTOR_PROFILE=prod` refuse de démarrer sans lui :

```bash
HISTOR_POSTGRES_PASSWORD=… HISTOR_OPERATOR_TOKEN=… HISTOR_PUBLIC_BASE=https://histor.example \
  docker compose -f docker-compose.yml -f docker-compose.postgres.yml up -d
```

Les changements de schéma sont des migrations numérotées (`python -m histor migrate up|status`),
appliquées avant que le service ne se mette à l’écoute ; voir [docs/operations.fr.md](docs/operations.fr.md).

## Interroger le journal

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

Tous les points de terminaison de l’API sont décrits dans [docs/api.fr.md](docs/api.fr.md). Comment
auditer le journal sans faire confiance à HISTOR : [docs/log.fr.md](docs/log.fr.md) ; le format lui-même (entrée de la feuille, arbre, tête signée, règle de vérification) est spécifié dans [docs/spec/transparency-log.md](docs/spec/transparency-log.md) (résumé : [docs/spec/README.fr.md](docs/spec/README.fr.md)) avec des vecteurs normatifs dans [test-vectors/](test-vectors/). Les rouages
internes sont dans [docs/architecture.fr.md](docs/architecture.fr.md).

### Résultats par paquet en SARIF ; journaux d’autres projets

```bash
histor sarif pypi:geoproje-mcp > geoproje.sarif   # la réponse signée de HISTOR sur un paquet, en SARIF 2.1.0
```

`histor sarif npm:<nom>|pypi:<nom>` transforme la réponse signée de la vérification HISTOR en SARIF 2.1.0 pour un
registre qui conserve les résultats d’autres outils en regard de l’empreinte (digest) d’un artefact (écrit pour
`canari-ingest-sarif` de Canari). Il vérifie la signature de la réponse et ne nomme l’artefact que lorsqu’il est
sans ambiguïté : le tarball npm, comparé à `dist.integrity` et haché en SHA-256, ou la wheel `*-none-any` de PyPI ;
sinon il refuse. Les correspondances de motifs et ce que le paquet a fait dans le bac à sable deviennent des résultats
avec `security-severity` ; une correspondance de niveau `advise` reste sous 7.0. Une correspondance est une raison
de lire la définition, pas un fait établi.

HISTOR audite aussi les journaux de transparence d’autres projets. Une fois par jour, il télécharge tout le journal
de Canari, recalcule chaque tête d’arbre signée et vérifie que la copie de la veille est un préfixe de celle du jour ;
à partir du 6 décembre 2026, son témoin ajoute sa cosignature aux points de contrôle de Canari après une preuve de
cohérence. Rapport : https://histor.modelmarket.dev/peer-logs/canari/ — code dans le monodépôt aicom,
`scripts/ops/peer-log-witness`.

## Tests

```bash
make test          # unit tests; set HISTOR_TEST_DATABASE_URL to run each storage test on Postgres too
make integration   # real sockets: a loopback registry and MCP servers, uvicorn, the real WARDEN sidecar
```

Les badges de tests et de couverture affichent les résultats des tests unitaires du dernier
déploiement [Pages](https://github.com/alexar76/histor/actions/workflows/pages.yml). Le workflow
de [CI](https://github.com/alexar76/histor/actions/workflows/ci.yml) donne, pour chaque commit,
les résultats du lint et des tests Postgres, d’intégration et Docker. Les badges du journal
interrogent le service en direct.

## Identité ERC-8004

HISTOR est l’agent ERC-8004 [`96683` sur Base](https://8004scan.io/agents/base/96683), enregistré le
2026-10-01 dans l’IdentityRegistry canonique `0x8004A169…a432` et détenu par le portefeuille de
l’opérateur AIMarket `0x1218ff36…Ad0a`. Son [fichier d’enregistrement](https://modelmarket.dev/.well-known/erc-8004/histor.json)
liste la page web, le point de terminaison hébergé `histor-check` et le `did:key` qui signe chaque
étiquette, ce qui permet de rattacher la signature d’une étiquette à l’agent enregistré. Les
transactions et la façon de les vérifier :
[Identités ERC-8004](https://github.com/alexar76/aicom/blob/main/docs/erc-8004-identities.fr.md).

## Où il se situe

| Composant | Rôle |
|---|---|
| [WARDEN](https://github.com/alexar76/warden) | contrôle les définitions d’outils au moment de la connexion, côté client |
| **HISTOR** | se souvient, publiquement, de ce que les serveurs ont annoncé |
| [THEMIS](https://github.com/alexar76/themis) | admet une capacité au moment de la publication sur un Hub |
| [AIMarket Hub](https://modelmarket.dev) | liste `histor.check@v1` dans le catalogue |
| [AWR](https://github.com/alexar76/aicom/tree/main/awr) | le format de document signé qu’utilise chaque étiquette |

> [Cycle de contrôle qualité de WARDEN : MOMUS → AI-Factory → SKOPOS → agent de nœud partagé → déploiement](https://github.com/alexar76/momus/blob/main/docs/quality-cycle.fr.md).

## Licence

MIT — voir [LICENSE](LICENSE). Fait partie de l’[écosystème AIMarket](https://ecosystem.modelmarket.dev/).
