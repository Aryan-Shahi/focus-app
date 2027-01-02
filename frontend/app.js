// ---------- helper: call the backend ----------
async function api(method, url, body) {
  const options = { method };
  if (body) {
    options.headers = { "Content-Type": "application/json" };
    options.body = JSON.stringify(body);
  }
  const res = await fetch(url, options);
  if (!res.ok) {
    const text = await res.text();
    alert("Error " + res.status + ": " + text);
    throw new Error(text);
  }
  return res.status === 204 ? null : res.json();
}

// ---------- status line ----------
async function showStatus() {
  const el = document.getElementById("status");
  try {
    const [server, db] = await Promise.all(
      ["/api/health", "/api/health/db"].map(async (url) => (await fetch(url)).json()));
    el.textContent = "Server: " + server.status + " | Database: " + db.database;
  } catch (err) {
    el.textContent = "Server: unreachable";
  }
}

// ---------- formatting helpers ----------
function formatDuration(totalSeconds) {
  const s = Math.max(0, Math.floor(totalSeconds));
  const h = String(Math.floor(s / 3600)).padStart(2, "0");
  const m = String(Math.floor((s % 3600) / 60)).padStart(2, "0");
  const sec = String(s % 60).padStart(2, "0");
  return h + ":" + m + ":" + sec;
}

function parseServerTime(text) {
  // Some databases return times without a timezone; the server uses UTC.
  const hasZone = /([zZ]|[+-]\d\d:?\d\d)$/.test(text);
  return Date.parse(hasZone ? text : text + "Z");
}

// ---------- timer settings (remembered in this browser) ----------
const SETTINGS_KEY = "timerSettings";
function loadSettings() {
  const defaults = { mode: "stopwatch", focus: 25, brk: 5 };
  try {
    return Object.assign(defaults, JSON.parse(localStorage.getItem(SETTINGS_KEY) || "{}"));
  } catch (err) {
    return defaults;
  }
}
function saveSettings() {
  try { localStorage.setItem(SETTINGS_KEY, JSON.stringify(settings)); } catch (err) { /* ignore */ }
}
const settings = loadSettings();

// ---------- timer state ----------
// running is null, or { session: {...}, title: "..." }
let running = null;
const BREAK_KEY = "breakEndsAt";
let breakEndsAt = null; // time (ms) when the current break ends, or null
try { breakEndsAt = Number(localStorage.getItem(BREAK_KEY)) || null; } catch (err) { /* ignore */ }
if (breakEndsAt !== null && breakEndsAt <= Date.now()) setBreak(null);
function setBreak(value) {
  breakEndsAt = value;
  try {
    if (value === null) localStorage.removeItem(BREAK_KEY);
    else localStorage.setItem(BREAK_KEY, String(value));
  } catch (err) { /* ignore */ }
}
let finishing = false;  // true while a Pomodoro focus session is being auto-stopped
let retryFinishAt = 0;  // after a failed auto-stop, wait before trying again

function notify(title, body) {
  try { // short beep
    const ctx = new (window.AudioContext || window.webkitAudioContext)();
    const osc = ctx.createOscillator();
    osc.connect(ctx.destination);
    osc.frequency.value = 880;
    osc.start();
    osc.stop(ctx.currentTime + 0.3);
  } catch (err) { /* no audio available */ }
  try {
    if (window.Notification && Notification.permission === "granted") new Notification(title, { body });
  } catch (err) { /* ignore */ }
}

async function finishPomodoro() {
  if (finishing || Date.now() < retryFinishAt) return;
  finishing = true;
  try {
    // The server caps the saved time at the planned focus length.
    await api("POST", "/api/timers/stop", { cap_seconds: Math.max(1, Math.round(settings.focus * 60)) });
    const focusEnd = running
      ? Math.min(Date.now(), parseServerTime(running.session.started_at) + settings.focus * 60 * 1000)
      : Date.now();
    setBreak(focusEnd + settings.brk * 60 * 1000);
    notify("Focus session done", "Take a " + settings.brk + " minute break.");
    await renderTree();
  } catch (err) {
    retryFinishAt = Date.now() + 30000; // not every second
    await renderTree(); // the timer may already be stopped in another tab
  } finally {
    finishing = false;
  }
}

