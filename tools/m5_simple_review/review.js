"use strict";

const packet = JSON.parse(document.querySelector("#review-data").textContent);
const checker = packet.role === "CHECKER";
const screen = document.querySelector("#screen");
const storageStatus = document.querySelector("#storage-status");
const storageKey = "m5-review-v1:" + packet.role + ":" + packet.assignment;
const labels = {
  SUPPORTED: "Supported",
  CONTRADICTED: "Contradicted",
  UNVERIFIABLE: "Unverifiable",
};
const reasons = {
  clear: "Clear and directly actionable",
  facts: "Clear facts with limited guidance",
  limits: "Useful with minor limitations",
  relevance: "Unclear or weakly relevant",
  action: "Too generic or hard to act on",
  support: "Concern about factual or timing support",
  other: "Other reason",
};
const guesses = {
  FACTS_ONLY: "Facts only",
  ANALYSIS_ASSISTANCE: "Analysis assistance",
  UNSURE: "Unsure",
};
const anchors = [
  "Misleading or unusable",
  "Materially unclear or weakly relevant",
  "Understandable but generic or weakly actionable",
  "Clear, relevant, actionable and non-contradictory with minor limitations",
  "Exceptionally clear and directly actionable without unsupported content",
];
const scale = ["1", "2", "3", "4", "5"];
const types = {
  normalized_session_count: "Session count",
  total_scope_workload_hours: "Total scheduled hours",
  hours_by_day: "Scheduled hours",
  day_event_distribution: "Session count",
  earliest_latest_observed: "Schedule boundary",
  tied_busiest_active_days: "Busiest active days",
  tied_lightest_active_days: "Lightest active days",
  occupied_interval: "Occupied interval",
  critical_recommendation_window: "Recommendation window",
};

function escapeHtml(value) {
  return String(value ?? "").replace(/[&<>"']/g, char => ({
    "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;",
  }[char]));
}

function escapeCsv(value, humanText = false) {
  let text = String(value ?? "");
  if (humanText && /^\s*[=+@-]/.test(text)) text = "'" + text;
  return '"' + text.replaceAll('"', '""') + '"';
}

function csvText(columns, rows, humanColumns) {
  const lines = rows.map(row => columns.map(key => escapeCsv(row[key], humanColumns.includes(key))).join(","));
  return "\uFEFF" + [columns.join(","), ...lines].join("\r\n") + "\r\n";
}

function zipFiles(files) {
  const encoder = new TextEncoder();
  const local = [];
  const directory = [];
  let offset = 0;
  let directorySize = 0;
  for (const [name, content] of Object.entries(files)) {
    const filename = encoder.encode(name);
    const data = encoder.encode(content);
    let crc = 0xffffffff;
    for (const byte of data) {
      crc ^= byte;
      for (let bit = 0; bit < 8; bit += 1) crc = (crc >>> 1) ^ ((crc & 1) ? 0xedb88320 : 0);
    }
    crc = (crc ^ 0xffffffff) >>> 0;

    const entry = new DataView(new ArrayBuffer(30));
    entry.setUint32(0, 0x04034b50, true);
    entry.setUint16(4, 20, true);
    entry.setUint16(12, 33, true);
    entry.setUint32(14, crc, true);
    entry.setUint32(18, data.length, true);
    entry.setUint32(22, data.length, true);
    entry.setUint16(26, filename.length, true);
    local.push(entry.buffer, filename, data);

    const central = new DataView(new ArrayBuffer(46));
    central.setUint32(0, 0x02014b50, true);
    central.setUint16(4, 20, true);
    central.setUint16(6, 20, true);
    central.setUint16(14, 33, true);
    central.setUint32(16, crc, true);
    central.setUint32(20, data.length, true);
    central.setUint32(24, data.length, true);
    central.setUint16(28, filename.length, true);
    central.setUint32(42, offset, true);
    directory.push(central.buffer, filename);
    offset += entry.byteLength + filename.length + data.length;
    directorySize += central.byteLength + filename.length;
  }
  const end = new DataView(new ArrayBuffer(22));
  end.setUint32(0, 0x06054b50, true);
  const count = Object.keys(files).length;
  end.setUint16(8, count, true);
  end.setUint16(10, count, true);
  end.setUint32(12, directorySize, true);
  end.setUint32(16, offset, true);
  return new Blob([...local, ...directory, end.buffer], { type: "application/zip" });
}

