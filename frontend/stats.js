const $ = (id) => document.getElementById(id);
const tz = -new Date().getTimezoneOffset(); // minutes east of UTC

async function api(url, method, body) {
  const options = { method: method || "GET" };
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

function fmtDate(d) {
  return d.getFullYear() + "-" + String(d.getMonth() + 1).padStart(2, "0") + "-" + String(d.getDate()).padStart(2, "0");
}
const today = fmtDate(new Date());

function human(sec) { // 3725 -> "1h 2m"
  sec = Math.round(sec);
  if (sec < 60) return sec + "s";
  if (sec < 3600) return Math.round(sec / 60) + "m";
  return Math.floor(sec / 3600) + "h " + Math.round((sec % 3600) / 60) + "m";
}

function svgEl(name, attrs, text) {
  const el = document.createElementNS("http://www.w3.org/2000/svg", name);
  for (const k in attrs) el.setAttribute(k, attrs[k]);
  if (text !== undefined) el.textContent = text;
  return el;
}

// items: [{label, seconds, title}]
function barChart(svgId, items, labelEvery) {
  const svg = $(svgId);
  svg.innerHTML = "";
  const left = 50, right = 750, top = 10, bottom = 170;
  const max = Math.max(...items.map((i) => i.seconds), 1);
  const step = (right - left) / items.length;
  for (const v of [0, max / 2, max]) {
    const y = bottom - (v / max) * (bottom - top);
    svg.appendChild(svgEl("line", { x1: left, x2: right, y1: y, y2: y, stroke: "#ddd" }));
    svg.appendChild(svgEl("text", { x: left - 6, y: y + 4, "text-anchor": "end", "font-size": 11, fill: "#666" }, human(v)));
  }
  items.forEach((item, i) => {
    const h = (item.seconds / max) * (bottom - top);
    const x = left + step * i + step * 0.15;
    const bar = svgEl("rect", { x, y: bottom - h, width: step * 0.7, height: h, fill: "#40c463" });
    bar.appendChild(svgEl("title", {}, item.title + ": " + human(item.seconds)));
    svg.appendChild(bar);
    if (i % labelEvery === 0 || i === items.length - 1) {
      svg.appendChild(svgEl("text", { x: x + step * 0.35, y: bottom + 16, "text-anchor": "middle", "font-size": 10, fill: "#666" }, item.label));
    }
  });
}

function drawCards(t) {
  const items = [
    ["Today", human(t.today)], ["This week", human(t.week)], ["This month", human(t.month)],
    ["All time", human(t.all_time)], ["Sessions", t.sessions], ["Active days", t.active_days],
    ["Avg session", human(t.avg_session)], ["Avg per active day", human(t.avg_per_active_day)],
    ["Longest session", human(t.longest_session)],
    ["Current streak", t.current_streak + " d"], ["Longest streak", t.longest_streak + " d"],
  ];
  $("cards").innerHTML = "";
  for (const [label, value] of items) {
    const card = document.createElement("div");
    card.className = "card";
    const b = document.createElement("b");
    b.textContent = value;
    const s = document.createElement("span");
    s.textContent = label;
    card.append(b, s);
    $("cards").appendChild(card);
  }
}

async function loadSummary() {
  const data = await api("/api/stats/summary?end=" + today + "&tz_offset=" + tz + "&days=" + $("days").value);
  drawCards(data.totals);
  const every = Math.ceil(data.daily.length / 10);
  barChart("chart-daily", data.daily.map((d) => ({ label: d.date.slice(5), seconds: d.seconds, title: d.date })), every);
  barChart("chart-weekly", data.weekly.map((w) => ({ label: w.week_start.slice(5), seconds: w.seconds, title: "Week of " + w.week_start })), 2);
  barChart("chart-monthly", data.monthly.map((m) => ({ label: m.month.slice(2), seconds: m.seconds, title: m.month })), 2);
}

function buildList(nodes, parentSeconds) {
  const ul = document.createElement("ul");
  for (const n of nodes) {
    const li = document.createElement("li");
    const pct = parentSeconds ? Math.round((100 * n.seconds) / parentSeconds) : 0;
    const icon = n.node_type === "folder" ? "\uD83D\uDCC1 " : "";
    const name = document.createElement("span");
    name.className = "link";
    name.textContent = icon + n.title;
    name.addEventListener("click", () => showNode(n.id));
    li.append(name);
    const bar = document.createElement("span");
    bar.className = "bar";
    bar.style.width = Math.max(pct, 1) * 1.5 + "px";
    const meta = document.createElement("span");
    meta.className = "meta";
    meta.textContent = human(n.seconds) + " \u00B7 " + pct + "% \u00B7 " + n.sessions + " session" + (n.sessions === 1 ? "" : "s");
    li.append(bar, meta);
    if (n.children.length) li.appendChild(buildList(n.children, n.seconds));
    ul.appendChild(li);
  }
  return ul;
}

async function loadBreakdown() {
  const data = await api("/api/stats/breakdown?period=" + $("period").value + "&end=" + today + "&tz_offset=" + tz);
  const box = $("breakdown");
  box.innerHTML = "";
  $("breakdown-total").textContent = data.nodes.length
    ? "Total " + human(data.total_seconds) + " in " + data.sessions + " sessions (percentages are of the parent)"
    : "";
  if (data.nodes.length === 0) box.textContent = "No tracked time in this period.";
  else box.appendChild(buildList(data.nodes, data.total_seconds));
}

$("days").addEventListener("change", loadSummary);
$("period").addEventListener("change", loadBreakdown);
loadSummary();
loadBreakdown();

// ---------- drill-down for one task or folder ----------
async function showNode(id) {
  const d = await api("/api/stats/node/" + id + "?end=" + today + "&tz_offset=" + tz + "&days=30");
  $("detail").style.display = "block";
  $("detail-title").textContent = d.title + " (last 30 days)";
  $("detail-meta").textContent =
    "Total " + human(d.total_seconds) + " \u00B7 " + d.sessions + " sessions \u00B7 " + d.active_days + " active days \u00B7 avg session " +
    human(d.avg_session) + (d.best_day ? " \u00B7 best day " + d.best_day.date + " (" + human(d.best_day.seconds) + ")" : "");
  barChart("chart-node", d.daily.map((x) => ({ label: x.date.slice(5), seconds: x.seconds, title: x.date })), 3);
  $("detail").scrollIntoView();
}

// ---------- recent sessions (with delete) ----------
async function loadRecent() {
  const rows = await api("/api/stats/recent?limit=20&tz_offset=" + tz);
  const table = $("recent");
  table.innerHTML = "<tr><th>Task</th><th>Started</th><th>Duration</th><th>Mode</th><th></th></tr>";
  for (const r of rows) {
    const tr = document.createElement("tr");
    for (const text of [r.title, r.started_local, human(r.duration_seconds), r.mode]) {
      const td = document.createElement("td");
      td.textContent = text;
      tr.appendChild(td);
    }
    const td = document.createElement("td");
    const btn = document.createElement("button");
    btn.textContent = "Delete";
    btn.addEventListener("click", async () => {
      if (!confirm("Delete this session (" + human(r.duration_seconds) + ")?")) return;
      await api("/api/stats/sessions/" + r.id, "DELETE");
      await reloadAll();
    });
    const edit = document.createElement("button");
    edit.textContent = "Edit";
    edit.addEventListener("click", async () => {
      const answer = prompt("New length in minutes?", String(Math.round(r.duration_seconds / 60)));
      if (answer === null || !(Number(answer) > 0)) return;
      await api("/api/stats/sessions/" + r.id, "PATCH", { minutes: Number(answer) });
      await reloadAll();
    });
    td.append(edit, btn);
    tr.appendChild(td);
    table.appendChild(tr);
  }
  if (rows.length === 0) table.innerHTML = "<tr><td>No sessions yet.</td></tr>";
}

async function reloadAll() {
  $("detail").style.display = "none";
  await Promise.all([loadSummary(), loadBreakdown(), loadRecent()]);
}

$("recompute").addEventListener("click", async () => {
  const out = await api("/api/stats/recompute", "POST");
  $("recompute-msg").textContent = out.fixed + " task total(s) corrected.";
  await reloadAll();
});
loadRecent();

// ---------- add a session by hand ----------
async function loadManualForm() {
  const tree = await api("/api/tree");
  const select = $("manual-node");
  select.innerHTML = "";
  const walk = (nodes, depth) => {
    for (const n of nodes) {
      const opt = document.createElement("option");
      opt.value = String(n.id);
      opt.disabled = n.node_type === "folder";
      opt.textContent = "\u00A0\u00A0".repeat(depth) + (n.node_type === "folder" ? "\uD83D\uDCC1 " : "") + n.title;
      select.appendChild(opt);
      walk(n.children, depth + 1);
    }
  };
  walk(tree, 0);
  const firstUsable = [...select.options].find((o) => !o.disabled);
  if (firstUsable) select.value = firstUsable.value;
}
$("manual-day").value = today;
$("manual-add").addEventListener("click", async () => {
  if (!$("manual-node").value) { alert("Create a task first."); return; }
  await api("/api/stats/sessions", "POST", {
    node_id: Number($("manual-node").value),
    day: $("manual-day").value,
    start: $("manual-start").value,
    minutes: Number($("manual-minutes").value),
    tz_offset: tz,
  });
  await reloadAll();
});
loadManualForm();