function updateTimerBar() {
  const bar = document.getElementById("timer-bar");
  const breakBar = document.getElementById("break-bar");
  if (running) {
    breakBar.style.display = "none";
    bar.style.display = "block";
    document.getElementById("timer-title").textContent = running.title;
    const elapsed = (Date.now() - parseServerTime(running.session.started_at)) / 1000;
    if (running.session.mode === "pomodoro") {
      const left = settings.focus * 60 - elapsed;
      document.getElementById("timer-label").textContent = "Focus:";
      document.getElementById("timer-clock").textContent = formatDuration(Math.ceil(left)) + " left";
      if (left <= 0) finishPomodoro();
    } else {
      document.getElementById("timer-label").textContent = "Running:";
      document.getElementById("timer-clock").textContent = formatDuration(elapsed);
    }
    return;
  }
  bar.style.display = "none";
  if (breakEndsAt === null) {
    breakBar.style.display = "none";
    return;
  }
  const left = (breakEndsAt - Date.now()) / 1000;
  if (left <= 0) {
    setBreak(null);
    breakBar.style.display = "none";
    notify("Break over", "Ready for the next focus session.");
  } else {
    breakBar.style.display = "block";
    document.getElementById("break-clock").textContent = formatDuration(Math.ceil(left)) + " left";
  }
}

async function startTimer(nodeId) {
  setBreak(null); // starting work cancels a break
  if (settings.mode === "pomodoro") {
    try {
      if (window.Notification && Notification.permission === "default") Notification.requestPermission();
    } catch (err) { /* ignore */ }
  }
  try {
    await api("POST", "/api/timers/start", { node_id: nodeId, mode: settings.mode });
  } finally {
    await renderTree(); // also after an error, so the buttons match the server
  }
}

async function stopTimer() {
  try {
    await api("POST", "/api/timers/stop");
  } finally {
    await renderTree(); // also after an error, so the buttons match the server
  }
}

// ---------- collapsed folders (remembered in this browser) ----------
function loadCollapsed() {
  try {
    return new Set(JSON.parse(localStorage.getItem("collapsed") || "[]"));
  } catch (err) {
    return new Set();
  }
}
function saveCollapsed() {
  try {
    localStorage.setItem("collapsed", JSON.stringify([...collapsed]));
  } catch (err) { /* ignore */ }
}
const collapsed = loadCollapsed();

// ---------- tree ----------
let treeData = []; // the last tree received from /api/tree

async function addNode(title, nodeType, parentId) {
  title = (title || "").trim();
  if (!title) return;
  await api("POST", "/api/nodes", { title, node_type: nodeType, parent_id: parentId });
  await renderTree();
}

function makeButton(label, onClick) {
  const b = document.createElement("button");
  b.textContent = label;
  b.addEventListener("click", onClick);
  return b;
}

function makeProgress(node) {
  const line = document.createElement("div");
  line.className = "progress-line";
  const bar = document.createElement("progress");
  bar.max = 100;
  bar.value = node.percent_done;
  const text = document.createElement("span");
  text.className = "time";
  text.textContent =
    node.items_done + "/" + node.items_total + " done \u00B7 " +
    node.items_left + " left \u00B7 " +
    node.percent_done + "% done \u00B7 " + node.percent_left + "% left";
  line.appendChild(bar);
  line.appendChild(text);
  return line;
}

