// Quick Capture dialog. Loaded by auth.js on every page with a menu.
(function () {
  const dialog = document.createElement("dialog");
  dialog.id = "capture-dialog";
  dialog.setAttribute("aria-label", "Quick capture");
  dialog.innerHTML = '<h3>Quick capture</h3>' +
    '<textarea id="capture-text" rows="3" maxlength="5000" aria-label="What is on your mind?" placeholder="What is on your mind?"></textarea>' +
    '<select id="capture-kind" aria-label="Type"><option value="note">Note</option><option value="task">Task</option>' +
    '<option value="idea">Idea</option><option value="reminder">Reminder</option>' +
    '<option value="remember">To remember</option><option value="plan">Future plan</option></select> ' +
    '<button type="button" id="capture-save">Save</button> <button type="button" id="capture-close">Close</button>' +
    '<p class="meta" id="capture-status" role="status">Enter saves, Shift+Enter adds a line.</p>';
  document.body.appendChild(dialog);
  const text = dialog.querySelector("#capture-text");
  const status = dialog.querySelector("#capture-status");
  let saving = false;

  window.openCapture = function () {
    if (dialog.open) return;
    status.textContent = "Enter saves, Shift+Enter adds a line.";
    dialog.showModal();
    text.focus();
  };

  async function save() {
    if (saving || !text.value.trim()) return;
    saving = true;
    try {
      const res = await fetch("/api/actions/capture_inbox", {
        method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ text: text.value, kind: dialog.querySelector("#capture-kind").value }),
      });
      if (!res.ok) throw new Error();
      text.value = "";
      dialog.close();
      window.dispatchEvent(new Event("inbox-changed"));
    } catch (err) {
      status.textContent = "Not saved. Your text is still here; try again.";
    } finally {
      saving = false;
    }
  }

  dialog.querySelector("#capture-save").addEventListener("click", save);
  dialog.querySelector("#capture-close").addEventListener("click", () => dialog.close());
  text.addEventListener("keydown", (e) => {
    if (e.key === "Enter" && !e.shiftKey && !e.isComposing) { e.preventDefault(); save(); }
  });
  document.addEventListener("keydown", (e) => {
    if (e.key !== "q" || e.ctrlKey || e.metaKey || e.altKey || e.repeat) return;
    if (e.target.closest("input, textarea, select, [contenteditable]") || document.querySelector("dialog[open]")) return;
    e.preventDefault();
    window.openCapture();
  });
})();
