// Deadline, priority, estimate and notes for one task: row labels and the edit dialog.
// Loaded before app.js; uses its api() and renderTree().
const PRIORITY_NAMES = ["", "Low", "Medium", "High"];
let detailsNode = null;

function isOverdue(node) {
  if (!node.due_date || node.is_done) return false;
  // "YYYY-MM-DDTHH:MM" without a zone is read as local time; no time means end of day.
  return Date.now() > Date.parse(node.due_date + "T" + (node.due_time || "23:59") + ":59");
}

function formatMinutes(minutes) {
  const h = Math.floor(minutes / 60), m = minutes % 60;
  return (h ? h + "h" : "") + (h && m ? " " : "") + (m ? m + "m" : "");
}

function taskBadges(node) {
  const badges = [];
  const add = (text, kind) => {
    const span = document.createElement("span");
    span.className = "badge" + (kind ? " " + kind : "");
    span.textContent = text;
    badges.push(span);
  };
  if (node.due_date) {
    const day = new Date(node.due_date + "T00:00");
    const options = { day: "numeric", month: "short" };
    if (day.getFullYear() !== new Date().getFullYear()) options.year = "numeric";
    const late = isOverdue(node);
    add((late ? "Overdue " : "Due ") + day.toLocaleDateString(undefined, options) +
        (node.due_time ? " " + node.due_time : ""), late ? "overdue" : "");
  }
  if (node.priority) add(PRIORITY_NAMES[node.priority] + " priority", node.priority === 3 ? "high" : "");
  if (node.estimate_minutes) add("Est. " + formatMinutes(node.estimate_minutes));
  // node.total_seconds includes everything inside, which is what an estimate covers
  if (node.estimate_minutes && node.total_seconds) {
    const diff = Math.round(node.total_seconds / 60) - node.estimate_minutes;
    const percent = " (" + Math.round(100 * Math.abs(diff) / node.estimate_minutes) + "%)";
    if (diff > 0) add(formatMinutes(diff) + " over" + percent, "high");
    else if (diff < 0 && node.is_done) add(formatMinutes(-diff) + " under" + percent);
  }
  if (node.notes) add("Notes");
  return badges;
}

const field = (name) => document.getElementById("details-" + name);
const showDetailsError = (text) => { field("error").textContent = text; };

function openDetails(node) {
  detailsNode = node;
  field("heading").textContent = node.title;
  field("date").value = node.due_date || "";
  field("time").value = node.due_time || "";
  field("priority").value = String(node.priority || 0);
  field("estimate").value = node.estimate_minutes || "";
  field("notes").value = node.notes || "";
  showDetailsError("");
  field("dialog").showModal();
  showTimeReport(node);
}

const shortTime = (seconds) => seconds < 60 ? Math.round(seconds) + "s" : formatMinutes(Math.round(seconds / 60));

async function showTimeReport(node) {
  const box = field("report");
  box.textContent = "Loading time history...";
  let report;
  try {
    report = await api("GET", "/api/time/tasks/" + node.id + "?tz_offset=" + -new Date().getTimezoneOffset());
  } catch (err) {
    box.textContent = "Time history is unavailable.";
    return;
  }
  if (detailsNode !== node) return; // another task was opened meanwhile
  box.textContent = "";
  const line = (text) => box.appendChild(Object.assign(document.createElement("p"), { textContent: text }));

  line("Tracked: " + shortTime(report.actual_seconds) + " in " + report.session_count + " session(s)" +
       (report.running_seconds ? ", plus " + shortTime(report.running_seconds) + " running now" : ""));
  if (report.state) {
    const words = { over: "over the estimate", under: "under the estimate", exact: "exactly as estimated",
                    in_progress: "still left of the estimate (not finished)" };
    const amount = report.state === "exact" ? "" :
      shortTime(Math.abs(report.difference_seconds)) + " (" + Math.abs(report.percent) + "%) ";
    line(amount + words[report.state]);
  }
  if (report.history.length) {
    line("By day: " + report.history.map((d) => d.date.slice(5) + " " + shortTime(d.seconds)).join(", "));
  }
  const similar = report.similar;
  if (similar.count) {
    line("Average of " + similar.count + " finished task(s) with " + (similar.basis === "same folder" ? "the same folder" : "similar titles") +
         ": " + shortTime(similar.average_seconds) + " (" + similar.examples.map((e) => e.title).join(", ") + ")");
    const use = Object.assign(document.createElement("button"), { type: "button", textContent: "Use as estimate" });
    use.addEventListener("click", () => {
      field("estimate").value = Math.max(1, Math.round(similar.average_seconds / 60));
    });
    box.appendChild(use);
  }
}

field("cancel").addEventListener("click", () => field("dialog").close());
field("save").addEventListener("click", async () => {
  const date = field("date").value, time = field("time").value;
  if (time && !date) return showDetailsError("A deadline time needs a deadline date.");
  if (!field("estimate").checkValidity()) return showDetailsError("The estimate must be a whole number of minutes, 1 to 100000.");
  const estimate = field("estimate").value;
  const button = field("save");
  button.disabled = true; // one save per click
  try {
    await api("POST", "/api/actions/update_task", {
      task_id: detailsNode.id,
      due_date: date || null,
      due_time: time || null,
      priority: Number(field("priority").value),
      estimate_minutes: estimate ? Number(estimate) : null,
      notes: field("notes").value,
    });
    field("dialog").close();
    await renderTree();
  } catch (err) {
    showDetailsError("Could not save. Check the values and your connection.");
  } finally {
    button.disabled = false;
  }
});
