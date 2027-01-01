// Monthly dashboard. Called by grid.js with the data of the month being shown.
async function drawDashboard(v) {
  const t = v.totals;
  const cards = [
    ["Habits", t.habits], ["Target", t.target], ["Completions", t.actual], ["Remaining", t.remaining],
    ["Goals met", t.habits_with_goal ? t.goals_met + "/" + t.habits_with_goal : "–"],
    ["Active days", t.active_days],
  ];
  document.getElementById("month-cards").replaceChildren(...cards.map(([name, value]) => {
    const card = el("div", name, "card");
    card.prepend(el("b", value));
    return card;
  }));

  const ring = document.getElementById("ring");
  const pct = t.progress_percent;
  const circle = { cx: 60, cy: 60, r: 48, fill: "none", "stroke-width": 14, pathLength: 100 };
  ring.replaceChildren(svgEl("circle", { ...circle, stroke: "#ebedf0" }));
  if (pct) ring.append(svgEl("circle", { ...circle, stroke: "#30a14e", "stroke-dasharray": pct + " 100", transform: "rotate(-90 60 60)" }));
  ring.append(svgEl("text", { x: 60, y: 65, "text-anchor": "middle", "font-size": 16 }, pct === null ? "no goals" : pct + "%"));

  // daily line: stop at today in the current month, so future days are not drawn as zero
  const key = v.year + "-" + String(v.month).padStart(2, "0");
  const thisMonth = today.slice(0, 7);
  const count = key < thisMonth ? v.days : key === thisMonth ? Number(today.slice(8)) : 0;
  const daily = v.daily.slice(0, count);
  const svg = document.getElementById("month-daily");
  svg.replaceChildren();
  const max = Math.max(1, ...daily);
  const points = daily.map((n, i) => {
    const x = 20 + (i * 720) / (v.days - 1), y = 130 - (n / max) * 105;
    const dot = svgEl("circle", { cx: x, cy: y, r: 3, fill: "#216e39" });
    dot.append(svgEl("title", {}, "Day " + (i + 1) + ": " + n));
    svg.append(dot, svgEl("text", { x, y: y - 7, "text-anchor": "middle", "font-size": 10 }, n),
      svgEl("text", { x, y: 147, "text-anchor": "middle", "font-size": 9, fill: "#666" }, i + 1));
    return x + "," + y;
  });
  svg.append(svgEl("polyline", { points: points.join(" "), fill: "none", stroke: "#216e39", "stroke-width": 2 }));

  const behind = v.habits.filter((h) => h.behind).map((h) => h.name);
  document.getElementById("behind-list").textContent =
    behind.length ? "Behind pace: " + behind.join(", ") : "";

  const months = await api("GET", "/api/habits/history/" + v.year + "/" + v.month + "?today=" + today);
  if (document.getElementById("month-label").dataset.month !== key) return; // month changed meanwhile
  const chart = document.getElementById("month-history");
  chart.replaceChildren();
  const top = Math.max(1, ...months.map((m) => m.completions));
  months.forEach((m, i) => {
    const x = 10 + i * 62, h = (m.completions / top) * 100;
    const label = (y, text) => svgEl("text", { x: x + 22, y, "text-anchor": "middle", "font-size": 10 }, text);
    chart.append(
      svgEl("rect", { x, y: 125 - h, width: 44, height: h, fill: "#9be9a8" }),
      label(120 - h, m.completions),
      label(140, m.month),
      label(154, m.progress_percent === null ? "no goals" : m.progress_percent + "%"));
  });
}
