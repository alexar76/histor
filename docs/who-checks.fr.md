# Qui recoupe avec HISTOR

[English](who-checks.md) · [Русский](who-checks.ru.md) · [Español](who-checks.es.md) · [Français](who-checks.fr.md) · [中文](who-checks.zh.md)

Un enregistrement vaut ce que peuvent y trouver ceux qui le vérifient. Cette page recense les parties extérieures qui
recoupent leurs propres données avec HISTOR, cosignent son journal, implémentent son condensé ou le citent dans leur
travail. Chaque ligne renvoie à leur propre publication, pour lire l’affirmation là où elle a été faite. Figurer ici
ne dit rien de ce qu’ils pensent d’HISTOR. Mis à jour le 2026-12-09.

## Observateurs qui recoupent chaque jour leurs lectures avec celles d’HISTOR

Chacun lit lui-même les serveurs du registre MCP. HISTOR compare les deux enregistrements chaque jour et publie chaque
recoupement, désaccords compris, sur https://histor.modelmarket.dev/datasets/peers/ ([méthode](cross-check.fr.md)).

| Observateur | Ce qu’il publie | Recoupé depuis |
|---|---|---|
| [CrawlCheck](https://crawlcheck.io/spec/mcp-lockfile) | condensés d’ensembles d’outils (son `jcs_v1` est le condensé MTL/1) | 2026-11-07 |
| [ScraperWatch](https://scraperwatch.com/mcp-changes/) | changements champ par champ des définitions d’outils | 2026-11-01 |
| [MCP Transparency Log](https://github.com/yassinht/mcp-transparency-log) | condensés des serveurs distants du registre | 2026-11-27 |
| [heldfast](https://github.com/rufat325/heldfast-feed) | empreintes par outil | 2026-11-27 |
| [mcpwatch](https://www.mcpwatch.io) | condensés calculés avec l’implémentation de référence ([a demandé à entrer](https://github.com/alexar76/histor/issues/15)) | 2026-12-09 |

Là où HISTOR ne peut pas lire un serveur parce que son robots.txt ne l’y autorise pas, les lectures des autres
observateurs sont les seules qui existent. La page du serveur les montre comme les leurs, pas comme celles d’HISTOR, et
`/api/v1/stats/robots` compte ces serveurs.

## Témoins qui cosignent le journal d’HISTOR

HISTOR envoie chaque nouveau checkpoint de son journal à des témoins extérieurs (C2SP tlog-witness). Un témoin ne cosigne
qu’un checkpoint qui prolonge celui qu’il détient déjà ; un journal qui réécrit son histoire est donc refusé. Le
8 décembre 2026, c’est arrivé, et ils l’ont refusé (compte rendu : `artifacts/histor-host-move-2026-12-08` dans le dépôt
aicom). Le dernier checkpoint cosigné : https://histor.modelmarket.dev/api/v1/log/checkpoint/cosigned

| Témoin | |
|---|---|
| witness.stagemole.eu | cosigne |
| markovianprotocol.com/witness | cosigne |
| staging.witness.transparency.goog/ring-any-bells (Google, staging) | cosigne, deux clés |
| crawlcheck.io/witness | cosigne |
| witness.navigli.sunlight.geomys.org | cosigne |
| krabbel.ct.ipng.ch | cosigne |
| witness.gdbsecurity.com | ne cosigne plus depuis le 2026-12-08 : il détient un checkpoint de l’histoire qu’HISTOR a abandonnée ce jour-là |

HISTOR vérifie à son tour un autre journal chaque jour : celui de Canari (https://histor.modelmarket.dev/peer-logs/canari/).

## Implémentations du condensé

Le condensé d’ensemble d’outils ([mcp-tool-set-digest/1](https://github.com/alexar76/mcp-tool-set-digest), MTL/1 dans les
étiquettes d’HISTOR) est la valeur que tous les précédents comparent.

- Une implémentation indépendante en Node de bcrypto0 concorde sur tous les vecteurs de test ([rapport](https://github.com/alexar76/mcp-tool-set-digest/issues/1)).
- mcpwatch utilise l’implémentation de référence et passe les 93 vecteurs dans sa CI ([histor#15](https://github.com/alexar76/histor/issues/15)).
- Le lockfile de CrawlCheck conserve la même valeur sous `jcs_v1.tools_sha256` ; vérifié le 2026-11-07 sur ses vecteurs
  et six ensembles d’outils ([cross-check.fr.md](cross-check.fr.md)).
- Le fichier lock de WARDEN la conserve sous `mtlDigest` ; les 2 et 9 décembre 2026, il concordait avec le lock de
  CrawlCheck pour chaque serveur lu par les deux.

## Spécifications et propositions qui citent HISTOR ou son condensé

- **AMEP**, liaison MCP, section 4.1 : la définition sur laquelle une interprétation s’est appuyée est désignée par ses
  condensés par outil de mcp-tool-set-digest/1, et les étiquettes d’HISTOR sont citées par ID ([stafordtituss/amep#109](https://github.com/stafordtituss/amep/pull/109), fusionnée le 2026-12-07).
  La page des preuves d’AMEP cite HISTOR et WARDEN ([amep#131](https://github.com/stafordtituss/amep/pull/131)).
- **AAIF, groupe sécurité et vie privée**, guide de bonnes pratiques : un exemple de `readOnlyHint` qui a changé alors
  que l’outil continuait d’écrire, tiré des enregistrements d’HISTOR ([aaif/wg-security-and-privacy#58](https://github.com/aaif/wg-security-and-privacy/pull/58), ouverte).
- **A2A**, proposition d’extension « Delegated Authority Evidence » : cite les enregistrements d’appels de WARDEN parmi
  les implémentations qui émettent déjà les preuves qu’elle lit ([a2aproject/A2A#2585](https://github.com/a2aproject/A2A/issues/2585), ouverte).
- **OWASP Agentic-Evidence** : l’ADR-0016 donne au condensé d’un descripteur un profil nommé (fusionné le 2026-12-06 au
  statut Proposed) ; la discussion cite MTL/1 parmi les profils externes ([OWASP/Agentic-Evidence#4](https://github.com/OWASP/Agentic-Evidence/issues/4)).

## Outils qui interrogent HISTOR

- Le « MCP tool check » de minia2a.uk envoie une liste d’outils à `/api/v1/check` d’HISTOR et affiche la réponse.
- Le README d’un serveur peut porter le badge d’HISTOR ; `viveka-oracle` de Homo Universalis le porte, et les annuaires
  qui affichent le README l’emportent avec lui.

## Être ajouté

Un observateur qui publie des condensés MTL/1 a besoin d’une entrée dans la liste d’HISTOR ([cross-check.fr.md](cross-check.fr.md),
« Ajouter un observateur ») ; ouvrez une issue sur https://github.com/alexar76/histor . De même pour l’opérateur d’un témoin
qui veut les checkpoints d’HISTOR, ou un projet qui cite HISTOR et manque ici.
