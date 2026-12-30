# Research & Adoption

Run from the HISTOR directory with Python 3.10+.

    python3 scripts/research_index.py /tmp/histor-site/research
    python3 -m pytest -q tests/test_research_index.py tests/test_dataset_index.py

Serve the generated directory at /datasets/research/ next to /datasets/cite/.
Only the HTML and the public evidence files belong in the static directory.
The dataset and citation generators link to this page on each rebuild.
The nginx alias on histor-new serves all five pages and both evidence files
through /var/www/histor/research-pages. scripts/deploy_histor.sh builds and
switches that symlink during a full deployment of histor.modelmarket.dev.
For log v2 releases that rebuild only the container, include this host step
from the HISTOR directory of the same revision of main:

    python3 scripts/research_index.py --publish /var/www/histor

The command builds in a fresh directory and switches the symlink once all
files are ready. Earlier builds and /var/lib/histor-datasets/research/ stay
available on disk. Keep /usr/local/lib/histor-cite-index.py in sync with
scripts/cite_index.py for the daily bibliography rebuild.

## Additions reviewed on 29 December 2026

The page shows its last editorial update. Earlier measurements retain their own dates.

- [RugSnare release checks](https://github.com/Paraphern/rugsnare/pull/87) report comparison coverage. The counts come from the maintainers. The returning tool and signed observation are earlier evidence.
- [ASGP v6](https://github.com/HazemOraby/ASGP/blob/85242e2f5b057f0a79b0a85f94876c32c929c57a/ai/results/v6/data.json#L612-L619) assigns tool descriptions to three splits. ASGP assigned the benign label. The split alone cannot establish which model was deployed.
- [Chris Hopley](https://github.com/ietf-wg-scitt/examples/issues/9#issuecomment-8089940967) ran the supplied checks and [b7n0de](https://github.com/ietf-wg-scitt/examples/pull/12#issuecomment-8118416035) wrote separate calls. Both checked the same five cases. Keep the discussion distinct from published work and any formal decision. Neither comparison settles which witness assumptions to use for the time bound.
- Kin Lane selected the 4,282-server result as the number of the week and cited the observer comparison. His recommendation concerns versioning and changelogs for tool descriptions. See the [7 December issue](https://newsletters.apievangelist.com/2026/12/07/week-of-2026-11-29/#mcp-tools-changed-quietly-and-someone-was-watching).
- CrawlCheck 1.19.2 includes the 94 published digest vectors in both SDKs. The fixtures match the original byte for byte. The Python and Node jobs passed on the same revision. See the [changelog](https://github.com/emmanuelorta/crawlcheck-core/blob/665baeeac3717954951ba4ce4c921bedeeb85632/sdk/CHANGELOG.md#L3-L7) and [CI run](https://github.com/emmanuelorta/crawlcheck-core/actions/runs/50943322251).

## Evidence reviewed on 20 December 2026

- Paper titles and dates come from scripts/cite_index.py. Use the versioned PDFs for page numbers. Microsoft quotes the registry-entry statistic on page 1 and cites the study on page 13. Meta describes the dataset on page 4, reports the replay on page 5 and cites it on page 13.
- The archived note is the exact body of /api/v1/log/checkpoint/cosigned at size 104243. The first public key is the log key from the Witness Network staging list. The rest are the configured Ed25519 witness keys. Count distinct verified names. The extra ML-DSA signature for a name already counted does not increase the count. The bundled keys permit offline replay. To establish trust, compare keys with the respective operators independently.
- For ai.homouniversalis in the MCP Registry, filter to latest versions. Fetch publisher declarations, check the signatures against the publisher key, verify the registry declaration hash and match name, version and contract digest against the registry metadata. Counts refer to entries from that publisher on the review date.
- The mcpwatch numbers refer to the daily sample in the linked report. Keep missing digests separate from mismatches. AMEP documents an interoperability example in a draft binding.
- DAWN references concern ModelMarket and the author's contribution. Treat the two revisions of the MDI slides as one presentation.

When updating the review date, recheck all sources and update the five translations together. Keep the dated evidence available at its original URLs.
