// ---------- helpers ----------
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

function fmt(d) { // local date -> "YYYY-MM-DD"
  return d.getFullYear() + "-" + String(d.getMonth() + 1).padStart(2, "0") + "-" +
    String(d.getDate()).padStart(2, "0");
}
function parseDate(s) {
  const [y, m, d] = s.split("-").map(Number);
  return new Date(y, m - 1, d);
}
function svgEl(name, attrs, text) {
  const el = document.createElementNS("http://www.w3.org/2000/svg", name);
  for (const k in attrs) el.setAttribute(k, attrs[k]);
  if (text !== undefined) el.textContent = text;
  return el;
}

// ---------- state ----------
let today = fmt(new Date()); // the browser decides what "today" is
let selected = today;
let data = null;

// ---------- saving ticks ----------
let pendingSaves = 0;
let reloadTimer = null;
const saveQueue = new Map(); // one queue per habit and day keeps quick on/off clicks in order

async function saveLog(habitId, date, done) {
  pendingSaves++;
  clearTimeout(reloadTimer);
  if (data) { // remember the tick straight away
    data.logs = data.logs.filter(l => !(l.habit_id === habitId && l.date === date));
    if (done) data.logs.push({ habit_id: habitId, date });
  }
  const key = habitId + "/" + date;
  const request = (saveQueue.get(key) || Promise.resolve())
    .catch(() => {})
    .then(() => api("PUT", "/api/habits/" + habitId + "/logs/" + date, { done }));
  saveQueue.set(key, request);
  try {
    await request;
  } finally {
    pendingSaves--;
    // one reload after the last save; it also undoes a tick that failed to save
    if (!pendingSaves) reloadTimer = setTimeout(load, 500);
  }
}

window.addEventListener("beforeunload", (e) => {
  if (pendingSaves) e.preventDefault();
});

let loadRequest = 0;
async function load() {
  const request = ++loadRequest;
  const fresh = await api("GET", "/api/habits/overview?days=182&end=" + today);
  if (request !== loadRequest || pendingSaves) return; // outdated: a newer reload follows
  data = fresh;
  const dayInput = document.getElementById("day");
  dayInput.min = data.start;
  dayInput.max = data.end;
  dayInput.value = selected;
  drawChecklist();
  drawStats();
  drawChart();
  drawHeatmap();
  await loadGrid(); // monthly grid (grid.js)
}

// ---------- checklist ----------
function drawChecklist() {
  const ul = document.getElementById("checklist");
  ul.innerHTML = "";
  drawArchived();
  if (data.habits.length === 0) {
    ul.textContent = "No habits yet. Add one above.";
    return;
  }
  const doneIds = new Set(data.logs.filter(l => l.date === selected).map(l => l.habit_id));
  for (const habit of data.habits) {
    const li = document.createElement("li");
    const box = document.createElement("input");
    box.type = "checkbox";
    box.checked = doneIds.has(habit.id);
    box.setAttribute("aria-label", "Done: " + habit.name);
    box.addEventListener("change", async () => {
      label.className = box.checked ? "done" : "";
      await saveLog(habit.id, selected, box.checked);
    });
    const label = document.createElement("span");
    label.textContent = " " + habit.name;
    if (box.checked) label.className = "done";
    li.append(box, label);

    const rename = document.createElement("button");
    rename.textContent = "Rename";
    rename.addEventListener("click", async () => {
      const name = (prompt("New name?", habit.name) || "").trim();
      if (!name) return;
      await api("PATCH", "/api/habits/" + habit.id, { name });
      await load();
    });
    const del = document.createElement("button");
    del.textContent = "Delete";
    del.addEventListener("click", async () => {
      if (!confirm("Delete this habit and all its history?")) return;
      await api("DELETE", "/api/habits/" + habit.id);
      await load();
    });
    const act = async (method, path, body) => {
      await api(method, "/api/habits/" + habit.id + path, body);
      await load();
    };
    const button = (text, onClick) => {
      const b = document.createElement("button");
      b.textContent = text;
      b.addEventListener("click", onClick);
      return b;
    };
    const category = document.createElement("select");
    category.setAttribute("aria-label", "Category for " + habit.name);
    for (const value of new Set(["", "Morning", "Afternoon", "Evening", habit.category])) {
      category.add(new Option(value || "No category", value, false, value === habit.category));
    }
    category.addEventListener("change", () => act("PATCH", "/settings", { category: category.value }));

    const more = document.createElement("details");
    more.className = "more";
    const summary = document.createElement("summary");
    summary.textContent = "More";
    summary.setAttribute("aria-label", "More actions for " + habit.name);
    more.append(summary, category,
      button("Up", () => act("POST", "/reorder", { direction: "up" })),
      button("Down", () => act("POST", "/reorder", { direction: "down" })),
      rename,
      button("Archive", () => act("PATCH", "/settings", { archived: true })),
      del);
    li.append(more);
    ul.appendChild(li);
  }
}

