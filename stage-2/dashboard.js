"use strict";

const testElement = (name) => document.querySelector(`[data-testid="${name}"]`);
const tokenInput = testElement("dashboard-token");
const refresh = testElement("dashboard-refresh");
const tokenError = testElement("dashboard-error");
const ecosystem = testElement("exposures-ecosystem");
const rows = testElement("exposures");
const connectionError = document.getElementById("connection-error");
const noRows = document.getElementById("exposures-empty");
const fleet = document.getElementById("fleet");
const summaryFields = ["day", "open_exposures", "overdue", "exploited_open", "risk"];

let submittedToken = null;
let activeRequest = null;

function hideFleet() {
  fleet.hidden = true;
  rows.replaceChildren();
  for (const field of summaryFields) {
    testElement(`summary-${field.replaceAll("_", "-")}`).textContent = "";
  }
}

function requestError(status) {
  const error = new Error("Fleet request failed");
  error.status = status;
  return error;
}

function authorizationHeaders(token) {
  // Fetch headers accept byte strings. The service accepts UTF-8 bearer values.
  const bytes = new TextEncoder().encode(token);
  const wire = Array.from(bytes, (byte) => String.fromCharCode(byte)).join("");
  try {
    return new Headers({Authorization: `Bearer ${wire}`});
  } catch {
    throw requestError(401);
  }
}

async function read(path, headers, signal) {
  const response = await fetch(path, {headers, signal});
  if (!response.ok) throw requestError(response.status);
  // Keep integer day and risk values exact when displaying the API response.
  const text = await response.text();
  return JSON.parse(text.replace(/("(?:day|open_exposures|overdue|exploited_open|risk|fix_by)":\s*)(\d+)(?=\s*[,}])/g, '$1"$2"'));
}

function exposureRow(exposure) {
  const id = `exposure-${exposure.deployment_id}/${exposure.advisory_id}`;
  const row = document.createElement("tr");
  row.dataset.testid = id;
  const cells = [
    [null, exposure.deployment_id],
    [null, exposure.advisory_id],
    ["package", `${exposure.ecosystem} ${exposure.package}`],
    ["version", exposure.version],
    ["due", exposure.fix_by],
  ];
  for (const [name, value] of cells) {
    const cell = document.createElement("td");
    if (name !== null) cell.dataset.testid = `${id}-${name}`;
    if (name === "due") cell.className = "numeric";
    cell.textContent = value;
    row.append(cell);
  }
  const state = exposure.exploited ? "exploited" : exposure.overdue ? "overdue" : "open";
  const stateCell = document.createElement("td");
  const badge = document.createElement("span");
  badge.className = "state";
  badge.dataset.testid = `${id}-state`;
  badge.dataset.state = state;
  badge.textContent = state;
  stateCell.append(badge);
  row.append(stateCell);
  return row;
}

async function updateFleet(clear) {
  activeRequest?.abort();
  const request = new AbortController();
  activeRequest = request;
  tokenError.hidden = true;
  connectionError.hidden = true;
  if (clear) hideFleet();
  fleet.setAttribute("aria-busy", "true");
  const token = submittedToken;
  const query = new URLSearchParams({limit: "50"});
  if (ecosystem.value) query.set("ecosystem", ecosystem.value);

  try {
    const headers = authorizationHeaders(token);
    const summary = await read("/summary", headers, request.signal);
    const {exposures} = await read(`/exposures?${query}`, headers, request.signal);
    if (request.signal.aborted) return;
    for (const field of summaryFields) {
      testElement(`summary-${field.replaceAll("_", "-")}`).textContent = summary[field];
    }
    rows.replaceChildren(...exposures.map(exposureRow));
    noRows.hidden = exposures.length !== 0;
    fleet.hidden = false;
  } catch (error) {
    if (request.signal.aborted) return;
    hideFleet();
    if (error.status === 401 || error.status === 403) {
      tokenError.hidden = false;
    } else {
      connectionError.hidden = false;
    }
  } finally {
    if (activeRequest === request) fleet.removeAttribute("aria-busy");
  }
}

document.getElementById("fleet-access").addEventListener("submit", (event) => {
  event.preventDefault();
  submittedToken = tokenInput.value;
  refresh.disabled = false;
  updateFleet(true);
});
refresh.addEventListener("click", () => updateFleet(false));
ecosystem.addEventListener("change", () => updateFleet(false));
