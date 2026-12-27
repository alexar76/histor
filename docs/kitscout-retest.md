# Retest checklist for a changed MCP server

This reference integration fits beside an existing change marker in an installed-tools list such as KitScout’s **My tools**. The user clicks **What should I retest?** to compare two public observations and see changes recorded between them. [Try the live Formguide example](https://histor.modelmarket.dev/integrations#retest).

## Embed the button

Copy [histor-retest.js](https://histor.modelmarket.dev/assets/histor-retest.js) into your frontend and serve it alongside your own code. It is a standalone MIT-licensed ES module and works with a normal DOM element. Styles can follow the host application.

```js
import { mountRetestButton } from './histor-retest.js';

// Render beside a change marker for a public MCP endpoint from your catalogue.
mountRetestButton(document.querySelector('#formguide-retest'), {
  endpoint: 'https://formguide.dev/mcp',
  previousToolSetDigest: 'sha256-CsZp6zHnofJjN4YQSpYe259dpLLfpD+j4YG1v1mgGSE=',
  toolSetDigest: 'sha256-yHm6glfKR/gkONT2BLuv3flyIqnlJVEsPuxaCcQRuPY=',
  beforeAt: '2026-12-26T04:37:03Z',
  afterAt: '2026-12-26T11:07:49Z',
  tools: ['get_frontier'],
});
```

For a live row, supply the public endpoint, both tool-set digests and the relevant public tool names. Pass UTC observation cutoffs when available. They disambiguate repeated digests. A comparison with equal digests requires `beforeAt` and can show a change followed by a return to the original tool set. Use `lang: 'ru'` for Russian. The Formguide example shows an output-schema description edit and a change to the server instructions while both observations report `1.0.0`. The checklist covers how the workflow processes the result and how a client that uses the server instructions should be retested. [Recorded tool change](https://histor.modelmarket.dev/api/v1/changes/1049608/evidence) · [Observations](https://histor.modelmarket.dev/s/f167b258a178ca2f)

### Compute the two digests locally

Use `mcp-tool-set-digest/1`. It covers the name, description, input schema and output schema of each tool. Use complete `tools/list` responses across all pages. A version label, a per-tool hash or a reduced catalog snapshot cannot identify the exact transition.

If your catalog does not already use that format, `@crawlcheck/sdk` exports `toolSetDigest`. This adapter has been checked with version `1.19.2` against both recorded Formguide snapshots. It computes the digest locally.

```js
import { toolSetDigest } from '@crawlcheck/sdk';

const previous = (await toolSetDigest(reviewedTools)).contract.digest;
const current = (await toolSetDigest(observedTools)).contract.digest;
if (previous && current) {
  mountRetestButton(slot, {
    endpoint: publicEndpointFromCatalogue,
    previousToolSetDigest: previous,
    toolSetDigest: current,
    beforeAt: reviewedAt,
    afterAt: observedAt,
    tools: relevantPublicToolNames,
  });
}
```

## What goes over the wire

The button makes one request on click to `POST https://histor.modelmarket.dev/api/v1/compare`. It sends the public endpoint, the two digests, optional observation cutoffs and the selected public tool names under an opaque workflow ID. Use endpoint values from your public catalogue. If your application uses a restrictive Content Security Policy, allow the HISTOR origin in `connect-src`.

Tool definitions, local workflow names, credentials, account identifiers and private endpoints stay in the host app. An unmatched observation is shown as unavailable. The timeline reports observed changes, with links to individual evidence where available. It cannot cover changes that both observations missed. Your team decides whether to approve an update.

For a framework-native UI, import `fetchRetestBrief` from the same file with the same options. A ready result supplies `workflowStatus`, `affectedTools`, `retest`, `events`, `instructionsStatus` and `historyUrl`. If `checklistAvailable` is false, the recorded history is still ready to show. `evidenceUrl` links to the single tool change when present and to the public history otherwise. An unavailable result means the two public observations could not be matched. Handle transport errors separately and render all text as data.