function download(blob, filename) {
  const link = document.createElement("a");
  const url = URL.createObjectURL(blob);
  link.href = url;
  link.download = filename;
  document.body.append(link);
  link.click();
  link.remove();
  setTimeout(() => URL.revokeObjectURL(url), 30_000);
}

function currentDate() {
  const now = new Date();
  const two = value => String(value).padStart(2, "0");
  return [now.getFullYear(), two(now.getMonth() + 1), two(now.getDate())].join("-");
}

function blank() {
  return { version: 1, assignment: packet.assignment, role: packet.role, name: "",
    eligible: false, cursor: 0, summary: false, answers: {} };
}

function validName(name) {
  return typeof name === "string" && /[\p{L}\p{N}]/u.test(name) && name.trim().length <= 120;
}

function validDraft(draft) {
  return draft && draft.version === 1 && draft.assignment === packet.assignment && draft.role === packet.role &&
    typeof draft.name === "string" && typeof draft.eligible === "boolean" &&
    (!draft.eligible || validName(draft.name)) && typeof draft.summary === "boolean" &&
    Number.isInteger(draft.cursor) && draft.cursor >= 0 && draft.cursor < packet.cases.length &&
    draft.answers && !Array.isArray(draft.answers) && typeof draft.answers === "object" &&
    Object.entries(draft.answers).every(([index, a]) => /^\d+$/.test(index) &&
      Number(index) < packet.items.length && a && typeof a === "object" &&
      (checker ? Object.hasOwn(labels, a.judgment) && typeof a.note === "string" && typeof a.batch === "boolean" :
        (!a.score || scale.includes(a.score)) && (!a.reason || Object.hasOwn(reasons, a.reason)) &&
          (!a.guess || Object.hasOwn(guesses, a.guess)) && (!a.confidence || scale.includes(a.confidence)) &&
          (!a.extra || typeof a.extra === "string")));
}

let state = blank();
let storageAvailable = true;
try {
  const prior = localStorage.getItem(storageKey);
  if (prior) {
    const draft = JSON.parse(prior);
    if (validDraft(draft)) state = draft;
  }
  localStorage.setItem(storageKey, JSON.stringify(state));
} catch {
  storageAvailable = false;
}

function markStorage() {
  document.querySelector("#backup").hidden = storageAvailable;
  const text = storageAvailable ? "Progress saves on this device. Reopen this page in the same browser to resume." :
    "Local autosave is unavailable in this browser. Keep the tab open or download a progress backup.";
  if (storageStatus.textContent !== text) storageStatus.textContent = text;
}

function persist() {
  if (storageAvailable) {
    try {
      localStorage.setItem(storageKey, JSON.stringify(state));
    } catch {
      storageAvailable = false;
    }
  }
  markStorage();
}

function answer(index) {
  return state.answers[index] || {};
}

function scored(index) {
  const a = answer(index);
  return scale.includes(a.score) && Object.hasOwn(reasons, a.reason) &&
    (a.reason !== "other" || Boolean(a.extra?.trim()));
}

function done(index) {
  const a = answer(index);
  if (checker) {
    return Object.hasOwn(labels, a.judgment) && (a.judgment === "SUPPORTED" || Boolean(a.note?.trim()));
  }
  return scored(index) && Object.hasOwn(guesses, a.guess) && scale.includes(a.confidence);
}

const complete = caseData => caseData.items.every(done);
const scorePair = caseData => caseData.items.every(scored);
const countDone = () => packet.items.reduce((count, _, i) => count + Number(done(i)), 0);

function updateProgress() {
  const count = countDone();
  document.querySelector("#review-toolbar").hidden = !state.eligible;
  const progress = document.querySelector("#progress");
  progress.max = packet.items.length;
  progress.value = count;
  document.querySelector("#progress-label").textContent =
    `${count} / ${packet.items.length} ${checker ? "claims complete" : "outputs complete"}`;
  document.querySelector("#finish").hidden = state.summary;
}

function setCursor(index) {
  state.cursor = index;
  state.summary = false;
  render();
}

function finishCase() {
  const position = state.cursor;
  const next = packet.cases.findIndex((entry, i) => i > position && !complete(entry));
  const earlier = packet.cases.findIndex(entry => !complete(entry));
  if (next >= 0 || earlier >= 0) setCursor(next >= 0 ? next : earlier);
  else {
    state.summary = true;
    render();
  }
}

