#!/usr/bin/env python3
"""Write /datasets/cite/: BibTeX and a page with one permanent source per dated HISTOR snapshot.

The page was written by hand on 2026-11-19 and stopped at 2026-11-16 while three more snapshots were published
(Hugging Face 2026-11-23, 11-30, 12-07; Zenodo 2026-12-07). This builds it from what is actually published:

- Zenodo: the DOIs in the datasets folder's zenodo.json, each checked against the Zenodo API (the record exists and
  its version is the snapshot date). A Zenodo DOI is preferred when both exist.
- Hugging Face: commits titled "HISTOR snapshot YYYY-MM-DD" of the dataset repository, pinned by commit id.

Nothing unverified is listed. Files are rewritten only when their content changes.

    cite_index.py --datasets /var/lib/histor-datasets [--dry-run]
"""

from __future__ import annotations

import argparse
import html
import json
import re
import sys
import urllib.request
from pathlib import Path

HF_REPO = "alexar76/histor-mcp-tool-definitions"
SERIES_DOI = "10.5281/zenodo.23512759"
AUTHOR = "Artamokhov, Aleksandr"
UA = {"User-Agent": "histor-cite-index (+https://histor.modelmarket.dev/datasets/cite/)"}

RUGSNARE_CHECKS = "https://github.com/Paraphern/rugsnare/pull/87"
ASGP_V6 = "https://github.com/HazemOraby/ASGP/blob/85242e2f5b057f0a79b0a85f94876c32c929c57a/ai/"
ASGP_SPLIT = ASGP_V6 + "results/v6/data.json#L612-L619"
META_ARTIFACT = ("https://github.com/facebookresearch/mcp-tool-authorization/blob/"
                 "c64dd401b3846e364d67745334e1f3ceb011de72/README.md#L33-L35")

