import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";
import test from "node:test";

const source = await readFile(new URL("../docs/landing/assets/histor-retest.js", import.meta.url));
const { fetchRetestBrief } = await import(`data:text/javascript;base64,${source.toString("base64")}`);
const options = {
  endpoint: "https://formguide.dev/mcp",
  previousToolSetDigest: "sha256-CsZp6zHnofJjN4YQSpYe259dpLLfpD+j4YG1v1mgGSE=",
  toolSetDigest: "sha256-yHm6glfKR/gkONT2BLuv3flyIqnlJVEsPuxaCcQRuPY=",
  beforeAt: "2026-12-26T04:37:03Z",
  afterAt: "2026-12-26T11:07:49Z",
  tools: ["get_frontier"],
};
const serverId = "f167b258a178ca2f";
const middle = "2026-12-26T08:00:00Z";
const histor = "https://histor.modelmarket.dev";

function comparison(input) {
  return {
    type: "histor.compare/v1",
    status: "compared",
    target: { id: serverId, endpoint: input.endpoint },
    before: { observedAt: input.beforeAt, toolSetDigest: input.previousToolSetDigest },
    after: { observedAt: input.afterAt, toolSetDigest: input.toolSetDigest },
    report: {
      format: "histor.upgrade-brief/v1",
      dependencies: [{
        id: serverId,
        workflows: [{
          id: "workflow-1",
          tools: input.tools,
          affectedTools: [],
          status: "no_observed_change",
          retest: [],
        }],
      }],
    },
    instructions: { status: "unchanged" },
    history: {
      changes: [
        { changeId: 1, observedAt: middle, evidenceUrl: "/api/v1/changes/1/evidence", affectedTools: input.tools },
        { changeId: 2, observedAt: input.afterAt, evidenceUrl: "https://elsewhere.example/2" },
      ],
      instructionsChanges: [{ observedAt: middle }, { observedAt: input.afterAt }],
      failedObservations: 1,
      truncated: false,
    },
  };
}

test("keeps the intervening changes even if the contract and instructions return to their earlier digests", async t => {
  const input = { ...options, toolSetDigest: options.previousToolSetDigest };
  const request = t.mock.method(globalThis, "fetch", async (url, init) => {
    assert.equal(url.href, `${histor}/api/v1/compare`);
    assert.equal(init.credentials, "omit");
    assert.equal(init.referrerPolicy, "no-referrer");
    const { tools, ...identifiers } = input;
    assert.deepEqual(JSON.parse(init.body), {
      ...identifiers, workflows: [{ id: "workflow-1", tools }], lang: "en",
    });
    return Response.json(comparison(input));
  });
  const result = await fetchRetestBrief(input);
  assert.equal(request.mock.callCount(), 1);
  assert.equal(result.status, "ready");
  assert.equal(result.workflowStatus, "no_observed_change");
  assert.equal(result.instructionsChanged, true);
  assert.equal(result.historyIncomplete, true);
  assert.equal(result.events.length, 4);
  assert.deepEqual(result.events.map(event => event.observedAt), [middle, middle, input.afterAt, input.afterAt]);
  assert.deepEqual(result.events.filter(event => event.kind === "tool-contract").map(event => event.url),
    [`${histor}/api/v1/changes/1/evidence`, `${histor}/api/v1/changes/2`]);
  assert.equal(result.evidenceUrl, `${histor}/s/${serverId}`);
});

test("a missing observation does not produce a checklist", async t => {
  t.mock.method(globalThis, "fetch", async () =>
    Response.json({ type: "histor.compare/v1", status: "unknown", reason: "missing_before" }));
  assert.deepEqual(await fetchRetestBrief(options), { status: "unavailable" });
});

test("keeps the recorded history if the archived lists cannot be used for a checklist", async t => {
  t.mock.method(globalThis, "fetch", async () =>
    Response.json({ ...comparison(options), status: "partial", reason: "snapshot-unavailable", report: null }));
  const result = await fetchRetestBrief(options);
  assert.equal(result.status, "ready");
  assert.equal(result.checklistAvailable, false);
  assert.equal(result.workflowStatus, "unknown");
  assert.deepEqual(result.retest, []);
  assert.equal(result.events.length, 4);
});