function buildList(nodes) {
  const ul = document.createElement("ul");

  for (const node of nodes) {
    const isTask = node.node_type === "task";
    const li = document.createElement("li");
    const row = document.createElement("div");
    row.className = "row";

    // collapse toggle for anything that can hold children
    if (!isTask) {
      const isCollapsed = collapsed.has(node.id);
      row.appendChild(makeButton(isCollapsed ? "Show" : "Hide", () => {
        if (collapsed.has(node.id)) collapsed.delete(node.id);
        else collapsed.add(node.id);
        saveCollapsed();
        drawTree();
      }));
    }

    // checkbox for tasks and syllabus units
    if (isTask || node.node_type === "unit") {
      const box = document.createElement("input");
      box.type = "checkbox";
      box.checked = node.is_done;
      box.setAttribute("aria-label", "Done: " + node.title);
      box.addEventListener("change", async () => {
        await api("PATCH", "/api/nodes/" + node.id, { is_done: box.checked });
        await renderTree();
      });
      row.appendChild(box);
    }

    const label = document.createElement("span");
    const icon = node.node_type === "folder" ? " Folder: " : " ";
    label.textContent = icon + node.title;
    if (node.is_done) label.className = "done";
    row.appendChild(label);

    if (isTask || node.node_type === "unit") row.append(...taskBadges(node));

    // time: a task shows its own time, a folder shows everything inside it
    if (node.total_seconds > 0) {
      const time = document.createElement("span");
      time.className = "time";
      time.textContent = "Time " + formatDuration(node.total_seconds);
      row.appendChild(time);
    }

    if (isTask || node.node_type === "unit") {
      const isRunningHere = running && running.session.node_id === node.id;
      if (isRunningHere) {
        row.appendChild(makeButton("Stop", stopTimer));
      } else {
        const play = makeButton("Start", () => startTimer(node.id));
        play.disabled = running !== null; // only one timer at a time
        row.appendChild(play);
      }
    }
    if (!isTask) {
      row.appendChild(makeButton("+ Folder", () => addNode(prompt("Folder name?"), "folder", node.id)));
      row.appendChild(makeButton("+ Task", () => addNode(prompt("Task name?"), "task", node.id)));
    }

    for (const [label, direction] of [["Up", "up"], ["Down", "down"]]) {
      row.appendChild(makeButton(label, async () => {
        await api("POST", "/api/nodes/" + node.id + "/reorder", { direction });
        await renderTree();
      }));
    }
    row.appendChild(makeButton("Rename", async () => {
      const title = (prompt("New name?", node.title) || "").trim();
      if (!title) return;
      await api("PATCH", "/api/nodes/" + node.id, { title });
      await renderTree();
    }));
    if (isTask || node.node_type === "unit") {
      row.appendChild(makeButton("Details", () => openDetails(node)));
    }
    row.appendChild(makeButton("Move", () => openDestDialog(node, "move")));
    row.appendChild(makeButton("Copy", () => openDestDialog(node, "copy")));
    row.appendChild(makeButton("Delete", async () => {
      const msg = isTask ? "Delete this task?" : "Delete this folder and everything inside it?";
      if (!confirm(msg)) return;
      await api("DELETE", "/api/nodes/" + node.id);
      await renderTree();
    }));

    // occasional actions sit behind "More" so rows stay easy to scan
    const more = document.createElement("details");
    more.className = "more";
    const summary = document.createElement("summary");
    summary.textContent = "More";
    summary.setAttribute("aria-label", "More actions for " + node.title);
    more.appendChild(summary);
    const extra = ["Details", "Up", "Down", "Rename", "Move", "Copy", "Delete"];
    more.append(...[...row.querySelectorAll("button")].filter((btn) => extra.includes(btn.textContent)));
    row.appendChild(more);

    li.appendChild(row);
    if (!isTask && node.items_total > 0) li.appendChild(makeProgress(node));
    if (!isTask && node.children.length > 0 && !collapsed.has(node.id)) {
      li.appendChild(buildList(node.children));
    }
    ul.appendChild(li);
  }
  return ul;
}

function drawTree() {
  const tree = document.getElementById("tree");
  tree.innerHTML = "";
  if (treeData.length === 0) {
    tree.textContent = "Nothing here yet. Add a folder or task above.";
  } else {
    tree.appendChild(buildList(treeData));
  }
}

