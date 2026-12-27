/*
 * SPDX-License-Identifier: MIT
 * Copyright (c) 2026 alexar76
 *
 * Permission is hereby granted, free of charge, to any person obtaining a copy
 * of this software and associated documentation files (the "Software"), to deal
 * in the Software without restriction, including without limitation the rights
 * to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
 * copies of the Software, and to permit persons to whom the Software is
 * furnished to do so, subject to the following conditions:
 *
 * The above copyright notice and this permission notice shall be included in all
 * copies or substantial portions of the Software.
 *
 * THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
 * IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
 * FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
 * AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
 * LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
 * OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
 * SOFTWARE.
 */

const HISTOR_ORIGIN = "https://histor.modelmarket.dev";
const WORKFLOW_ID = "workflow-1";
const DIGEST = /^sha256-[A-Za-z0-9+/]{43}=$/;
const TOOL_NAME = /^[A-Za-z0-9_.-]{1,128}$/;
const UTC_TIME = /^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d+)?Z$/;
const REQUEST_TIMEOUT_MS = 10_000;

const COPY = {
  en: {
    button: "What should I retest?",
    loading: "Looking up the recorded observations…",
    error: "Could not load the retest checklist. Try again.",
    unavailable: "HISTOR could not match both public observations for this comparison.",
    retest: "HISTOR observed changes worth reviewing for this workflow.",
    unknown: "The recorded observations are insufficient to compare the selected tools.",
    no_observed_change: "The selected tool definitions match in both observations.",
    history: "Recorded changes between these observations",
    historyLink: "Open the public observation history",
    evidence: "Tool definitions changed",
    instructions: "Server instructions changed",
    instructionsCheck: "If your client uses the server’s instructions, review them and rerun a workflow that depends on them.",
    instructionsUnknown: "Server instructions could not be compared at both observations.",
    checklistUnavailable: "The archived tool lists could not be used to build a checklist. The recorded history is still available.",
    incomplete: "Some reads failed or did not record server instructions.",
    truncated: "The history is limited to the changes shown.",
  },
  ru: {
    button: "Что перепроверить?",
    loading: "Ищем записанные наблюдения…",
    error: "Не удалось загрузить список проверок. Попробуйте ещё раз.",
    unavailable: "HISTOR не смог сопоставить оба публичных наблюдения для сравнения.",
    retest: "HISTOR зафиксировал изменения, которые стоит проверить в этом сценарии.",
    unknown: "Записанных наблюдений недостаточно для сравнения выбранных инструментов.",
    no_observed_change: "Определения выбранных инструментов совпадают в обоих наблюдениях.",
    history: "Изменения, записанные между наблюдениями",
    historyLink: "Открыть публичную историю наблюдений",
    evidence: "Изменились определения инструментов",
    instructions: "Изменились общие инструкции сервера",
    instructionsCheck: "Если клиент использует общие инструкции сервера, проверьте их и повторите сценарий, который от них зависит.",
    instructionsUnknown: "Не удалось сравнить общие инструкции сервера в обоих наблюдениях.",
    checklistUnavailable: "По архивным спискам инструментов не удалось составить чеклист. История изменений доступна ниже.",
    incomplete: "Часть чтений завершилась ошибкой или прошла без записи общих инструкций.",
    truncated: "Показана только часть истории изменений.",
  },
};

