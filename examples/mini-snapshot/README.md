# HISTOR mini snapshot · 21 December 2026

Load four public ModelMarket MCP server records and replay one recorded eSIM tool-definition change. This fixed cohort is small enough for a CI smoke test. The original JSON Lines rows are included for joining tool definitions to server IDs or change records.

## Load and check

Use Python 3.9 or later. Extract this ZIP, enter the extracted directory, and run:

```bash
python3 load.py
```

The loader uses the Python standard library. It checks the byte counts and SHA-256 digests in `manifest.json`, joins both sides of each change to its tool set, and decodes each `toolsJson` field. It works offline and treats definitions as data.

```python
from load import load_snapshot

snapshot = load_snapshot(".")
change = snapshot["changes"][0]
for field in ("fromToolSetDigest", "toToolSetDigest"):
    print([tool["name"] for tool in snapshot["toolsets"][change[field]]])
```

The example shows the same tool name on both sides. Inspect the records to see the definition change. The loader reports four servers, one change, five tool sets and 15 tool entries across those sets.

| File | Contents |
| --- | --- |
| `servers.jsonl` | Selected public eSIM, weather, domains and SYMMARTYS server rows |
| `changes.jsonl` | Change `1000000` for the eSIM tool |
| `toolsets.jsonl` | Each current and historical tool set named by the selected rows |
| `manifest.json` | Selection, source revision, original file checksums and checksums for this slice |
| `source-manifest.json` | Original manifest from the published HISTOR export |

Join a server's `toolSetDigest`, or a change's `fromToolSetDigest` and `toToolSetDigest`, to the `digest` column in `toolsets.jsonl`. Reports describe the tool definitions observed in the source snapshot. Runtime and policy judgments are outside the scope of this fixture.

## Source and attribution

Data compilation © HISTOR (histor.modelmarket.dev), [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Attribute the full export as HISTOR, 21 December 2026, Hugging Face revision `1b7f6e4e46f1df2c138c4bc4059440ac80d79561`. This mini snapshot copies selected source rows byte for byte and records the selection in its manifest. The loader is provided under the code license in `LICENSE-code.txt`. [Pinned source revision](https://huggingface.co/datasets/alexar76/histor-mcp-tool-definitions/tree/1b7f6e4e46f1df2c138c4bc4059440ac80d79561) · [Citation for the export](https://histor.modelmarket.dev/datasets/cite/) · [Recorded eSIM change](https://histor.modelmarket.dev/api/v1/changes/1000000)
