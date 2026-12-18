"use strict";

const byId = (id) => document.getElementById(id);
const dashboard = byId("dashboard");
const tokenInput = byId("ops-token");
const ecosystemFilter = byId("ecosystem-filter");
const historyInput = byId("as-of");
const knownInput = byId("known-on");
const refresh = document.querySelector('[data-testid="dashboard-refresh"]');
const exposureList = byId("exposures");
const scopeNames = {
  "": "All ecosystems",
  plain: "Plain",
  wren: "Wren",
  heron: "Heron",
  crane: "Crane",
};
const summaryFields = {
  day: "summary-day",
  open_exposures: "summary-open-exposures",
  overdue: "summary-overdue",
  exploited_open: "summary-exploited-open",
  risk: "summary-risk",
};
const readFormat = new Intl.DateTimeFormat(undefined, {
  dateStyle: "medium",
  timeStyle: "short",
});

let activeToken = "";
let requestId = 0;
let controller;
let lastRequest;
const currentView = { asOf: "", known: "" };
let requestedView = currentView;
let shownView = currentView;

class RequestError extends Error {
  constructor(status) {
    super("The service could not complete the request.");
    this.status = status;
  }
}

function exactJson(text) {
  // The API uses exact integer days and counts. Preserve number text before
  // the browser's native parser can round it to a floating-point value.
  const tokens = /"(?:\\[\s\S]|[^"\\])*"|-?(?:0|[1-9][0-9]*)(?:\.[0-9]+)?(?:[eE][+-]?[0-9]+)?/g;
  return JSON.parse(text.replace(tokens, (token) =>
    token.startsWith('"') ? token : JSON.stringify(token)
  ));
}

async function get(path, token, signal) {
  const response = await fetch(path, {
    headers: { Authorization: `Bearer ${token}` },
    cache: "no-store",
    credentials: "omit",
    signal,
  });
  if (!response.ok) {
    throw new RequestError(response.status);
  }
  return exactJson(await response.text());
}

function historyParams(query, { asOf, known }) {
  if (asOf !== "") query.set("as_of", asOf);
  if (known !== "") query.set("known", known);
  return query;
}

function exposurePath(ecosystem, limit, view, after = "") {
  const query = new URLSearchParams({ limit: String(limit) });
  if (ecosystem) query.set("ecosystem", ecosystem);
  if (after) query.set("after", after);
  return `/exposures?${historyParams(query, view)}`;
}

function element(tag, text, className = "") {
  const node = document.createElement(tag);
  node.textContent = text;
  if (className) node.className = className;
  return node;
}

function field(label, id, value, className = "") {
  const cell = document.createElement("div");
  const text = element("span", value, className);
  text.dataset.testid = id;
  cell.append(element("span", label, "row-label"), text);
  return cell;
}

function dueContext(fixBy, day, accepted) {
  const difference = BigInt(fixBy) - BigInt(day);
  if (difference === 0n) return "Due today";
  const amount = difference < 0n ? -difference : difference;
  const days = `${amount} ${amount === 1n ? "day" : "days"}`;
  if (difference < 0n) return accepted ? "Fix-by day has passed" : `${days} overdue`;
  return `${days} left`;
}

function renderExposure(row, day) {
  const prefix = `exposure-${row.deployment_id}/${row.advisory_id}`;
  const item = element("li", "", "exposure-row");
  item.dataset.testid = prefix;
  const identity = document.createElement("div");
  identity.append(
    element("strong", row.deployment_id),
    element("span", row.advisory_id, "row-note"),
  );
  const state = row.exploited ? "exploited" : row.overdue ? "overdue" : "open";
  const accepted = row.accepted_until !== null && row.accepted_until !== undefined;
  const due = field("Fix-by day", `${prefix}-due`, row.fix_by, "due-day");
  due.append(element("span", dueContext(row.fix_by, day, accepted), "row-note"));
  const stateCell = field("State", `${prefix}-state`, state, `state ${state}`);
  if (accepted) {
    const until = element("span", row.accepted_until);
    until.dataset.testid = `${prefix}-accepted-until`;
    const note = element("span", "Risk accepted through day ", "row-note acceptance");
    note.append(until);
    stateCell.append(note);
  }
  const packageCell = field("Package", `${prefix}-package`, `${row.ecosystem} ${row.package}`);
  if (Array.isArray(row.via)) {
    const via = element("span", row.via.join(", ") || "No top-level package");
    via.dataset.testid = `${prefix}-via`;
    const note = element("span", "Via ", "row-note via");
    note.append(via);
    packageCell.append(note);
  }
  item.append(
    identity,
    packageCell,
    field("Version", `${prefix}-version`, row.version, "version"),
    due,
    stateCell,
  );
  return item;
}