function isPublicHost(host) {
  const name = host.toLowerCase().replace(/\.$/, "");
  if (name.startsWith("[")) return /^\[[23]/.test(name);
  if (/^\d+(?:\.\d+){3}$/.test(name)) {
    const [first, second] = name.split(".").map(Number);
    return first > 0 && first < 224 && first !== 10 && first !== 127
      && !(first === 100 && second >= 64 && second <= 127)
      && !(first === 169 && second === 254)
      && !(first === 172 && second >= 16 && second <= 31)
      && !(first === 192 && second === 168)
      && !(first === 198 && (second === 18 || second === 19));
  }
  return name.includes(".") && !/\.(?:localhost|local|localdomain|internal|lan|home|corp|intranet)$/.test(name);
}

function historOrigin(baseUrl) {
  if (baseUrl === undefined) return HISTOR_ORIGIN;
  const url = new URL(baseUrl);
  const loopback = ["localhost", "127.0.0.1", "[::1]"].includes(url.hostname)
    && (url.protocol === "http:" || url.protocol === "https:");
  if ((url.origin !== HISTOR_ORIGIN && !loopback) || url.username || url.password || url.search
      || url.hash || url.pathname !== "/") {
    throw new TypeError("Use the HISTOR HTTPS origin or an explicit loopback origin for testing.");
  }
  return url.origin;
}

async function postJson(origin, path, body) {
  const response = await fetch(new URL(path, origin), {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
    credentials: "omit",
    cache: "no-store",
    redirect: "error",
    referrerPolicy: "no-referrer",
    signal: AbortSignal.timeout(REQUEST_TIMEOUT_MS),
  });
  if (response.status === 404 || response.status === 409) return null;
  if (!response.ok) throw new Error("HISTOR request failed");
  return response.json();
}

function isUtcTime(value) {
  return typeof value === "string" && UTC_TIME.test(value) && Number.isFinite(Date.parse(value));
}

/** Compare two public observations on the trusted HISTOR origin. */
export async function fetchRetestBrief({
  endpoint, previousToolSetDigest, toolSetDigest, beforeAt, afterAt, tools, lang, baseUrl,
}) {
  if (typeof endpoint !== "string" || endpoint.length > 2000 || !/^https?:\/\//i.test(endpoint)
      || /[\s\\?#]/.test(endpoint)) {
    throw new TypeError("A public MCP endpoint without a query or fragment is required.");
  }
  const address = new URL(endpoint);
  if (address.username || address.password || !isPublicHost(address.hostname)) {
    throw new TypeError("A public MCP endpoint without credentials is required.");
  }
  if (typeof previousToolSetDigest !== "string" || typeof toolSetDigest !== "string"
      || !DIGEST.test(previousToolSetDigest) || !DIGEST.test(toolSetDigest)) {
    throw new TypeError("Two MTL/1 tool-set digests are required.");
  }
  if ((beforeAt !== undefined && !isUtcTime(beforeAt)) || (afterAt !== undefined && !isUtcTime(afterAt))
      || (previousToolSetDigest === toolSetDigest && beforeAt === undefined)
      || (beforeAt !== undefined && afterAt !== undefined && Date.parse(beforeAt) >= Date.parse(afterAt))) {
    throw new TypeError("Use ordered UTC observation cutoffs and supply a baseline cutoff for equal digests.");
  }
  if (!Array.isArray(tools) || tools.length < 1 || tools.length > 128
      || [...tools].some(name => typeof name !== "string" || !TOOL_NAME.test(name)) || new Set(tools).size !== tools.length) {
    throw new TypeError("Select 1–128 distinct public tool names.");
  }
  const selected = new Set(tools);
  const origin = historOrigin(baseUrl);
  const unavailable = { status: "unavailable" };
  const comparison = await postJson(origin, "/api/v1/compare", {
    endpoint, previousToolSetDigest, toolSetDigest, beforeAt, afterAt,
    workflows: [{ id: WORKFLOW_ID, tools: [...selected] }],
    lang: lang === "ru" ? "ru" : "en",
  });
  const targetId = comparison?.target?.id;
  const before = comparison?.before;
  const after = comparison?.after;
  if (comparison?.type !== "histor.compare/v1" || !["compared", "partial"].includes(comparison.status)
      || typeof targetId !== "string" || !/^[0-9a-f]{16}$/.test(targetId) || comparison.target.endpoint !== endpoint
      || before?.toolSetDigest !== previousToolSetDigest || after?.toolSetDigest !== toolSetDigest
      || !isUtcTime(before.observedAt) || !isUtcTime(after.observedAt)
      || Date.parse(before.observedAt) > Date.parse(after.observedAt)
      || (beforeAt !== undefined && Date.parse(before.observedAt) > Date.parse(beforeAt))
      || (afterAt !== undefined && Date.parse(after.observedAt) > Date.parse(afterAt))) {
    return unavailable;
  }

  const brief = comparison.report;
  const dependencies = brief?.dependencies;
  const dependency = Array.isArray(dependencies) && dependencies.length === 1 ? dependencies[0] : null;
  const workflows = dependency?.workflows;
  const checklistAvailable = comparison.status === "compared";
  const result = checklistAvailable
    ? (Array.isArray(workflows) && workflows.length === 1 ? workflows[0] : null)
    : { status: "unknown", affectedTools: [], retest: [] };
  if (checklistAvailable && (brief?.format !== "histor.upgrade-brief/v1" || dependency?.id !== targetId
      || result?.id !== WORKFLOW_ID
      || !["retest", "unknown", "no_observed_change"].includes(result.status)
      || !Array.isArray(result.tools) || result.tools.length !== selected.size
      || !Array.from(selected).every(name => result.tools.includes(name))
      || !Array.isArray(result.affectedTools) || new Set(result.affectedTools).size !== result.affectedTools.length
      || !result.affectedTools.every(name => selected.has(name))
      || !Array.isArray(result.retest) || result.retest.length > 1025
      || !result.retest.every(item => (item?.tool === null || selected.has(item?.tool))
        && typeof item.check === "string" && item.check.trim() && item.check.length <= 1024))) {
    return unavailable;
  }

  const history = comparison.history;
  const instructionsStatus = comparison.instructions?.status;
  const instructionChanges = history?.instructionsChanges ?? [];
  const inWindow = time => isUtcTime(time) && Date.parse(time) >= Date.parse(before.observedAt)
    && Date.parse(time) <= Date.parse(after.observedAt);
  if (!Array.isArray(history?.changes) || history.changes.length > 200
      || !history.changes.every(item => Number.isSafeInteger(item?.changeId) && item.changeId > 0
        && inWindow(item.observedAt))
      || !Array.isArray(instructionChanges) || instructionChanges.length > 400
      || !instructionChanges.every(item => inWindow(item?.observedAt))
      || !["changed", "unchanged", "unknown"].includes(instructionsStatus)) {
    return unavailable;
  }
  const historyUrl = new URL(`/s/${targetId}`, origin).href;
  const changes = history.changes.map(item => {
    const path = `/api/v1/changes/${item.changeId}`;
    const hasEvidence = item.evidenceUrl === `${path}/evidence`;
    const affectedTools = Array.isArray(item.affectedTools)
      ? [...new Set(item.affectedTools.filter(name => selected.has(name)))] : [];
    return { kind: "tool-contract", observedAt: item.observedAt,
      url: new URL(hasEvidence ? `${path}/evidence` : path, origin).href, affectedTools };
  });
  const instructionsChanged = instructionsStatus === "changed" || instructionChanges.length > 0;
  const events = [
    ...changes,
    ...instructionChanges.map(item => ({ kind: "instructions", observedAt: item.observedAt })),
  ];
  if (instructionsChanged && instructionChanges.length === 0) {
    events.push({ kind: "instructions" });
  }
  events.sort((left, right) => (left.observedAt ?? after.observedAt).localeCompare(right.observedAt ?? after.observedAt));
  return {
    status: "ready",
    workflowStatus: result.status,
    checklistAvailable,
    affectedTools: result.affectedTools,
    retest: result.retest.map(({ tool, check }) => ({ tool, check })),
    beforeAt: before.observedAt,
    afterAt: after.observedAt,
    instructionsStatus,
    instructionsChanged,
    events,
    historyIncomplete: history.failedObservations > 0 || history.instructionsCoverage === "partial",
    historyTruncated: history.truncated === true,
    historyUrl,
    evidenceUrl: changes.length === 1 ? changes[0].url : historyUrl,
  };
}

/** Mount a same-origin vendored button. Requests begin only on its first activation. */
export function mountRetestButton(container, options) {
  const doc = container.ownerDocument;
  const copy = options.lang === "ru" ? COPY.ru : COPY.en;
  const widget = doc.createElement("div");
  widget.className = "histor-retest";
  widget.dataset.state = "idle";
  const button = doc.createElement("button");
  button.type = "button";
  button.className = "histor-retest-button";
  button.textContent = copy.button;
  const status = doc.createElement("p");
  status.className = "histor-retest-status";
  status.setAttribute("role", "status");
  const report = doc.createElement("div");
  report.className = "histor-retest-report";
  report.hidden = true;
  widget.append(button, status, report);
  container.append(widget);

  button.addEventListener("click", async () => {
    if (button.disabled) return;
    button.disabled = true;
    widget.dataset.state = "loading";
    status.textContent = copy.loading;
    try {
      const result = await fetchRetestBrief(options);
      if (result.status === "unavailable") {
        widget.dataset.state = "unavailable";
        status.textContent = copy.unavailable;
        return;
      }

      if (result.retest.length || result.instructionsChanged) {
        const checklist = doc.createElement("ul");
        for (const { tool, check } of result.retest) {
          const item = doc.createElement("li");
          item.textContent = tool ? `${tool} — ${check}` : check;
          checklist.append(item);
        }
        if (result.instructionsChanged) {
          const item = doc.createElement("li");
          item.textContent = copy.instructionsCheck;
          checklist.append(item);
        }
        report.append(checklist);
      }
      const observed = doc.createElement("p");
      observed.className = "histor-retest-window";
      observed.textContent = `${result.beforeAt} → ${result.afterAt}`;
      report.append(observed);
      if (result.events.length) {
        const label = doc.createElement("p");
        label.textContent = copy.history;
        const list = doc.createElement("ol");
        for (const event of result.events) {
          const item = doc.createElement("li");
          const text = event.kind === "instructions" ? copy.instructions : copy.evidence;
          if (event.observedAt) {
            const time = doc.createElement("time");
            time.dateTime = event.observedAt;
            time.textContent = event.observedAt;
            item.append(time, " · ");
          }
          if (event.url) {
            const link = doc.createElement("a");
            link.href = event.url;
            link.textContent = event.affectedTools?.length ? `${text} (${event.affectedTools.join(", ")})` : text;
            link.referrerPolicy = "no-referrer";
            item.append(link);
          } else {
            item.append(text);
          }
          list.append(item);
        }
        report.append(label, list);
      }
      for (const note of [
        result.instructionsStatus === "unknown" && copy.instructionsUnknown,
        !result.checklistAvailable && copy.checklistUnavailable,
        result.historyIncomplete && copy.incomplete,
        result.historyTruncated && copy.truncated,
      ].filter(Boolean)) {
        const paragraph = doc.createElement("p");
        paragraph.textContent = note;
        report.append(paragraph);
      }
      const evidence = doc.createElement("a");
      evidence.className = "histor-retest-evidence";
      evidence.href = result.historyUrl;
      evidence.textContent = copy.historyLink;
      evidence.referrerPolicy = "no-referrer";
      report.append(evidence);
      report.hidden = false;
      widget.dataset.state = "ready";
      status.textContent = copy[result.instructionsChanged ? "retest" : result.workflowStatus];
    } catch {
      widget.dataset.state = "error";
      status.textContent = copy.error;
    } finally {
      button.disabled = widget.dataset.state === "ready";
    }
  });
  return button;
}
