# Compare a Google Ads MCP upgrade with ToolScope and HISTOR

This example feeds the three Google Ads captures from the HISTOR CI kit to the official ToolScope offline comparator. It also checks the original observations with the HISTOR gate. All three captures returned 21 identical tool definitions. The captured MCP revision changed from `2024-11-05` in `3.1.2` to `2026-07-28` in `4.0.0`.

| Comparison | ToolScope contract comparison | HISTOR result |
| --- | --- | --- |
| `3.1.2` first vs `3.1.2` repeat | Match, exit `0` | Match, exit `0` |
| `3.1.2` vs `4.0.0` | Match, exit `0` | Review `protocolVersion`, exit `1` |

## Run the demo

Use Python 3.9+ and Node.js 24+. Download the [ToolScope v0.3.1 offline kit](https://github.com/nazeeh111/ToolScope/releases/download/v0.3.1/ToolScope-v0.3.1-offline-kit.zip). Leave it zipped. The example archive includes a copy of the [HISTOR Google Ads kit v1](https://histor.modelmarket.dev/assets/mcp-upgrade-ci-google-ads-v1.zip). From the extracted example directory run:

```bash
python3 run.py --toolscope-kit /path/to/ToolScope-v0.3.1-offline-kit.zip demo
```

Use `--node /path/to/node` when the default Node binary is older. When running from the source directory in the monorepo, pass `--histor-kit` and the path to the HISTOR ZIP under `histor/docs/landing/assets/`. The command checks each input archive against its pinned SHA-256 before using its scripts. The demo exits `0` when ToolScope sees no tool definition changes and HISTOR reports exactly the known MCP revision change. See `expected-demo.json` in the archive for the two recorded verdicts. The demo runs offline on saved data.

The example archive also contains the three converted baselines under `toolscope-inputs/`. To check the fixture directly with ToolScope, extract its offline kit and run the following command using absolute paths to the files:

```bash
node /path/to/ToolScope-v0.3.1-offline-kit/scripts/compare-tool-baselines.mjs \
  /path/to/example/toolscope-inputs/old-1.json /path/to/example/toolscope-inputs/new.json
```

Use `old-2.json` in place of `new.json` to run the old-release repeat. The adapter supplies the four fields in `toolscope.schema/v1`, with one JSON-encoded definition per tool name. All three use the same server identity and their original observation times. Negotiated MCP revision stays in the source observation for the HISTOR check. [ToolScope offline format](https://github.com/nazeeh111/ToolScope/blob/215b8b99feacffdbd2eb8709e85f27e95b801534/docs/offline-comparison.md) · [Study](https://modelmarket.dev/blog/same-mcp-tools-different-runtime-a-300-pair-replay/)

## Use both checks in a CI job

Keep `run.py`, the two verified ZIPs and three completed observations in the CI workspace. For your own snapshots, use the [HISTOR kit format](https://histor.modelmarket.dev/integrations#google-ads-ci) and supply the actual capture time with timezone in `evidence.observedAt` for each one. The example passes only the saved tool definitions to ToolScope. The combined gate exits `0` for a match, `1` for review and `2` for invalid input or an unstable old-release control.

```yaml
- name: Check both MCP upgrade signals
  shell: bash
  run: |
    set -o pipefail
    python3 ci/mcp/run.py \
      --toolscope-kit ci/mcp/ToolScope-v0.3.1-offline-kit.zip \
      compare ci/mcp/reviewed.json ci/mcp/reviewed-repeat.json ci/mcp/candidate.json \
      | tee mcp-upgrade-report.json
```

Keep any captured definitions and JSON reports in a workspace your team can access. The comparisons cover the saved handshake and published definitions. Actual tool effects require a separate test with your workflow.

| Verified artifact | SHA-256 |
| --- | --- |
| ToolScope v0.3.1 offline ZIP | `24bfc5bb8eca70bb798f10af71bede6e8a376d605a9515e60b4f16e5b9cf489d` |
| HISTOR Google Ads kit v1 | `ff4bb51b19f8446c9d30fb6e5fb5f75a91252a00d7cebe67829eac508a376ef7` |

The original Google Ads package notices and the HISTOR and MTL/1 notices are included in the nested HISTOR kit. The ToolScope release is obtained from its publisher.