# Published work that uses HISTOR data, newest first. Added by hand after reading each work; a line says only what the
# work itself states it took from HISTOR. Found on 2026-12-19 through OpenAlex and the arXiv full text; the second Meta
# paper, its artifact and RugSnare's report on 2026-12-21 (OpenAlex full text of the snapshot DOI, the papers' links).
WORKS = (
    {
        "authors": "RugSnare maintainers",
        "title": "RugSnare 1.10.0 — selective approvals, runtime checks and archive comparisons",
        "where": "RugSnare release checks, GitHub PR #87",
        "url": RUGSNARE_CHECKS,
        "date": "2026-12-28",
        "used": "The maintainers report replaying 61,912 sets of changes from HISTOR offline. In 26,283 control "
                "comparisons of a snapshot with itself, the tool reported zero changes.",
    },
    {
        "authors": "ASGP contributors",
        "title": "ASGP v6 dataset splits for prompt injection classification",
        "where": "ASGP data report, ai/results/v6/data.json",
        "url": ASGP_SPLIT,
        "date": "2026-12-27",
        "used": "ASGP labelled 3,000 tool descriptions from HISTOR as benign. It assigned 2,427 to training, "
                "270 to validation and 303 to the test set for known sources.",
    },
    {
        "authors": "APIs.io (API Evangelist)",
        "title": "4,282 MCP servers changed a tool description without changing their version",
        "where": "APIs.io blog",
        "url": "https://apis.io/2026/12/21/4282-mcp-servers-changed-a-tool-description-without-changing-their-version/",
        "date": "2026-12-21",
        "used": "HISTOR's counts for 22 to 29 November: 47,934 changes to tool definitions on 7,496 of 62,228 servers, "
                "and 93% of the description edits that carried a version on both sides kept the same version.",
    },
    {
        "authors": "RugSnare maintainers",
        "title": "What the Meta study measured and what we checked locally",
        "where": "RugSnare maintainer report, GitHub",
        "url": "https://github.com/Paraphern/rugsnare/blob/eb14ab2920b413165045b110534ce028bc84d505/docs/research/"
               "meta-replay-2026-12.md",
        "date": "2026-12-19",
        "used": "Three change records of one server from the HISTOR dataset on Hugging Face (a tool added, removed and "
                "added again, 30 September to 1 October), credited CC BY 4.0. Its README also links a signed HISTOR "
                "observation that reproduced RugSnare 1.6.1's hash for its two tools.",
    },
    {
        "authors": "Xuechun Luo, Ray Zhang, Haoyu Zhou, William Yolland, Shashank Kedia, Ximing Chen, Hengji Wang, "
                   "Sunil Kumar Garg et al.",
        "title": "Written Under Policy, Executed Later: Tool-Written Files and What It Takes to Stop Them",
        "where": "arXiv:2612.30297", "url": "https://arxiv.org/abs/2612.30297", "date": "2026-12-18",
        "used": "Its registry census: the 2026-10-20 snapshot (doi:10.5281/zenodo.23512760), pinned by the signed tree "
                "head in its manifest. Of its 38,126 servers with a current tool set, it estimates that 4.31% declare "
                "a tool that writes files on the developer's machine.",
    },
    {
        "authors": "Xuechun Luo, Ray Zhang, Haoyu Zhou, William Yolland, Shashank Kedia, Ximing Chen, Hengji Wang, "
                   "Sunil Kumar Garg et al.",
        "title": "The Name Is Not the Tool: Measuring Stale Authority in the Model Context Protocol",
        "where": "arXiv:2612.25397", "url": "https://arxiv.org/abs/2612.25397", "date": "2026-12-15",
        "used": "Its measurement data: the 2026-10-20 snapshot (doi:10.5281/zenodo.23512760), whose 21,902 resolvable "
                "tool-list changes it replays against the approval a host stores under a tool's name.",
    },
    {
        "authors": "Suman Nath, Shilpa Prabandham, Leonardo de Oliveira Nunes, Ranveer Chandra et al.",
        "title": "ToolVisor: Interface Virtualization for Speculative Tool Execution by AI Agents",
        "where": "arXiv:2612.17637", "url": "https://arxiv.org/abs/2612.17637", "date": "2026-12-10",
        "used": "HISTOR's count that 45.1% of 10,929 MCP registry entries changed their tool definitions in 27 days, as "
                "evidence that mocks of live tools drift. The later analysis by distinct host found 36.5%.",
    },
    {
        "authors": "Meta (facebookresearch)",
        "title": "mcp-tool-authorization: defensive regression tests and recorded-data analysis",
        "where": "GitHub, artifact of arXiv:2612.25397",
        "url": META_ARTIFACT,
        "date": "2026-12-02",
        "used": "Names the 2026-10-20 snapshot (doi:10.5281/zenodo.23512760) as the input of the paper's original "
                "census: its manifest had to be present and three of its files were pinned by hash. The snapshot "
                "itself is not shipped with the artifact.",
    },
)


def works_html() -> str:
    items = "".join(
        f'<li><a href="{html.escape(w["url"])}">{html.escape(w["title"])}</a>. {html.escape(w["authors"].rstrip("."))}. '
        f'{html.escape(w["where"])}, <time datetime="{w["date"]}">{w["date"]}</time>. '
        f'<span class="used">Uses: {html.escape(w["used"])}</span></li>' for w in WORKS)
    return (f'<h2 id="works">Published work that uses HISTOR</h2><ul class="works">{items}</ul>'
            '<p>Used HISTOR in a paper, a report or a tool? Tell us at qwezzy721@gmail.com and it will be listed here.</p>')


def get_json(url: str):
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=30) as r:
        return json.load(r)