function drawArchived() {
  const list = data.archived || [];
  document.getElementById("archived-box").hidden = list.length === 0;
  document.getElementById("archived").replaceChildren(...list.map((habit) => {
    const li = document.createElement("li");
    const restore = document.createElement("button");
    restore.textContent = "Restore";
    restore.addEventListener("click", async () => {
      await api("PATCH", "/api/habits/" + habit.id + "/settings", { archived: false });
      await load();
    });
    li.append(habit.name + " ", restore);
    return li;
  }));
}

// ---------- stats ----------
function drawStats() {
  const s = data.stats;
  const items = [
    ["Current streak", s.current_streak + " days"],
    ["Longest streak", s.longest_streak + " days"],
    ["Total completions", s.total_completions],
    ["Active days", s.active_days],
    ["Average per day", s.average_per_day],
  ];
  const p = document.getElementById("stats");
  p.innerHTML = "";
  for (const [name, value] of items) {
    const span = document.createElement("span");
    const b = document.createElement("b");
    b.textContent = value;
    span.append(b, document.createElement("br"), name);
    p.appendChild(span);
  }
}

// ---------- line/bar graph: habits completed per day ----------
function drawChart() {
  const svg = document.getElementById("chart");
  svg.innerHTML = "";
  const points = data.daily.slice(-30);
  const maxY = Math.max(data.habits.length, 1, ...points.map((p) => p.count));
  const left = 30, right = 750, top = 10, bottom = 170;
  const step = (right - left) / points.length;

  // horizontal grid lines with labels
  for (let v = 0; v <= maxY; v++) {
    if (maxY > 6 && v % 2 === 1) continue;
    const y = bottom - (v / maxY) * (bottom - top);
    svg.appendChild(svgEl("line", { x1: left, x2: right, y1: y, y2: y, stroke: "#ddd" }));
    svg.appendChild(svgEl("text", { x: left - 6, y: y + 4, "text-anchor": "end", "font-size": 11, fill: "#666" }, v));
  }
  const line = [];
  points.forEach((p, i) => {
    const x = left + step * i + step / 2;
    const y = bottom - (p.count / maxY) * (bottom - top);
    line.push(x + "," + y);
    svg.appendChild(svgEl("rect", {
      x: x - step * 0.3, y, width: step * 0.6, height: bottom - y, fill: "#9be9a8",
    })).appendChild(svgEl("title", {}, p.date + ": " + p.count));
    if (i % 5 === 0 || i === points.length - 1) {
      svg.appendChild(svgEl("text", {
        x, y: bottom + 16, "text-anchor": "middle", "font-size": 10, fill: "#666",
      }, p.date.slice(5)));
    }
  });
  svg.appendChild(svgEl("polyline", { points: line.join(" "), fill: "none", stroke: "#216e39", "stroke-width": 2 }));
}

// ---------- GitHub-style heatmap ----------
function drawHeatmap() {
  const box = document.getElementById("heatmap");
  box.innerHTML = "";
  const total = Math.max(data.habits.length, 1);
  const byDate = {};
  for (const d of data.daily) byDate[d.date] = d.count;

  const first = parseDate(data.start);
  const last = parseDate(data.end);
  const cursor = new Date(first);
  cursor.setDate(cursor.getDate() - cursor.getDay()); // back to Sunday

  while (cursor <= last) {
    const key = fmt(cursor);
    const cell = document.createElement("div");
    cell.className = "cell";
    if (cursor < first) {
      cell.className += " hidden";
    } else {
      const count = byDate[key] || 0;
      const ratio = count / total;
      const level = count === 0 ? 0 : ratio <= 0.25 ? 1 : ratio <= 0.5 ? 2 : ratio <= 0.75 ? 3 : 4;
      if (level > 0) cell.className += " l" + level;
      cell.title = key + ": " + count + " habit" + (count === 1 ? "" : "s");
    }
    box.appendChild(cell);
    cursor.setDate(cursor.getDate() + 1);
  }
}

// ---------- events ----------
document.getElementById("add-habit").addEventListener("click", async () => {
  const input = document.getElementById("new-habit");
  const name = input.value.trim();
  if (!name) return;
  await api("POST", "/api/habits", { name });
  input.value = "";
  await load();
});
document.getElementById("day").addEventListener("change", (e) => {
  if (!e.target.value) return;
  selected = e.target.value;
  drawChecklist();
});

// If the page stays open past midnight, move on to the new day.
setInterval(() => {
  const now = fmt(new Date());
  if (now === today) return;
  if (selected === today) selected = now;
  today = now;
  load();
}, 60000);

load();