function findNode(nodes, id) {
  for (const node of nodes) {
    const found = node.id === id ? node : findNode(node.children, id);
    if (found) return found;
  }
  return null;
}

let treeRequest = 0;
async function renderTree() {
  const request = ++treeRequest;
  const [session, tree] = await Promise.all([
    api("GET", "/api/timers/current"), api("GET", "/api/tree"),
  ]);
  if (request !== treeRequest) return; // a newer refresh is on its way
  treeData = tree;
  const node = session && findNode(tree, session.node_id);
  running = session ? { session, title: node ? node.title : "" } : null;
  updateTimerBar();
  drawTree();
}

// ---------- move / copy dialog ----------
let pendingAction = null; // { node, action }

function collectIds(node, ids) {
  ids.add(node.id);
  for (const child of node.children) collectIds(child, ids);
  return ids;
}

function destinationOptions(nodes, depth, excluded, out) {
  for (const n of nodes) {
    if (n.node_type === "task" || excluded.has(n.id)) continue;
    out.push({ id: n.id, label: "\u00A0\u00A0".repeat(depth) + n.title });
    destinationOptions(n.children, depth + 1, excluded, out);
  }
  return out;
}

function openDestDialog(node, action) {
  pendingAction = { node, action };
  document.getElementById("dest-heading").textContent =
    (action === "move" ? "Move" : "Copy") + " \u201C" + node.title + "\u201D to:";
  const select = document.getElementById("dest-select");
  select.innerHTML = "";
  const top = document.createElement("option");
  top.value = "";
  top.textContent = "(Top level)";
  select.appendChild(top);
  const excluded = collectIds(node, new Set()); // can't go inside itself
  for (const opt of destinationOptions(treeData, 0, excluded, [])) {
    const o = document.createElement("option");
    o.value = String(opt.id);
    o.textContent = opt.label;
    select.appendChild(o);
  }
  const dlg = document.getElementById("dest-dialog");
  if (dlg.showModal) dlg.showModal();
  else dlg.setAttribute("open", "");
}

function closeDestDialog() {
  const dlg = document.getElementById("dest-dialog");
  if (dlg.close) dlg.close();
  else dlg.removeAttribute("open");
  pendingAction = null;
}

document.getElementById("dest-cancel").addEventListener("click", closeDestDialog);
document.getElementById("dest-confirm").addEventListener("click", async () => {
  if (!pendingAction) return;
  const { node, action } = pendingAction;
  const value = document.getElementById("dest-select").value;
  const parentId = value === "" ? null : Number(value);
  closeDestDialog();
  await api("POST", "/api/nodes/" + node.id + "/" + action, { parent_id: parentId });
  await renderTree();
});

// ---------- start ----------
document.getElementById("add-root").addEventListener("click", async () => {
  const input = document.getElementById("new-title");
  const type = document.getElementById("new-type").value;
  await addNode(input.value, type, null);
  input.value = "";
});
document.getElementById("timer-stop").addEventListener("click", stopTimer);
document.getElementById("break-skip").addEventListener("click", () => { setBreak(null); updateTimerBar(); });

// timer settings controls
const modeSelect = document.getElementById("timer-mode");
const focusInput = document.getElementById("focus-min");
const breakInput = document.getElementById("break-min");
modeSelect.value = settings.mode;
focusInput.value = settings.focus;
breakInput.value = settings.brk;
function applySettingsUi() {
  document.getElementById("pomodoro-settings").style.display = settings.mode === "pomodoro" ? "inline" : "none";
}
function readSettings() {
  settings.mode = modeSelect.value;
  const focus = Number(focusInput.value);
  const brk = Number(breakInput.value);
  if (focus >= 0.1) settings.focus = focus;
  if (brk >= 0.1) settings.brk = brk;
  saveSettings();
  applySettingsUi();
}
[modeSelect, focusInput, breakInput].forEach((el) => el.addEventListener("change", readSettings));
applySettingsUi();

setInterval(updateTimerBar, 1000); // tick the clock
showStatus();
Promise.resolve(window.repeatsSynced).then(renderTree);
