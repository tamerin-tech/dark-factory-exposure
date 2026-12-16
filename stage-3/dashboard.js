"use strict";

const byTestId = (id) => document.querySelector(`[data-testid="${id}"]`);
const tokenInput = byTestId("dashboard-token");
const refresh = byTestId("dashboard-refresh");
const filter = byTestId("exposures-ecosystem");
const exposureRows = byTestId("exposures");
const fleet = document.getElementById("fleet");
const actions = document.getElementById("fleet-actions");
const loading = document.getElementById("loading");
const authError = byTestId("dashboard-error");
const requestError = document.getElementById("request-error");
const exposureTable = document.getElementById("exposure-table");
const emptyList = document.getElementById("empty-list");
const metrics = {
  day: byTestId("summary-day"),
  open_exposures: byTestId("summary-open-exposures"),
  overdue: byTestId("summary-overdue"),
  exploited_open: byTestId("summary-exploited-open"),
  risk: byTestId("summary-risk"),
};

let currentRequest = null;
let requestedToken = null;

class AccessError extends Error {}

async function readFleetData(path, token, signal) {
  const response = await fetch(path, {
    headers: { Authorization: `Bearer ${token}` },
    cache: "no-store",
    signal,
  });
  if (response.status === 401 || response.status === 403) {
    throw new AccessError();
  }
  if (!response.ok) {
    throw new Error("Fleet request failed");
  }
  // Keep number literals as text to preserve exact decimal days and weights.
  const json = await response.text();
  return JSON.parse(json.replace(
    /"(?:[^"\\]|\\.)*"|-?\d+(?:\.\d+)?(?:[eE][+-]?\d+)?/g,
    (literal) => literal.startsWith('"') ? literal : JSON.stringify(literal),
  ));
}

function element(tag, text, className) {
  const node = document.createElement(tag);
  node.textContent = text;
  if (className) {
    node.className = className;
  }
  return node;
}

function addField(row, testId, label, text, state) {
  const cell = document.createElement("td");
  cell.setAttribute("role", "cell");
  const fieldLabel = element("span", label, "field-label");
  fieldLabel.setAttribute("aria-hidden", "true");
  const value = element("span", text, state ? "state" : undefined);
  value.dataset.testid = testId;
  if (state) {
    value.dataset.state = state;
  }
  cell.append(fieldLabel, value);
  row.append(cell);
}

function showFleet(summary, exposures) {
  for (const [field, output] of Object.entries(metrics)) {
    output.textContent = summary[field];
  }
  const rows = document.createDocumentFragment();
  for (const exposure of exposures) {
    const id = `exposure-${exposure.deployment_id}/${exposure.advisory_id}`;
    const row = document.createElement("tr");
    row.setAttribute("role", "row");
    row.dataset.testid = id;
    const identity = element("th", exposure.deployment_id);
    identity.scope = "row";
    identity.append(element("span", exposure.advisory_id, "deployment-ref"));
    row.append(identity);

    const state = exposure.exploited ? "exploited" : exposure.overdue ? "overdue" : "open";
    addField(row, `${id}-package`, "Package", `${exposure.ecosystem} ${exposure.package}`);
    addField(row, `${id}-version`, "Version", exposure.version);
    addField(row, `${id}-due`, "Fix-by day", exposure.fix_by);
    addField(row, `${id}-state`, "State", state, state);
    rows.append(row);
  }
  exposureRows.replaceChildren(rows);
  exposureTable.hidden = exposures.length === 0;
  emptyList.hidden = exposures.length !== 0;
  actions.hidden = false;
  fleet.hidden = false;
}

function clearMessages() {
  authError.hidden = true;
  requestError.hidden = true;
  fleet.hidden = true;
}

async function loadFleet() {
  currentRequest?.abort();
  const request = new AbortController();
  currentRequest = request;
  const token = tokenInput.value;
  requestedToken = token;
  const query = new URLSearchParams({ limit: "50" });
  if (filter.value) {
    query.set("ecosystem", filter.value);
  }

  clearMessages();
  loading.hidden = false;
  try {
    const [summary, result] = await Promise.all([
      readFleetData("/summary", token, request.signal),
      readFleetData(`/exposures?${query}`, token, request.signal),
    ]);
    if (currentRequest === request) {
      showFleet(summary, result.exposures);
    }
  } catch (error) {
    if (currentRequest === request) {
      if (error instanceof AccessError) {
        authError.hidden = false;
      } else {
        requestError.hidden = false;
      }
    }
  } finally {
    if (currentRequest === request) {
      currentRequest = null;
      loading.hidden = true;
    }
  }
}

document.getElementById("access-form").addEventListener("submit", (event) => {
  event.preventDefault();
  loadFleet();
});
refresh.addEventListener("click", loadFleet);
filter.addEventListener("change", loadFleet);
tokenInput.addEventListener("input", () => {
  if (requestedToken !== null && requestedToken !== tokenInput.value) {
    currentRequest?.abort();
    currentRequest = null;
    requestedToken = null;
    clearMessages();
    loading.hidden = true;
  }
});