function rowCount(shown, total, ecosystem) {
  const count = total === null
    ? `Showing ${shown} · Counting matches…`
    : `Showing ${shown} of ${total}`;
  byId("list-caption").textContent = `${count} · ${scopeNames[ecosystem]}`;
}

async function countMatches(firstPage, ecosystem, view, token, signal) {
  let page = firstPage;
  let count = page.exposures.length;
  let previous = "";
  while (page.has_more) {
    const last = page.exposures.at(-1);
    if (!last) throw new Error("The exposure list did not advance.");
    const cursor = `${last.deployment_id}/${last.advisory_id}`;
    if (cursor === previous) throw new Error("The exposure list did not advance.");
    previous = cursor;
    page = await get(exposurePath(ecosystem, 500, view, cursor), token, signal);
    count += page.exposures.length;
  }
  return count;
}

function setSnapshotStatus(text, stale = false) {
  const snapshot = byId("snapshot-status");
  snapshot.textContent = text;
  snapshot.classList.toggle("stale", stale);
}

function showAuthError() {
  activeToken = "";
  requestedView = currentView;
  shownView = currentView;
  clearHistoryInputs();
  dashboard.hidden = true;
  refresh.disabled = true;
  const error = byId("auth-error");
  error.textContent = "Enter a valid ops token, then open the dashboard again.";
  error.hidden = false;
  tokenInput.focus();
}

function clearHistoryInputs() {
  historyInput.value = "";
  knownInput.value = "";
}

function setHistoryError(message = "", input = historyInput) {
  const target = byId("history-error");
  target.textContent = message;
  target.hidden = !message;
  historyInput.removeAttribute("aria-invalid");
  knownInput.removeAttribute("aria-invalid");
  if (message) {
    input.setAttribute("aria-invalid", "true");
    input.focus();
  }
}

function showRequestError(error, view) {
  if (error instanceof RequestError && (error.status === 401 || error.status === 403)) {
    showAuthError();
    return;
  }
  if (error instanceof RequestError && error.status === 422 && view.asOf !== "") {
    requestedView = shownView;
    if (view.asOf === shownView.asOf && view.known === shownView.known) {
      setSnapshotStatus("Out of date · Last read", true);
    }
    setHistoryError(
      "A selected day is outside the available history. Enter recorded days or choose Current day.",
      view.known === "" ? historyInput : knownInput,
    );
    return;
  }
  byId("request-message").textContent = dashboard.hidden
    ? "Fleet data could not be loaded. Retry to reconnect."
    : "Fleet data could not be refreshed. These results are out of date.";
  if (!dashboard.hidden) setSnapshotStatus("Out of date · Last read", true);
  byId("request-error").hidden = false;
}