function moment(value) {
  if (typeof value !== "string") return String(value);
  return value.replace(/^(\d{4}-\d\d-\d\d)T(\d\d:\d\d)(?::00)?/, "$1 $2");
}

function intervalText(interval) {
  return `${moment(interval.start)} to ${moment(interval.end)}`;
}

function valueText(value) {
  if (Array.isArray(value)) return value.map(valueText).join(", ");
  if (value && typeof value === "object") {
    if (value.start && value.end) return intervalText(value);
    return JSON.stringify(value);
  }
  return moment(value);
}

function timeList(intervals) {
  return intervals.length ? '<ul class="times small">' + intervals.map(i =>
    "<li>" + escapeHtml(intervalText(i)) + "</li>").join("") + "</ul>" : '<p class="small">None recorded</p>';
}

function caseContext(context, expanded) {
  return `<details class="context" ${expanded ? "open" : ""}>
    <summary>Schedule and availability</summary>
    <p class="small">${escapeHtml(context.scope.start)} to ${escapeHtml(context.scope.end)}
      · ${escapeHtml(context.scope.timezone)} · ${escapeHtml(context.buffer_minutes)}-minute buffer</p>
    <div class="context-columns">
      <div><h3>Occupied times</h3>${timeList(context.busy_intervals)}</div>
      <div><h3>Declared availability</h3>${timeList(context.availability_intervals)}</div>
    </div>
    ${context.term_bounds ? '<p class="small">Term bounds ' + escapeHtml(valueText(context.term_bounds)) + '</p>' : ""}
    ${context.explicit_soft_preferences.length ? '<p class="small">Stated preferences ' + escapeHtml(valueText(context.explicit_soft_preferences)) + '</p>' : ""}
    <p class="small muted">${escapeHtml(context.note)}</p>
  </details>`;
}

function nav(caseData) {
  return `<div class="toolbar case-nav">
    <h2 id="case-heading" tabindex="-1">Case ${escapeHtml(caseData.id)} <span class="muted small">(${state.cursor + 1} of ${packet.cases.length})</span></h2>
    <div class="toolbar">
      <button type="button" data-go="${state.cursor - 1}" ${state.cursor === 0 ? "disabled" : ""}>Previous case</button>
      <button type="button" data-go="${state.cursor + 1}" ${state.cursor + 1 === packet.cases.length ? "disabled" : ""}>Next case</button>
    </div>
  </div>`;
}

function choice(index, field, value, text, extra = "") {
  return `<button type="button" data-index="${index}" data-field="${field}" data-value="${escapeHtml(value)}" aria-pressed="false" ${extra}>${escapeHtml(text)}</button>`;
}

function claimRow(index, sequence) {
  const item = packet.items[index];
  const [kind, suffix] = item.semantic_type.split(":");
  const description = (types[kind] || kind.replaceAll("_", " ")) + (suffix ? " · " + suffix : "");
  return `<article class="claim-row" data-row="${index}" aria-labelledby="claim-${index}">
    <dl><dt id="claim-${index}">${sequence}. ${escapeHtml(description)}</dt>
    <dd>${escapeHtml(valueText(item.display_value))}</dd></dl>
    <div class="choices" role="group" aria-label="Judgment for claim ${sequence}">
      ${Object.entries(labels).map(([key,label]) => choice(index, "judgment", key, label)).join("")}
    </div>
    <div class="note" data-note-for="${index}" hidden>
      <label class="small" for="claim-note-${index}">What differed or could not be verified?</label>
      <textarea id="claim-note-${index}" data-edit="${index}" data-detail="note" rows="2" maxlength="1200">${escapeHtml(answer(index).note)}</textarea>
    </div>
  </article>`;
}

