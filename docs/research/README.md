# Research & Adoption

Run from the HISTOR directory with Python 3.10+.

    python3 scripts/research_index.py /tmp/histor-site/research
    python3 -m pytest -q tests/test_research_index.py tests/test_dataset_index.py

Serve the generated directory at /datasets/research/ next to /datasets/cite/.
Only the HTML and the public evidence files belong in the static directory.
The dataset and citation generators link to this page on each rebuild.

## Evidence reviewed on 20 December 2026

- Paper titles and dates come from scripts/cite_index.py. Use the versioned PDFs for page numbers. Microsoft quotes the registry-entry statistic on page 1 and cites the study on page 13. Meta describes the dataset on page 4, reports the replay on page 5 and cites it on page 13.
- The archived note is the exact body of /api/v1/log/checkpoint/cosigned at size 104243. The first public key is the log key from the Witness Network staging list. The rest are the configured Ed25519 witness keys. Count distinct verified names. The extra ML-DSA signature for a name already counted does not increase the count. The bundled keys permit offline replay. To establish trust, compare keys with the respective operators independently.
- For ai.homouniversalis in the MCP Registry, filter to latest versions. Fetch publisher declarations, check the signatures against the publisher key, verify the registry declaration hash and match name, version and contract digest against the registry metadata. Counts refer to entries from that publisher on the review date.
- The mcpwatch numbers refer to the daily sample in the linked report. Keep missing digests separate from mismatches. AMEP documents an interoperability example in a draft binding.
- DAWN references concern ModelMarket and the author's contribution. Treat the two revisions of the MDI slides as one presentation.

When updating the review date, recheck all sources and update the five translations together. Keep the dated evidence available at its original URLs.
