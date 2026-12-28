# Check an MCP upgrade in CI

This offline example compares two saved observations of a reviewed release with one saved observation of a candidate. It checks the negotiated MCP revision, the canonical tool contract, and the digest of extra tool metadata such as annotations. It uses Python 3.9 or later and the standard library.

## Replay the Google Ads example

Extract the ZIP and open `mcp-upgrade-ci-google-ads/` in your terminal.

```bash
python3 check_upgrade.py demo
```

The demo succeeds when the two saved `mcp-google-ads` 3.1.2 observations match and the 4.0.0 observation triggers review solely for the protocol revision. All three snapshots contain the same 21 tools. The old observations negotiated `2024-11-05`. The new observation negotiated `2026-07-28`.

| Check | Expected exit code | Result |
| --- | ---: | --- |
| Old 1 and old 2, using old 2 as the candidate | 0 | Match |
| Both old observations against the new observation | 1 | Review the change in `protocolVersion` |
| Unstable old observations, incomplete data or invalid input | 2 | Supply a valid baseline and candidate |

To see the candidate gate itself run the command below. Its exit code is `1` for the supplied case. The JSON names the changed field and shows the before and after values.

```bash
python3 check_upgrade.py compare fixtures/old-1.json fixtures/old-2.json fixtures/new.json
```

## Use the check in an existing CI job

Keep `check_upgrade.py` and `tool_set_digest.py` together. Save two observations of the release your team reviewed and one of the proposed release using the same client configuration. Each JSON file follows the shape of the bundled snapshots:

- `format` is `histor.mcp-upgrade-snapshot/v1`. `subject` identifies the same package or endpoint in all three files. Both old snapshots use the same `release` label.
- `protocolVersion` is the revision the server returned in the handshake. Record what the client negotiated.
- `tools` is the full tool array in one file. Follow `nextCursor` through all pages before marking `complete` as `true`.

Run the comparison from a job that already has Python and your three files. A review result fails the step and leaves the JSON in the job log.

```yaml
- name: Check the MCP upgrade
  run: python3 ci/mcp/check_upgrade.py compare ci/mcp/reviewed.json ci/mcp/reviewed-repeat.json ci/mcp/candidate.json
```

The bundle only reads those saved files. Use captures from your own trusted inspection job. The result covers the recorded handshake and tool definitions. Check tool behavior separately with the workflows your team relies on.

## Evidence and licenses

The three snapshots come from the HISTOR Version Lab run on 27 December 2026. Their `evidence` fields identify the original take, observation time, and source archive checksum. The archive checksum is `579795927e7b61494c11871ca05551448299e0aab5db2b3c5557bfaca9dda59e`. `SHA256SUMS` lists the checksums of the files shipped in this ZIP. [Version Lab write-up](https://modelmarket.dev/blog/same-mcp-tools-different-runtime-a-300-pair-replay/)

The bundled matcher reuses the Python reference implementation of [mcp-tool-set-digest/1](https://github.com/alexar76/mcp-tool-set-digest). Its MIT notice is in `LICENSE-MTL`. The Google Ads MCP tool definitions come from the published MIT-licensed releases [3.1.2](https://registry.npmjs.org/mcp-google-ads/3.1.2) and [4.0.0](https://registry.npmjs.org/mcp-google-ads/4.0.0). Their original notice is in `LICENSE-mcp-google-ads`.
