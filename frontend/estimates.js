// Statistics page: finished tasks, estimate against tracked time. Uses api(), human() from stats.js.
(async function () {
  const data = await api("/api/time/overview");
  const summary = document.getElementById("estimate-summary");
  const table = document.getElementById("estimates");
  if (!data.count) {
    summary.textContent = "Nothing to compare yet. Give a task an estimate, track time on it and tick it done.";
    return;
  }
  summary.textContent = "Across " + data.count + " finished task(s), the typical (median) one took " +
    data.median_ratio + " times its estimate.";
  const row = (cells, tag) => {
    const tr = table.insertRow();
    for (const text of cells) tr.appendChild(Object.assign(document.createElement(tag), { textContent: text }));
  };
  row(["Task", "Estimate", "Actual", "Difference"], "th");
  for (const item of data.items) {
    const sign = item.difference_seconds > 0 ? "+" : item.difference_seconds < 0 ? "-" : "";
    row([item.title, human(item.estimate_minutes * 60), human(item.actual_seconds),
      sign + human(Math.abs(item.difference_seconds)) + " (" + sign + Math.abs(item.percent) + "%)"], "td");
  }
})();