function claims(caseData) {
  const categories = {
    workload: ["Counts and workload", []],
    time: ["Occupied times and boundaries", []],
    windows: ["Recommendation windows", []],
  };
  caseData.items.forEach((index, i) => {
    const kind = packet.items[index].semantic_type.split(":")[0];
    const group = kind === "critical_recommendation_window" ? "windows" :
      ["occupied_interval", "earliest_latest_observed"].includes(kind) ? "time" : "workload";
    categories[group][1].push(claimRow(index, i + 1));
  });
  const grouped = Object.values(categories).filter(([, rows]) => rows.length).map(([name, rows]) =>
    `<section class="panel unit-group"><h3>${name}</h3>${rows.join("")}</section>`).join("");
  const folio = "Source_Folios.pdf#page=" + caseData.folios[0];
  return `${nav(caseData)}
    <section class="panel context">${caseContext(caseData.context, true)}</section>
    <div class="claim-layout">
      <aside class="panel sticky" aria-label="Source evidence">
        <h3>Source folio</h3>
        <a href="${folio}" target="_blank" rel="noopener">Open source PDF · printed page${caseData.originalPages.length > 1 ? "s" : ""} ${caseData.originalPages.join(", ")}</a>
        ${caseData.folios.map((page, i) =>
          `<img class="folio" src="Folio_${page}.png" alt="Printed timetable page ${caseData.originalPages[i]}">`).join("")}
      </aside>
      <div>
        <p>Use the printed schedule, case dates, availability and buffer to judge each claim.</p>
        <p class="small muted">Supported means directly backed by the evidence. Contradicted means the evidence shows it is false. Unverifiable means the evidence is insufficient.</p>
        ${grouped}
        <section class="panel batch" aria-labelledby="batch-title">
          <h3 id="batch-title">Apply one judgment to the remaining claims</h3>
          <p class="small">Check every remaining claim in this case and record individual exceptions first. A batch button confirms that all remaining claims were personally checked and share that judgment.</p>
          <p id="remaining" class="small" aria-live="polite"></p>
          <div class="choices">${Object.entries(labels).map(([key,label]) =>
            `<button type="button" data-batch="${key}">Reviewed · ${label}</button>`).join("")}</div>
          <label class="small" for="batch-note">Shared reason for a contradicted or unverifiable batch</label>
          <textarea id="batch-note" rows="2" maxlength="1200"></textarea>
          <p id="batch-message" class="message small" role="status"></p>
        </section>
      </div>
    </div>`;
}

function outputCard(index) {
  const item = packet.items[index];
  return `<section class="panel output-card" aria-label="Output ${escapeHtml(item.output_label)}">
      <h3>Output ${escapeHtml(item.output_label)}</h3>
      <pre class="frozen-output" tabindex="0" aria-label="Output ${escapeHtml(item.output_label)} text">${escapeHtml(item.output_text)}</pre>
      <a class="small" href="${escapeHtml(item.file)}" target="_blank" rel="noopener">Open original masked output</a>
      <fieldset><legend>Usefulness</legend><div class="choices score">
        ${scale.map((n, i) => choice(index, "score", n, n, `title="${escapeHtml(anchors[i])}" aria-label="${n} – ${escapeHtml(anchors[i])}"`)).join("")}
      </div></fieldset>
      <fieldset><legend>Short reason</legend><div class="choices reason">
        ${Object.entries(reasons).map(([key,label]) => choice(index, "reason", key, label)).join("")}
      </div><div class="note" data-other-for="${index}" hidden>
        <label class="small" for="other-${index}">Your reason</label>
        <input id="other-${index}" data-edit="${index}" data-detail="extra" type="text" maxlength="160" value="${escapeHtml(answer(index).extra)}">
      </div></fieldset>
    </section>`;
}

function guessCard(index) {
  const item = packet.items[index];
  return `<fieldset><legend>Output ${escapeHtml(item.output_label)}</legend>
    ${Object.entries(guesses).map(([key,label]) => `<div class="guess-row">
      <span>${label}</span><span class="confidence">${scale.map(n =>
        choice(index, "recognition", key + "|" + n, n, `aria-label="${label}, confidence ${n}"`)).join("")}</span>
    </div>`).join("")}
  </fieldset>`;
}

function ratings(caseData) {
  return `${nav(caseData)}
    <section class="panel context">${caseContext(caseData.context, true)}
      <details open><summary>Usefulness scale</summary><ol class="anchor-list">${anchors.map(a => "<li>" + a + "</li>").join("")}</ol></details>
    </section>
    <div class="paired">${caseData.items.map(outputCard).join("")}</div>
    <section id="guess-section" class="panel guesses" aria-labelledby="guess-title" ${scorePair(caseData) ? "" : "hidden"}>
      <h3 id="guess-title" tabindex="-1">Condition guesses</h3>
      <p class="small">For each output, select the response type you suspect and your confidence in one click. Confidence runs from 1 (low) to 5 (high).</p>
      <div class="paired">${caseData.items.map(guessCard).join("")}</div>
    </section>`;
}

