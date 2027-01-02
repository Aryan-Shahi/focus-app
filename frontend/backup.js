// Settings page: download backups and CSV files, restore a backup.
(function () {
  const $ = (id) => document.getElementById(id);
  let file = null; // the checked file's text

  async function send(url, text) {
    const res = await fetch(url, { method: "POST", headers: { "Content-Type": "application/octet-stream" }, body: text });
    const body = await res.json().catch(() => ({}));
    if (!res.ok) throw new Error(typeof body.detail === "string" ? body.detail : "Request failed (" + res.status + ")");
    return body;
  }

  async function downloadBackup(prefix) {
    const res = await fetch("/api/backup");
    if (!res.ok) throw new Error("Could not create the backup.");
    const data = await res.json();
    try { data.browser = { timerSettings: JSON.parse(localStorage.getItem("timerSettings")) }; } catch (err) { /* ignore */ }
    const link = document.createElement("a");
    link.href = URL.createObjectURL(new Blob([JSON.stringify(data)], { type: "application/json" }));
    link.download = prefix + "-" + data.exported_at.slice(0, 19).replace(/[:T]/g, "-") + ".json";
    link.click();
    setTimeout(() => URL.revokeObjectURL(link.href), 10000);
  }

  function restoreTimerSettings() {
    try {
      const saved = JSON.parse(file.replace(/^\uFEFF/, "")).browser.timerSettings;
      if (saved) localStorage.setItem("timerSettings", JSON.stringify(saved));
    } catch (err) { /* none in this file */ }
  }

  const say = (text) => { $("backup-result").textContent = text; };
  const describe = (c) => c.nodes + " folders/tasks, " + c.timer_sessions + " timer sessions, " +
    c.habits + " habits, " + c.habit_logs + " habit ticks";

  function update() {
    const replace = $("restore-mode").value === "replace";
    $("confirm-box").hidden = !replace;
    $("restore").disabled = !file || (replace && $("restore-confirm").value !== "REPLACE");
  }

  $("backup-download").addEventListener("click", () => downloadBackup("focus-backup").catch((e) => say(e.message)));
  document.querySelectorAll("[data-csv]").forEach((button) => button.addEventListener("click", () => {
    location.href = "/api/backup/csv/" + button.dataset.csv + "?tz_offset=" + -new Date().getTimezoneOffset();
  }));

  $("restore-file").addEventListener("change", async () => {
    file = null;
    update();
    const chosen = $("restore-file").files[0];
    if (!chosen) return say("");
    say("Checking...");
    try {
      const text = await chosen.text();
      const counts = await send("/api/backup/check", text);
      file = text;
      say("File is valid: " + describe(counts) + ". Nothing has been changed yet.");
    } catch (err) {
      say(err.message);
    }
    update();
  });
  $("restore-mode").addEventListener("change", update);
  $("restore-confirm").addEventListener("input", update);

  $("restore").addEventListener("click", async () => {
    const mode = $("restore-mode").value;
    $("restore").disabled = true;
    try {
      if (mode === "replace") await downloadBackup("focus-before-restore"); // safety copy first
      say("Restoring...");
      const counts = await send("/api/backup/restore?mode=" + mode +
        (mode === "replace" ? "&confirm=REPLACE" : ""), file);
      if (mode === "replace") restoreTimerSettings();
      say("Restored: " + describe(counts) + ".");
      file = null;
      $("restore-file").value = "";
      $("restore-confirm").value = "";
    } catch (err) {
      say(err.message);
    }
    update();
  });
  update();
})();