async function load({ token, ecosystem, view }) {
  const id = ++requestId;
  controller?.abort();
  controller = new AbortController();
  const { signal } = controller;
  lastRequest = { token, ecosystem, view };
  requestedView = view;
  byId("auth-error").hidden = true;
  byId("request-error").hidden = true;
  setHistoryError();
  if (activeToken !== token) {
    dashboard.hidden = true;
    refresh.disabled = true;
  }
  if (!token) {
    byId("loading-status").hidden = true;
    dashboard.setAttribute("aria-busy", "false");
    showAuthError();
    return;
  }

  dashboard.setAttribute("aria-busy", "true");
  byId("loading-text").textContent = dashboard.hidden
    ? "Reading fleet data…"
    : "Refreshing fleet data…";
  byId("loading-status").hidden = false;
  try {
    const query = historyParams(new URLSearchParams(), view);
    const summaryPath = query.size ? `/summary?${query}` : "/summary";
    const [summary, page] = await Promise.all([
      get(summaryPath, token, signal),
      get(exposurePath(ecosystem, 50, view), token, signal),
    ]);
    if (id !== requestId) return;

    const rows = page.exposures.slice(0, 50);
    const rendered = rows.map((row) => renderExposure(row, summary.day));
    if (Object.keys(summaryFields).some((name) => !/^[0-9]+$/.test(summary[name]))) {
      throw new Error("Invalid numeric summary.");
    }
    for (const [name, testId] of Object.entries(summaryFields)) {
      dashboard.querySelector(`[data-testid="${testId}"]`).textContent = summary[name];
    }
    exposureList.replaceChildren(...rendered);
    byId("empty-list").hidden = rows.length > 0;
    const read = new Date();
    const lastRead = byId("last-read");
    lastRead.dateTime = read.toISOString();
    lastRead.textContent = readFormat.format(read);
    setSnapshotStatus("Read");
    shownView = view;
    byId("view-day").textContent = view.asOf === "" ? "Current fleet" : `End of day ${summary.day}`;
    const knowledge = byId("view-known");
    knowledge.hidden = view.asOf === "";
    knowledge.textContent = view.known === "" ? "Latest information" : `Known through day ${view.known}`;
    byId("reporting-context").textContent = view.asOf === ""
      ? "Latest accepted day covered by the data."
      : "The day selected for this historical view.";
    activeToken = token;
    ecosystemFilter.value = ecosystem;
    refresh.disabled = false;
    dashboard.hidden = false;
    dashboard.setAttribute("aria-busy", "false");
    byId("loading-status").hidden = true;

    const hasCount = !ecosystem || !page.has_more;
    const total = !ecosystem ? summary.open_exposures : rows.length;
    rowCount(rows.length, hasCount ? total : null, ecosystem);
    if (!hasCount) {
      const count = await countMatches(page, ecosystem, view, token, signal);
      if (id === requestId) rowCount(rows.length, count, ecosystem);
    }
  } catch (error) {
    if (id === requestId) {
      showRequestError(error, view);
      if (!dashboard.hidden && byId("list-caption").textContent.includes("Counting")) {
        byId("list-caption").textContent = `Showing ${exposureList.childElementCount} · Total unavailable · ${scopeNames[ecosystem]}`;
      }
    }
  } finally {
    if (id === requestId) {
      dashboard.setAttribute("aria-busy", "false");
      byId("loading-status").hidden = true;
    }
  }
}

function readFleet(token = activeToken, view = requestedView) {
  void load({ token, ecosystem: ecosystemFilter.value, view });
}

byId("access-form").addEventListener("submit", (event) => {
  event.preventDefault();
  const token = tokenInput.value;
  if (token !== activeToken) clearHistoryInputs();
  readFleet(token, token === activeToken ? requestedView : currentView);
});
refresh.addEventListener("click", () => readFleet());
ecosystemFilter.addEventListener("change", () => readFleet());
function rejectHistory(message, input) {
  requestId++;
  controller?.abort();
  requestedView = shownView;
  dashboard.setAttribute("aria-busy", "false");
  byId("loading-status").hidden = true;
  byId("request-error").hidden = true;
  setHistoryError(message, input);
}

function dayText(input) {
  return input.value.trim().replace(/^0+(?=\d)/, "");
}

byId("history-form").addEventListener("submit", (event) => {
  event.preventDefault();
  const asOf = dayText(historyInput);
  const known = dayText(knownInput);
  if (!/^[0-9]+$/.test(asOf)) {
    rejectHistory("Enter an as-of day as a nonnegative whole number.", historyInput);
    return;
  }
  if (known !== "" && !/^[0-9]+$/.test(known)) {
    rejectHistory("Enter a known day as a nonnegative whole number.", knownInput);
    return;
  }
  if (known !== "" && (known.length < asOf.length || (known.length === asOf.length && known < asOf))) {
    rejectHistory("The known day must be on or after the as-of day.", knownInput);
    return;
  }
  historyInput.value = asOf;
  knownInput.value = known;
  readFleet(activeToken, { asOf, known });
});
byId("current-day").addEventListener("click", () => {
  clearHistoryInputs();
  readFleet(activeToken, currentView);
});
byId("retry").addEventListener("click", () => {
  if (lastRequest) void load(lastRequest);
});
byId("toggle-token").addEventListener("click", (event) => {
  const show = tokenInput.type === "password";
  tokenInput.type = show ? "text" : "password";
  event.currentTarget.textContent = show ? "Hide" : "Show";
  event.currentTarget.setAttribute("aria-label", `${show ? "Hide" : "Show"} ops token`);
});
