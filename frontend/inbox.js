// Inbox page. Every change is an action (see app/actions/inbox.py).
(function () {
  const $ = (id) => document.getElementById(id);
  const KINDS = { note: "Note", task: "Task", idea: "Idea", reminder: "Reminder", remember: "To remember", plan: "Future plan" };
  let organizing = null;

  async function request(url, body) {
    const res = await fetch(url, body && {
      method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body),
    });
    const data = await res.json();
    if (!res.ok) throw new Error(typeof data.detail === "string" ? data.detail : "Please check the values.");
    return data;
  }
  const act = (name, body) => request("/api/actions/" + name, body);

  function make(tag, text, parent, className) {
    const el = parent.appendChild(document.createElement(tag));
    if (text) el.textContent = text;
    if (className) el.className = className;
    return el;
  }

  function button(label, parent, action) {
    const el = make("button", label, parent);
    el.addEventListener("click", async () => {
      el.disabled = true;
      try { await action(); } catch (err) { alert(err.message); }
      el.disabled = false;
    });
  }

  async function load() {
    const status = $("inbox-status").value;
    const items = await request("/api/inbox?status=" + status);
    const list = $("inbox-list");
    list.textContent = "";
    if (!items.length) make("p", "Nothing here.", list, "meta");
    for (const item of items) {
      const box = make("div", "", list, "inbox-item");
      make("p", item.text, box, "inbox-text");
      const select = make("select", "", box);
      select.setAttribute("aria-label", "Type");
      for (const [value, name] of Object.entries(KINDS)) select.add(new Option(name, value, false, value === item.kind));
      select.addEventListener("change", () => act("update_inbox", { item_id: item.id, kind: select.value })
        .catch((err) => alert(err.message)));
      if (status !== "converted") {
        button("Make task", box, () => openOrganize(item));
        button(status === "open" ? "Archive" : "Reopen", box, async () => {
          await act("update_inbox", { item_id: item.id, status: status === "open" ? "archived" : "open" });
          await load();
        });
      }
      button("Delete", box, async () => {
        if (!confirm("Delete this inbox item?")) return;
        await act("delete_inbox?confirm=true", { item_id: item.id });
        await load();
      });
    }
  }

  async function openOrganize(item) {
    const tree = await request("/api/tree");
    const folders = $("organize-folder");
    folders.length = 0;
    folders.add(new Option("Top level", ""));
    (function walk(nodes, prefix) {
      for (const node of nodes) {
        if (node.node_type === "task") continue;
        folders.add(new Option(prefix + node.title, node.id));
        walk(node.children, prefix + node.title + " / ");
      }
    })(tree, "");
    organizing = item;
    $("organize-title").value = item.text.split("\n")[0].trim().slice(0, 200);
    for (const name of ["date", "time", "estimate"]) $("organize-" + name).value = "";
    $("organize-priority").value = "0";
    $("organize-error").textContent = "";
    $("organize-dialog").showModal();
  }

  $("organize-cancel").addEventListener("click", () => $("organize-dialog").close());
  $("organize-save").addEventListener("click", async () => {
    const save = $("organize-save");
    save.disabled = true;
    try {
      await act("organize_inbox", {
        item_id: organizing.id,
        title: $("organize-title").value.trim() || null,
        parent_id: Number($("organize-folder").value) || null,
        due_date: $("organize-date").value || null,
        due_time: $("organize-time").value || null,
        priority: Number($("organize-priority").value),
        estimate_minutes: Number($("organize-estimate").value) || null,
      });
      $("organize-dialog").close();
      await load();
    } catch (err) {
      $("organize-error").textContent = err.message;
    }
    save.disabled = false;
  });
  $("inbox-status").addEventListener("change", load);
  window.addEventListener("inbox-changed", load);
  load();
})();
