# Ce que dit une étiquette — et ce qu’elle ne dit pas

> 🌐 [English](labels.md) · [Русский](labels.ru.md) · [Español](labels.es.md) · **Français** · [中文](labels.zh.md)

Chaque étiquette émise par HISTOR est une étiquette [MTL/1](https://github.com/alexar76/aicom/blob/main/awr/adoption/mcp-trust-label/PROFILE.md) :
un `VerificationVerdict` AWR/2 autonome, signé par le `did:key` du journal, dont la signature se
contrôle hors ligne avec n’importe quel vérificateur AWR/2. HISTOR est, à notre connaissance, le
premier émetteur de ce profil face à de vrais serveurs.

## Le sujet

Les vues masquant nombres ou espaces aident la revue sans remplacer le digest MTL canonique littéral. Une modification numérique n’est pas nécessairement cosmétique : le prix peut changer sans le schéma. Distinguer descriptions, schémas, composition, indicateurs superposés et preuves manquantes : [limites des mesures](measurement-limits.fr.md).

Une étiquette porte sur la paire **(identité du serveur, ensemble d’outils annoncé)** — pas sur le
code, ni sur le paquet, ni sur l’éditeur. Le sujet est un descripteur de serveur MCP (MCP Server
Descriptor) :

```json
{
  "mtl": "1",
  "server": { "name": "io.example/weather", "registry": "urn:awr:mtl:1:registry:registry.modelcontextprotocol.io" },
  "toolSet": { "count": 2, "names": ["get_weather", "list_cities"], "digestSRI": "sha256-…" },
  "artifact": { "transport": "streamable-http", "endpoint": "https://example.com/mcp" }
}
```

Le descripteur ne porte aucun horodatage et, dans HISTOR, aucune version : un serveur inchangé
produit chaque jour la même empreinte (digest) de sujet, si bien que détecter un changement revient
à comparer deux empreintes. (Une montée de version au registre avec des outils identiques ne doit
pas se lire comme « les définitions ont changé ».)

```mermaid
flowchart LR
    T["résultat de tools/list<br/>(toutes les pages)"] --> N["normaliser chaque outil<br/>name · description ·<br/>inputSchema · outputSchema?"]
    N --> O["trier par unités de code UTF-16<br/>(ni la locale, ni les points de code)"]
    O --> J["JSON canonique RFC 8785"]
    J --> H["SHA-256 → empreinte de l’ensemble d’outils"]
    H --> D["descripteur"]
    D --> J2["RFC 8785"] --> H2["SHA-256 → empreinte du sujet<br/>= verifiedWork.digestSRI"]
```

Les nombres sont lus comme des doubles IEEE 754 et écrits comme le prescrit RFC 8785, c’est-à-dire
comme les écrit `JSON.stringify` : `0.5`, `1e+21`, `5` pour `5.0`. Jusqu’à MTL/1.1 (31 octobre 2026),
un ensemble contenant un nombre fractionnaire dans ses schémas n’avait pas d’empreinte (`MTL-NUM-001`),
pas plus qu’un ensemble vide ou qui répète un nom ; ce jour-là, 5 159 serveurs lus par HISTOR
étaient dans ce cas, dont 4 941 à cause d’une fraction. Désormais seule une entrée sans nom
(`MTL-SUBJ-001`) ou un nombre sans double (`1e400`, `MTL-NUM-001`) laisse un ensemble sans empreinte,
et un ensemble qui ne contient que des entiers garde les mêmes octets et la même empreinte qu’avant.
Un ensemble qui reçoit sa première empreinte n’est pas compté comme un changement. Depuis le
22 novembre 2026, un troisième cas s’y ajoute : un schéma imbriqué sur plus de 512 niveaux, le tableau
des outils comptant pour le niveau 1 (`mcp-tool-set-digest/1`, section 12 ; `MTL-SUBJ-005`) ;
auparavant HISTOR refusait comme erreur de protocole toute réponse imbriquée sur plus de 128 niveaux.

## Les quatre méthodes

| Méthode | Émise | `pass` | `fail` | `inconclusive` |
|---|---|---|---|---|
| `tool-set-observation` | la première fois qu’une cible présente un ensemble d’outils | ensemble d’outils parcouru en entier, empreinte calculée | **jamais** | une entrée sans nom ; un nombre sans double |
| `tool-def-pattern-scan` | à chaque nouvelle observation, et de nouveau quand l’ensemble de motifs de WARDEN change | aucun motif ne correspond | **jamais** | une ou plusieurs correspondances, chacune listée avec son niveau |
| `tool-set-continuity` | à chaque exploration (crawl), à ≥ 20 h d’écart, dès qu’une étiquette antérieure existe | même empreinte de sujet que l’étiquette antérieure | les empreintes diffèrent | pas d’empreinte d’un des deux côtés ; l’observation actuelle a échoué |
| `name-threat-match` | à chaque nouvelle observation | nom et point de terminaison (endpoint) ne figurent dans aucun enregistrement | **jamais** | un enregistrement correspond (un signal de nommage, pas une preuve concernant le code) |

`fail` n’existe que pour la continuité, parce qu’il s’agit d’une affirmation mécanique sur deux
empreintes consignées. Une correspondance de motif ne peut pas établir qu’une définition est fautive
— l’ensemble de motifs livré signale un outil qui prend légitimement un `api_key` —, si bien que le
résultat honnête autre que `pass` est `inconclusive`, et chaque correspondance porte son niveau
WARDEN : les règles `block` peuvent refuser une connexion dans WARDEN, les règles `advise` jamais.
Les étiquettes ne portent **aucun score** : le seul nombre disponible serait un produit de constantes
des contrôles, et le publier comme un score de sécurité de 0 à 1 serait la chose la plus trompeuse
qu’une étiquette puisse faire.

## Comment l’interface web les affiche

MTL/1 §9.2 s’impose à tout registre qui affiche des étiquettes, et l’interface web comme les badges
de HISTOR lui-même s’y conforment.

| Résultat | Affiché comme | Jamais comme |
|---|---|---|
| observation `pass` | « Définitions d’outils épinglées le ‹date› » | « Vérifié », « Audité » |
| continuité `pass` | « inchangé depuis le ‹date› » | « Stable et sécurisé » |
| continuité `fail` | « les définitions d’outils ont changé le ‹date› », en ambre, avec le diff | « Compromis », « rug pull détecté » |
| analyse `inconclusive` | « N motifs correspondent — lisez la définition », neutre | « Échec », « Dangereux », rouge |
| pas d’étiquette | « non observé » + le statut | « Échec », ou classé en dessous d’un inconclusive |

## Vérifier une étiquette soi-même

```bash
curl -sS https://histor.modelmarket.dev/api/v1/labels/<label-id> -o label.json
pip install awr                                 # the AWR/2 reference implementation
python -m awr verify label.json                 # "valid": true, "profile": null (a verdict is not a receipt)

# Recompute the subject digest from the evidence, as MTL/1 §4.6 asks a registry to:
curl -sS https://histor.modelmarket.dev/api/v1/descriptors/<subject-digest> -o msd.json
python -m awr digest msd.json                    # must equal credentialSubject.verifiedWork.digestSRI
```

Les éléments de preuve cités par une étiquette sont servis par empreinte et ne changent jamais :
`/api/v1/toolsets/<sri>`, `/api/v1/descriptors/<sri>`, `/api/v1/pattern-sets/<sri>`,
`/api/v1/record-sets/<sri>`. Un consommateur devrait les mettre en cache par empreinte dès qu’il
reçoit une étiquette, pour que l’étiquette garde son sens même si HISTOR disparaît.

## Indications (hints) : le digest des extras (depuis le 5 décembre 2026)

Le digest du sujet couvre les noms, les descriptions et les schémas. Les annotations comme `readOnlyHint`, les titres
et `_meta` en sont exclus. Depuis la révision 1.3 du profil (5 décembre 2026), chaque étiquette d’observation et de
continuité nomme aussi le digest des extras de l’ensemble dans `mcpTrustLabel.toolSet.extras` (profil
`mcp-tool-set-digest/1#8.1`, ou `"none": true` pour un ensemble dont les outils n’en portent aucun), avec la preuve
`mcp-tool-extras`. Une étiquette de continuité porte celui de l’étiquette précédente sous `priorExtras`, et une
indication qui bouge alors que les définitions restent les mêmes reçoit sa propre étiquette de continuité lors de la
lecture qui l’a vue. Le verdict ne couvre toujours que le digest du sujet. Une étiquette antérieure à 1.3 ne nomme aucun
digest des extras, et son silence ne dit rien des indications.

Le corps des extras est servi par digest, comme les autres preuves : `/api/v1/tool-extras/<sri>`. Avec l’ensemble
(`/api/v1/toolsets/<sri>`), il donne les digests par outil de chaque outil (`mcp-tool-set-digest/1`, section 9) : un
enregistrement qui nomme un outil par ces deux digests, comme un enregistrement d’interprétation AMEP ou le journal
d’une passerelle, peut donc être comparé exactement à l’ensemble que couvre une étiquette :

```bash
python3 pair_in_label.py --digest-lib mcp-tool-set-digest/implementations/python \
  <label id> <tool> <contract hex> <extras hex>
```

Un enregistrement qui donne l’heure d’un appel plutôt qu’une étiquette se vérifie contre l’étiquette qui vaut pour ce
moment. `/api/v1/servers/<id>?at=<heure>` renvoie, dans `labelsAt`, les étiquettes d’observation et de continuité de la
dernière lecture de HISTOR à cette heure ou avant (`atOrBefore`) et de sa première lecture après (`after`), aussi loin
que remonte l’heure. Une lecture dit ce que le serveur servait au moment où elle a été faite ; entre deux lectures, le
journal ne dit rien, et seule une étiquette de révision 1.3 ou ultérieure peut trancher une indication (hint). Le
script prend l’id du serveur et l’heure à la place de l’étiquette, et affiche l’écart entre la lecture et l’heure :

```bash
python3 pair_in_label.py --digest-lib mcp-tool-set-digest/implementations/python \
  --server <server id> --at <RFC 3339 time> <tool> <contract hex> <extras hex>
```

Le script, et un exemple détaillé avec un outil dont `readOnlyHint` est passé de false à true alors que sa
description dit qu’il écrit sur le disque : [amep-worked-example-2026-12-04](https://github.com/alexar76/aicom/tree/main/artifacts/amep-worked-example-2026-12-04) (monodépôt aicom).

## Vu par quel compte : serveurs lus avec connexion (depuis le 1er janvier 2027)

Certains serveurs ne listent leurs outils qu'après connexion, et ce qu'ils listent peut dépendre du compte, de son
offre et de ses droits. HISTOR en lit une quarantaine avec ses propres comptes, créés pour cela et vides. Depuis la
révision 1.4 du profil, une étiquette sur une telle lecture le dit dans la signature : `mcpTrustLabel.access`
(`signedIn`, `account`, `method`), et `scope` ajoute que l'ensemble est celui annoncé au compte connecté de HISTOR et
qu'un autre compte ou une autre offre peut voir plus ou moins d'outils. Une étiquette de continuité dont l'étiquette
précédente a été lue avec un autre accès porte celui de la précédente en `priorAccess`, et son scope dit qu'une
différence peut être une différence de point de vue. Sur une étiquette 1.4, l'absence d'`access` signifie que
l'ensemble a été lu sans identifiants ; une étiquette antérieure à 1.4 ne dit rien à ce sujet. Les premières lectures
avec connexion du 1er janvier 2027 ont été étiquetées en 1.3 : chacun de ces serveurs reçoit une étiquette de
continuité nommant le compte à sa lecture suivante.

## Limites connues, énoncées dans chaque étiquette

La phrase `scope` de chaque étiquette se trouve à l’intérieur de la signature, si bien qu’aucun
gabarit de page ne peut l’atténuer :

- texte annoncé uniquement — aucune source lue, aucun paquet résolu, aucun outil invoqué ;
- un serveur peut servir des définitions identiques et changer de comportement ;
- un serveur peut montrer des définitions différentes à des clients différents ; un robot
  d’exploration unique ne peut pas le voir, c’est pourquoi `/check` existe et pourquoi un second
  observateur, exploité séparément, est la prochaine étape ;
- l’heure d’observation est une assertion de HISTOR ; le journal rend impossible de la modifier
  après coup, pas impossible d’avoir menti à son sujet sur le moment ;
- les points de terminaison derrière une authentification répondent 401 à HISTOR et sont consignés
  comme non observés.