def zenodo_snapshots(datasets: Path) -> dict[str, str]:
    path = datasets / "zenodo.json"
    listed = json.loads(path.read_text()) if path.exists() else {}
    bib = datasets / "cite" / "CITATIONS.bib"
    published = bib.read_text() if bib.exists() else ""
    out = {}
    for date, doi in sorted(listed.items()):
        record = doi.rsplit(".", 1)[-1]
        try:
            meta = get_json(f"https://zenodo.org/api/records/{record}")
        except Exception as exc:  # noqa: BLE001 - an unreachable record is not guessed
            # A DOI does not go away: one that an earlier run checked and published stays while Zenodo is down.
            if f"doi = {{{doi}}}" in published:
                out[date] = doi
            print(f"zenodo {date} {doi}: not reachable ({exc}), {'kept' if date in out else 'left out'}", file=sys.stderr)
            continue
        md = meta.get("metadata") or {}
        # The first record (2026-10-20) carries no version field: its title and publication date name the snapshot.
        named = md.get("version") == date or (not md.get("version") and md.get("publication_date") == date
                                               and f"snapshot {date}" in (md.get("title") or ""))
        if meta.get("doi") == doi and named:
            out[date] = doi
        else:
            print(f"zenodo {date} {doi}: record does not match the snapshot date", file=sys.stderr)
    return out


def hf_snapshots() -> dict[str, str]:
    commits = get_json(f"https://huggingface.co/api/datasets/{HF_REPO}/commits/main")
    out = {}
    for c in commits:
        m = re.fullmatch(r"HISTOR snapshot (\d{4}-\d{2}-\d{2})", (c.get("title") or "").strip())
        if m and re.fullmatch(r"[0-9a-f]{40}", c.get("id") or ""):
            out.setdefault(m.group(1), c["id"])
    return out


def bib_entry(date: str, zenodo: str | None, revision: str | None) -> str:
    key = "histor" + date.replace("-", "")
    lines = [f"@misc{{{key},", f"  author = {{{AUTHOR}}},",
             f"  title = {{{{HISTOR}} snapshot {date}: MCP tool definitions and how they change}},",
             f"  year = {{{date[:4]}}},", f"  date = {{{date}}},"]
    if zenodo:
        lines += ["  publisher = {Zenodo},", "  howpublished = {Data set},",
                  f"  url = {{https://doi.org/{zenodo}}},", f"  doi = {{{zenodo}}}"]
    else:
        lines += ["  publisher = {Hugging Face},", "  howpublished = {Data set},",
                  f"  url = {{https://huggingface.co/datasets/{HF_REPO}/tree/{revision}}}"]
    return "\n".join(lines) + "\n}\n"


