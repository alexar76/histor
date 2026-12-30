#!/usr/bin/env python3
"""Build a dated, static /datasets/research/ from reviewed evidence.

Run python3 scripts/research_index.py OUT for a local build. On the host,
pass --publish with the nginx web root to switch to a complete build.
"""
import argparse
import json
from html import escape
from pathlib import Path
from shutil import copyfile
from tempfile import mkdtemp

from cite_index import ASGP_SPLIT, ASGP_V6, META_ARTIFACT, RUGSNARE_CHECKS, WORKS

SOURCE = Path(__file__).resolve().parents[1] / "docs" / "research"
SITE = "https://histor.modelmarket.dev/datasets/research/"
LANGS = {"en": "English", "ru": "Русский", "fr": "Français", "es": "Español", "zh": "中文"}
NOTE = "checkpoint-104243.txt"
KEYS = "ed25519-104243.txt"
SLIDES = "https://datatracker.ietf.org/meeting/127/materials/slides-127-dawn-"
MDI = SLIDES + "05-architecture-minimum-public-discovery-information-requirements-and-common-semantics-01"
ARD = SLIDES + "10-protocols-agentic-resource-discovery-ard-architecture-initial-contact-and-lookup-02"
DRAFT = "https://datatracker.ietf.org/doc/html/draft-cui-dawn-mdi-model-02#appendix-C-3"
STUDY = ("https://modelmarket.dev/blog/45-of-remote-mcp-servers-changed-their-tool-definitions-"
         "in-four-weeks-the-log-is-now-a-dataset/")
LIST = "https://github.com/transparency-dev/witness-network/commit/37c08434de7b69e0a73b6d9a0e77d4c07cfba4e7"
ZENODO = "https://doi.org/10.5281/zenodo.23512760"
RUGSNARE = ("https://github.com/Paraphern/rugsnare/blob/eb14ab2920b413165045b110534ce028bc84d505/docs/research/"
            "meta-replay-2026-12.md#a-return-in-the-public-record")
RUGSNARE_LABEL = "/api/v1/labels/urn:uuid:97172d3e-40c0-4aee-90da-30a916dfa3b2"
SCITT = "https://github.com/ietf-wg-scitt/examples/"
EXAMPLE = "https://github.com/stafordtituss/amep/blob/347ee45b704c4dba3c11029d7401afff753c3174/interop/histor/README.md"
WEEKLY = ("https://newsletters.apievangelist.com/2026/12/07/week-of-2026-11-29/"
          "#mcp-tools-changed-quietly-and-someone-was-watching")
EDITS = ("https://modelmarket.dev/blog/4282-mcp-servers-changed-a-tool-description-"
         "last-week-without-changing-their-version/")
COMPARISON = ("https://modelmarket.dev/blog/four-observers-of-mcp-tool-lists-compared-daily-"
              "29-real-disagreements-and-13-our-own-check-invented/")
CRAWLCHECK_RELEASE = ("https://github.com/emmanuelorta/crawlcheck-core/blob/"
                      "665baeeac3717954951ba4ce4c921bedeeb85632/sdk/CHANGELOG.md#L3-L7")
CRAWLCHECK_CI = "https://github.com/emmanuelorta/crawlcheck-core/actions/runs/50943322251"
SECTIONS = ("papers", "reuse", "adoption", "ietf")


def path(lang):
    return "./" if lang == "en" else lang + ".html"


def links(*items):
    return '<div class="links">' + "".join(
        f'<a href="{escape(url)}">{escape(label)}</a>' for label, url in items
    ) + "</div>"


def row(anchor, title, text, *items, subtitle=""):
    sub = f"<small>{escape(subtitle)}</small>" if subtitle else ""
    return (f'<article class="row" id="{anchor}"><div><h3>{escape(title)}</h3>{sub}</div>'
            f'<div><p>{escape(text)}</p>{links(*items)}</div></article>')


