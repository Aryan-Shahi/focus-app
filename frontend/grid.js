// Monthly habit grid. Uses api(), today, load() and fmt() from habits.js.
let gridMonth = null; // "YYYY-MM"; null follows the current month
let gridRequest = 0;

const shownMonth = () => (gridMonth || today.slice(0, 7)).split("-").map(Number);
const monthUrl = (y, m) => "/api/habits/month/" + y + "/" + m + "?today=" + today;

function el(tag, text, cls) {
  const e = document.createElement(tag);
  if (text !== undefined) e.textContent = text;
  if (cls) e.className = cls;
  return e;
}

async function loadGrid() {
  const request = ++gridRequest;
  const [y, m] = shownMonth();
  const view = await api("GET", monthUrl(y, m));
  if (request === gridRequest) drawGrid(view); // ignore late answers for an old month
}

function drawGrid(v) {
  const key = v.year + "-" + String(v.month).padStart(2, "0");
  document.getElementById("month-label").textContent =
    new Date(v.year, v.month - 1, 1).toLocaleDateString("en", { month: "long", year: "numeric" });

  document.getElementById("month-label").dataset.month = key;
  const t = v.totals;
  document.getElementById("month-summary").textContent =
    t.habits + " habits · " + t.actual + " completions · " + t.active_days + " active days" +
    (t.habits_with_goal
      ? " · goals: " + t.progress_percent + "% (" + t.goals_met + "/" + t.habits_with_goal +
        " met, target " + t.target + ", " + t.remaining + " remaining)"
      : " · no goals set for this month");

  const table = el("table");
  const head = table.createTHead().insertRow();
  head.append(el("th", "Habit", "name"), el("th", "Goal"));
  for (let d = 1; d <= v.days; d++) {
    const th = el("th", d);
    th.append(el("br"), "MTWTFSS"[(v.first_weekday + d - 1) % 7]);
    if (key + "-" + String(d).padStart(2, "0") === today) th.className = "now";
    if ((v.first_weekday + d - 1) % 7 === 5) th.classList.add("sat");
    head.append(th);
  }
  for (const title of ["Progress", "Done", "Left", "Streak", "Best"]) head.append(el("th", title));

  const body = table.createTBody();
  for (const h of v.habits) {
    const row = body.insertRow();
    if (h.behind) row.className = "behind";
    row.append(el("td", h.name + (h.category ? " · " + h.category : "") + (h.archived ? " (archived)" : ""), "name"));

    const goal = el("input");
    Object.assign(goal, { type: "number", min: 1, max: v.days, value: h.goal ?? "", placeholder: "–" });
    goal.setAttribute("aria-label", "Goal for " + h.name);
    goal.addEventListener("change", () => saveAndReload(
      "/api/habits/" + h.id + "/goals/" + v.year + "/" + v.month,
      { target: goal.value === "" ? null : Number(goal.value) }));
    row.insertCell().append(goal);

    const done = new Set(h.done_days);
    for (let d = 1; d <= v.days; d++) {
      const date = key + "-" + String(d).padStart(2, "0");
      const box = el("input");
      box.type = "checkbox";
      box.checked = done.has(d);
      box.disabled = date > today && !box.checked;
      box.setAttribute("aria-label", h.name + " " + date);
      box.addEventListener("change", () =>
        saveAndReload("/api/habits/" + h.id + "/logs/" + date, { done: box.checked }));
      const tick = row.insertCell();
      if ((v.first_weekday + d - 1) % 7 === 5) tick.className = "sat";
      tick.append(box);
    }

    const cell = row.insertCell();
    if (h.percent === null) {
      cell.textContent = "no goal";
    } else {
      const bar = el("progress");
      bar.max = 100;
      bar.value = h.percent;
      cell.append(bar, " " + h.percent + "%" + (h.behind ? " behind" : ""));
    }
    for (const value of [h.goal === null ? h.actual : h.actual + "/" + h.goal,
                         h.remaining ?? "–", h.current_streak, h.longest_streak]) {
      row.append(el("td", value));
    }
  }

  const wrap = document.getElementById("grid");
  const { scrollLeft, scrollTop } = wrap;
  wrap.replaceChildren(v.habits.length ? table : el("p", "No habits yet. Add one above."));
  Object.assign(wrap, { scrollLeft, scrollTop });
  drawDashboard(v);
}

async function saveAndReload(url, body) {
  try {
    await api("PUT", url, body);
  } finally {
    await load(); // also refreshes the checklist, charts and heatmap
  }
}

function shiftMonth(step) {
  const [y, m] = shownMonth();
  const next = fmt(new Date(y, m - 1 + step, 1)).slice(0, 7);
  if (next < "1970-01") return;
  gridMonth = next === today.slice(0, 7) ? null : next;
  loadGrid();
}

// Fills only EMPTY goals from the month before, and only when you press the button.
async function copyGoals() {
  const [y, m] = shownMonth();
  const before = new Date(y, m - 2, 1);
  const [now, old] = await Promise.all([
    api("GET", monthUrl(y, m)),
    api("GET", monthUrl(before.getFullYear(), before.getMonth() + 1)),
  ]);
  const previous = new Map(old.habits.map((h) => [h.id, h.goal]));
  const todo = now.habits.filter((h) => h.goal === null && !h.archived && previous.get(h.id));
  if (!todo.length) return alert("No goals to copy from the previous month.");
  if (!confirm("Copy " + todo.length + " goal(s) from the previous month?")) return;
  for (const h of todo) {
    await api("PUT", "/api/habits/" + h.id + "/goals/" + y + "/" + m,
      { target: Math.min(previous.get(h.id), now.days) });
  }
  await loadGrid();
}

document.getElementById("month-prev").addEventListener("click", () => shiftMonth(-1));
document.getElementById("month-next").addEventListener("click", () => shiftMonth(1));
document.getElementById("copy-goals").addEventListener("click", copyGoals);