def page(rows: list[tuple[str, str, str, str]], n_zenodo: int, n_hf: int) -> str:
    n = len(rows)
    body = "".join(
        f'<tr><th scope="row"><time datetime="{d}">{d}</time></th><td><code>{k}</code></td>'
        f'<td><a href="{html.escape(url)}">{label}</a></td></tr>' for d, k, url, label in rows)
    return f"""<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Cite HISTOR data | BibTeX for {n} MCP tool-definition snapshots</title>
<meta name="description" content="Download BibTeX for {n} dated HISTOR snapshots of MCP tool definitions. Match your analysis to a Zenodo DOI or a pinned Hugging Face revision.">
<link rel="canonical" href="https://histor.modelmarket.dev/datasets/cite/">
<meta name="referrer" content="strict-origin-when-cross-origin">
<meta property="og:type" content="website"><meta property="og:url" content="https://histor.modelmarket.dev/datasets/cite/">
<meta property="og:title" content="Cite the HISTOR snapshot you measured"><meta property="og:description" content="{n} dated snapshots of MCP tool definitions. One BibTeX download, with a permanent source for each snapshot.">
<meta property="og:image" content="https://histor.modelmarket.dev/assets/og.png"><meta name="twitter:card" content="summary_large_image">
<style>*{{box-sizing:border-box}}body{{margin:0;background:#101817;color:#eef5ef;font:1.05rem/1.6 system-ui,sans-serif}}main{{max-width:49rem;margin:auto;padding:2rem 1.1rem 4rem}}nav,footer{{font-size:.94rem}}a{{color:#9ce3c0;text-underline-offset:.16em}}h1{{font:600 clamp(2.1rem,6vw,3.8rem)/1.08 Georgia,serif;letter-spacing:-.03em;margin:2.6rem 0 1rem}}p{{max-width:43rem}}.download{{display:inline-block;padding:.65rem 1.1rem;background:#aeedca;color:#10231b;font-weight:700;border-radius:.35rem;text-decoration:none}}table{{width:100%;border-collapse:collapse;margin:1.7rem 0}}td,th{{border-bottom:1px solid #42554d;text-align:left;padding:.55rem .35rem}}code{{font-size:.9em}}h2{{font:600 1.5rem/1.2 Georgia,serif;margin:2.4rem 0 .6rem}}.works li{{margin:.7rem 0}}.used{{display:block;color:#c3d3ca;font-size:.95rem}}footer{{margin-top:2rem}}@media(max-width:30rem){{table{{font-size:.84rem}}td,th{{padding:.5rem .15rem}}main{{padding:1.25rem .85rem 2rem}}}}</style></head>
<body><main><nav><a href="/">HISTOR</a> / <a href="/datasets/">Open data</a> / <a href="/datasets/research/">Research &amp; Adoption</a></nav>
<h1>Cite the snapshot you measured</h1>
<p>HISTOR records the tool definitions advertised by MCP servers. Counts change as servers publish updates. If you report a result, choose the snapshot date from your analysis.</p>
<p><a class="download" href="CITATIONS.bib" download>Download BibTeX</a></p>
<table><thead><tr><th>Snapshot</th><th>BibTeX key</th><th>Permanent source</th></tr></thead><tbody>{body}</tbody></table>
<p>{n_zenodo} snapshot{"" if n_zenodo == 1 else "s"} {"is" if n_zenodo == 1 else "are"} archived on Zenodo with a DOI; {n_hf} more link to fixed Hugging Face revisions. To reference the series as a whole, use the <a href="https://doi.org/{SERIES_DOI}">dataset DOI</a>.</p>
<p>To cite a count and not the data, use <a href="/datasets/monthly/">HISTOR Monthly</a>: how many MCP servers changed their tool list in a month.</p>
{works_html()}
<footer><a href="https://huggingface.co/datasets/{HF_REPO}">The dataset on Hugging Face</a> · <a href="https://github.com/alexar76/histor">HISTOR source code</a></footer></main></body></html>
"""


def build(datasets: Path) -> tuple[str, str]:
    zenodo, hf = zenodo_snapshots(datasets), hf_snapshots()
    dates = sorted(set(zenodo) | set(hf), reverse=True)
    rows, bib = [], []
    for d in dates:
        z, rev = zenodo.get(d), (None if d in zenodo else hf.get(d))
        key = "histor" + d.replace("-", "")
        url = f"https://doi.org/{z}" if z else f"https://huggingface.co/datasets/{HF_REPO}/tree/{rev}"
        rows.append((d, key, url, "Zenodo DOI" if z else "Hugging Face revision"))
        bib.append(bib_entry(d, z, rev))
    n_z = sum(1 for d in dates if d in zenodo)
    return page(rows, n_z, len(dates) - n_z), "\n".join(bib)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--datasets", type=Path, required=True)
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()
    index, bib = build(args.datasets)
    target = args.datasets / "cite"
    for name, text in (("index.html", index), ("CITATIONS.bib", bib)):
        path = target / name
        if path.exists() and path.read_text() == text:
            print(f"{name}: unchanged")
            continue
        if args.dry_run:
            print(f"{name}: would change ({len(text)} bytes)")
            continue
        target.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix(path.suffix + ".tmp")
        tmp.write_text(text)
        tmp.chmod(0o644)
        tmp.replace(path)
        print(f"{name}: written ({len(text)} bytes)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