def render(lang, t):
    def paper(org, author, number, key, pages, reference, ref_page, aside, *related, anchor=None):
        work = next(w for w in WORKS if w["where"] == "arXiv:" + number)
        pdf = f"https://arxiv.org/pdf/{number}v1#page="
        cited = [(f'PDF · {t["page"]} {pages[0]}', pdf + str(pages[0]))]
        cited += [(f'{t["page"]} {page}', pdf + str(page)) for page in pages[1:]]
        sources = links(*cited, (f'{t["ref"]} {reference}', pdf + str(ref_page)), *related)
        return f"""<article id="{anchor or org.lower()}">
<div class="by"><strong>{org}</strong><time>{work["date"]}</time></div>
<h3 lang="en"><a href="{work['url']}">{escape(work['title'])}</a></h3>
<small>{author} et al. · {escape(t['preprint'])} · {work['where']}</small>
<p>{escape(t[key])}</p><aside>{escape(t[aside])}</aside>{sources}</article>"""

    def heading(section):
        num = SECTIONS.index(section) + 1
        return f'<span class="num">0{num}</span>{escape(t[section])}'

    def example(key, title, date, *sources, start=None):
        dates = f'<time>{date}</time>'
        if start:
            dates = f'<time>{start}</time> – {dates}'
        return f"""<article class="row" id="{key}">
<div class="metric"><strong>{escape(t[key + '_count'])}</strong> {escape(t[key + '_unit'])}</div>
<div><div class="by"><h3>{escape(title)}</h3><span>{dates}</span></div>
<p>{escape(t[key])}</p>{links(*sources)}</div></article>"""

    alternate = "".join(f'<link rel="alternate" hreflang="{k}" href="{SITE + path(k).removeprefix("./")}">'
                        for k in LANGS)
    languages = "".join(
        f'<a lang="{k}" hreflang="{k}" title="{name}" href="{path(k)}"'
        + (' aria-current="page"' if k == lang else '') + f'>{k.upper() if k != "zh" else "中文"}</a>'
        for k, name in LANGS.items())
    toc = "".join(f'<a href="#{section}">{heading(section)}</a>' for section in SECTIONS)
    title = escape(t['title'])
    canonical = SITE + path(lang).removeprefix("./")
    examples = [
        example('rugsnare', 'RugSnare 1.10.0', '2026-12-28',
                (t['rs_checks'], RUGSNARE_CHECKS), (t['rs_report'], RUGSNARE),
                (t['observation'] + ' · 1.6.1', RUGSNARE_LABEL)),
        example('asgp', 'ASGP v6', '2026-12-27',
                (t['split'], ASGP_SPLIT), (t['manifest'], ASGP_V6 + 'data/MANIFEST_v6.json#L216-L237'),
                (t['method'], ASGP_V6 + 'DECISIONS.md#L192-L195')),
        example('scitt', t['discussion'], '2026-12-27',
                ('b7n0de', SCITT + 'pull/12#issuecomment-8118416035'),
                ('Chris Hopley', SCITT + 'issues/9#issuecomment-8089940967'),
                (t['vectors'], '/datasets/log-fork-2026-12-08/vectors/'), start='2026-12-26'),
        example('weekly', 'API Evangelist Weekly', '2026-12-07',
                (t['weekly_issue'], WEEKLY), (t['weekly_edits'], EDITS), (t['weekly_comparison'], COMPARISON)),
    ]
    integrations = [
        row('crawlcheck', 'CrawlCheck', t['crawlcheck'], (t['crawlcheck_release'], CRAWLCHECK_RELEASE),
            (t['crawlcheck_ci'], CRAWLCHECK_CI), subtitle='1.19.2 · 2026-12-22'),
        row('witness', 'Witness Network', t['witness'], (t['list'], LIST), (t['saved'], NOTE), (t['keys'], KEYS),
            (t['latest'], '/api/v1/log/checkpoint/cosigned'), subtitle='logs.modelmarket.dev/log/v2'),
        row('homo-universalis', 'Homo Universalis', t['registry'],
            ('MCP Registry', 'https://registry.modelcontextprotocol.io/v0.1/servers?search=ai.homouniversalis&version=latest'),
            (t['key'], 'https://homouniversalis.ai/.well-known/mcp-registry-auth'),
            ('HISTOR MTL/1', 'https://homouniversalis.ai/'), subtitle='dev.modelmarket.histor/tool-sets · 2026-12-20'),
        row('mcpwatch', 'mcpwatch', t['peer'],
            (t['report'], '/datasets/peers/mcpwatch/2026-12-20/list.report.md'),
            (t['source'], 'https://github.com/alexar76/histor/issues/15'),
            ('digests.jsonl', 'https://www.mcpwatch.io/digests.jsonl'), subtitle='MTL/1'),
        row('amep', 'AMEP', t['amep'], ('MCP §4.1', 'https://github.com/stafordtituss/amep/pull/109'),
            (t['example'], EXAMPLE), subtitle='x-mcp-tool-set-digest'),
    ]
    standards = [
        row('mdi', 'DAWN · MDI', t['mdi'], (f'{t["slide"]} 6', MDI + '#page=6'),
            subtitle='IETF 127 · 2026-11-19'),
        row('ard', 'DAWN · ARD', t['ard'], (f'{t["slide"]} 6', ARD + '#page=6'),
            (f'{t["slide"]} 7', ARD + '#page=7'), subtitle='IETF 127 · 2026-11-19'),
        row('draft', 'MDI · Internet-Draft', t['ack'], ('draft-cui-dawn-mdi-model-02 · C', DRAFT),
            subtitle='2026-11-02'),
    ]
    return f"""<!doctype html>
<html lang="{lang}"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{title} · HISTOR</title>
<meta name="description" content="{escape(t['intro'])}">
<link rel="canonical" href="{canonical}">{alternate}
<link rel="stylesheet" href="/assets/fonts/fonts.css">
<style>{(SOURCE / 'style.css').read_text(encoding='utf-8')}</style></head>
<body><header><nav><a class="brand" href="/">HISTOR</a><a href="/datasets/">{escape(t['data'])}</a></nav>
<nav class="languages" aria-label="EN RU FR ES 中文">{languages}</nav></header>
<main><div class="hero"><small>{escape(t['date'])} · <time>2026-12-29</time></small>
<h1>{title}</h1><p>{escape(t['intro'])}</p>
<svg aria-hidden="true" viewBox="0 0 240 160" fill="none" stroke="currentColor" stroke-width="1.6">
<defs><g id="pair"><path d="M0 0H30V-18H66M30 0V18H66"/><circle cx="66" cy="-18" r="4" fill="#66e4f6"/>
<circle cx="66" cy="18" r="4" fill="#66e4f6"/></g></defs>
<path d="M14 80H55V42H151M55 80V118H151"/><use href="#pair" x="151" y="42"/><use href="#pair" x="151" y="118"/>
<g fill="#10212d" stroke="#66e4f6"><circle cx="151" cy="42" r="6"/><circle cx="151" cy="118" r="6"/>
<circle cx="14" cy="80" r="8" fill="#ffd58a" stroke="#ffd58a"/></g></svg></div>
<nav class="toc">{toc}</nav>
<section id="papers"><h2>{heading('papers')}</h2><div class="grid">
{paper('Meta','Xuechun Luo','2612.30297','luo2',[2,3],11,12,'luo2_result',(t['snapshot'],ZENODO),anchor='meta-writes')}
{paper('Meta','Xuechun Luo','2612.25397','luo',[4,5],50,13,'result',(t['snapshot'],ZENODO),(t['artifact'],META_ARTIFACT))}
{paper('Microsoft','Suman Nath','2612.17637','ms',[1],5,13,'unit',(t['study'],STUDY))}
</div></section>
<section id="reuse"><h2>{heading('reuse')}</h2>{"".join(examples)}</section>
<section id="adoption"><h2>{heading('adoption')}</h2>{"".join(integrations)}</section>
<section id="ietf"><h2>{heading('ietf')}</h2><p>{escape(t['context'])}</p>{"".join(standards)}</section>
</main><footer><a class="brand" href="/">HISTOR</a>
{links((t['cite'],'/datasets/cite/'),(t['check'],'/check'))}</footer></body></html>
"""