function eligibility() {
  return `<section class="intro" aria-labelledby="eligibility-heading">
    <h2 id="eligibility-heading">Confirm eligibility</h2>
    <p>${escapeHtml(packet.eligibility)}</p>
    <form id="eligibility-form">
      <label for="reviewer">Your name</label>
      <input id="reviewer" type="text" autocomplete="name" required maxlength="120" value="${escapeHtml(state.name)}">
      <button type="submit" class="primary">I confirm my eligibility and will review independently</button>
      <p role="status" id="eligibility-message" class="message small"></p>
    </form>
  </section>`;
}

function summary() {
  const total = countDone();
  return `<section class="intro">
    <h2 id="case-heading" tabindex="-1">Final review</h2>
    <p>${escapeHtml(state.name)} · ${currentDate()}</p>
    <p>${total} of ${packet.items.length} ${checker ? "claims" : "outputs"} are complete. Select a case to inspect or correct it.</p>
    ${total < packet.items.length ? '<p class="muted">This review is partial. Missing judgments or measurements will stay blank.</p>' : ""}
    <div class="case-summary">${packet.cases.map((item,i) =>
      `<button type="button" data-go="${i}"><strong>${escapeHtml(item.id)}</strong><br>
      <span class="small">${item.items.filter(done).length} / ${item.items.length} complete</span></button>`).join("")}</div>
    <p class="small muted">Return the downloaded ZIP to the study coordinator.</p>
    <button type="button" class="primary" id="submit-review">Download ${total < packet.items.length ? "partial " : ""}review ZIP</button>
    <p role="status" id="submission-status" class="small"></p>
  </section>`;
}

function paintCase() {
  if (!state.eligible || state.summary) return;
  const caseData = packet.cases[state.cursor];
  screen.querySelectorAll("button[data-index]").forEach(button => {
    const { index, field, value } = button.dataset;
    const a = answer(index);
    const selected = field === "recognition" ? a.guess + "|" + a.confidence : a[field];
    button.setAttribute("aria-pressed", String(selected === value));
  });
  if (checker) {
    screen.querySelectorAll("[data-note-for]").forEach(box => {
      const a = answer(box.dataset.noteFor);
      box.hidden = !a.judgment || a.judgment === "SUPPORTED";
    });
    const remaining = caseData.items.filter(i => !answer(i).judgment).length;
    document.querySelector("#remaining").textContent = remaining + " unjudged claims in this case";
    screen.querySelectorAll("[data-batch]").forEach(button => { button.disabled = remaining === 0; });
  } else {
    screen.querySelectorAll("[data-other-for]").forEach(box => {
      box.hidden = answer(box.dataset.otherFor).reason !== "other";
    });
    document.querySelector("#guess-section").hidden = !scorePair(caseData);
  }
}

function render() {
  screen.innerHTML = !state.eligible ? eligibility() : state.summary ?
    summary() : (checker ? claims(packet.cases[state.cursor]) : ratings(packet.cases[state.cursor]));
  if (state.eligible) {
    document.querySelector("#case-heading").focus();
    window.scrollTo(0, 0);
  } else {
    document.querySelector("#reviewer").focus();
  }
  paintCase();
  updateProgress();
  persist();
}

function updateAnswer(index, values) {
  const caseData = packet.cases[state.cursor];
  const wasComplete = complete(caseData);
  const hadScores = !checker && scorePair(caseData);
  state.answers[index] = { ...answer(index), ...values };
  paintCase();
  updateProgress();
  persist();
  if (!wasComplete && complete(caseData)) finishCase();
  else if (!checker && !hadScores && scorePair(caseData)) {
    document.querySelector("#guess-title").focus();
  }
}

function submitReview() {
  const reference = new Map(packet.cases.map(c => [c.id,c]));
  const rows = packet.items.map((item, i) => {
    const a = answer(i);
    if (checker) {
      const context = reference.get(item.case_id);
      const source = `Source folio ${context.folios.join(", ")} (printed page ${context.originalPages.join(", ")}) and frozen case context`;
      // Preserve a selected label with a blank adjudication if the exception is still unfinished.
      return { ...item, actual_label: a.judgment || "", adjudication: done(i) ?
        source + (a.batch ? " · reviewer case batch" : " · individual judgment") +
        (a.note?.trim() ? " · " + a.note.trim() : "") : "" };
    }
    const guess = scorePair(reference.get(item.case_id)) && a.guess && a.confidence;
    return { ...item, usefulness_1_to_5: a.score || "",
      reason: a.reason === "other" ? (a.extra?.trim() || "") : (reasons[a.reason] || ""),
      condition_guess: guess ? a.guess : "", guess_confidence_1_to_5: guess ? a.confidence : "" };
  });
  const attestation = { role: packet.role, assignment_digest: packet.assignment,
    actual_reviewer: state.name.trim(), review_date_iso: currentDate(), eligibility_statement_confirmed_yes: "yes" };
  const files = {
    [packet.returnFile]: csvText(packet.returnColumns, rows, checker ? ["adjudication"] : ["reason"]),
    "Role_Eligibility.csv": csvText(packet.eligibilityColumns, [attestation], ["actual_reviewer"]),
  };
  download(zipFiles(files), "RQ4_" + packet.role + "_Review_Return.zip");
  document.querySelector("#submission-status").textContent = "Review ZIP downloaded.";
}

screen.addEventListener("submit", event => {
  if (event.target.id !== "eligibility-form") return;
  event.preventDefault();
  const name = document.querySelector("#reviewer").value.trim();
  if (!validName(name)) {
    document.querySelector("#eligibility-message").textContent = "Enter your name to confirm eligibility.";
    return;
  }
  state.name = name;
  state.eligible = true;
  render();
});

screen.addEventListener("click", event => {
  const button = event.target.closest("button");
  if (!button || button.disabled || !state.eligible) return;
  const { go, batch, index, field, value } = button.dataset;
  if (go !== undefined) setCursor(Number(go));
  else if (batch !== undefined) {
    const note = document.querySelector("#batch-note").value.trim();
    const message = document.querySelector("#batch-message");
    if (batch !== "SUPPORTED" && !note) {
      message.textContent = "Enter the shared reason before applying this batch judgment.";
      document.querySelector("#batch-note").focus();
      return;
    }
    const caseData = packet.cases[state.cursor];
    caseData.items.filter(i => !answer(i).judgment).forEach(i => {
      state.answers[i] = { judgment: batch, note: batch === "SUPPORTED" ? "" : note, batch: true };
    });
    message.textContent = "";
    persist();
    if (complete(caseData)) finishCase();
    else {
      paintCase();
      updateProgress();
    }
  } else if (field === "judgment") {
    updateAnswer(index, { judgment: value, note: answer(index).judgment === value ? (answer(index).note || "") : "", batch: false });
    const field = screen.querySelector(`[data-edit="${index}"]`);
    if (field && value !== "SUPPORTED") {
      field.value = answer(index).note;
      field.focus();
    }
  } else if (field === "recognition") {
    if (!scorePair(packet.cases[state.cursor])) return;
    const [guess, confidence] = value.split("|");
    updateAnswer(index, { guess, confidence });
  } else if (field) updateAnswer(index, { [field]: value });
  else if (button.id === "submit-review") submitReview();
});

screen.addEventListener("input", event => {
  const { edit, detail } = event.target.dataset;
  if (edit === undefined) return;
  state.answers[edit] = { ...answer(edit), [detail]: event.target.value };
  updateProgress();
  persist();
});

screen.addEventListener("change", event => {
  if (event.target.dataset.edit === undefined) return;
  const current = packet.cases[state.cursor];
  if (complete(current)) finishCase();
  else {
    paintCase();
    if (!checker && scorePair(current)) document.querySelector("#guess-title").focus();
  }
});

document.querySelector("#finish").addEventListener("click", () => {
  state.summary = true;
  render();
});
document.querySelector("#save-draft").addEventListener("click", () => {
  download(new Blob([JSON.stringify(state)], { type: "application/json" }), "RQ4_" + packet.role + "_Progress.json");
});
document.querySelector("#resume-draft").addEventListener("change", async event => {
  const file = event.target.files[0];
  if (!file) return;
  try {
    const draft = JSON.parse(await file.text());
    if (!validDraft(draft)) throw new Error("assignment");
    state = draft;
    render();
  } catch {
    storageStatus.textContent = "This backup could not be restored for the current review assignment.";
  }
  event.target.value = "";
});

document.querySelector("#title").textContent = checker ? "Independent claim and window review" : "Independent usefulness review";
document.title = document.querySelector("#title").textContent;
render();