def build(out):
    out.mkdir(parents=True, exist_ok=True)
    for lang in LANGS:
        strings = json.loads((SOURCE / f"{lang}.json").read_text(encoding="utf-8"))
        filename = "index.html" if lang == "en" else path(lang)
        (out / filename).write_text(render(lang, strings), encoding="utf-8")
    for file in (NOTE, KEYS):
        copyfile(SOURCE / file, out / file)


def publish(web_root):
    """Build beside the current release and replace only the nginx symlink."""
    web_root.mkdir(parents=True, exist_ok=True)
    live = web_root / "research-pages"
    if live.exists() and not live.is_symlink():
        raise FileExistsError(f"Expected a symlink or an absent path at {live}")
    release = Path(mkdtemp(prefix="pages-", dir=web_root))
    build(release)
    for file in release.iterdir():
        file.chmod(0o644)
    release.chmod(0o755)
    pointer = release / ".research-pages"
    pointer.symlink_to(release.name, target_is_directory=True)
    pointer.replace(live)
    print(f"{live} -> {release.name}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("out", type=Path, help="output directory, or the web root with --publish")
    parser.add_argument("--publish", action="store_true", help="build and switch the research-pages symlink")
    args = parser.parse_args()
    if args.publish:
        publish(args.out)
    else:
        build(args.out)
