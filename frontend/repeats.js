// Calendar page: list, create, edit, pause, end and delete repeating tasks.
(function () {
  const $ = (id) => document.getElementById("repeat-" + id);
  const DAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"];
  const pad = (n) => String(n).padStart(2, "0");
  const today = () => { const d = new Date(); return d.getFullYear() + "-" + pad(d.getMonth() + 1) + "-" + pad(d.getDate()); };
  let editing = null;

  for (const [i, name] of DAYS.entries()) {
    const label = $("weekdays").appendChild(document.createElement("span"));
    label.className = "weekday";
    const box = label.appendChild(Object.assign(document.createElement("input"), { type: "checkbox", value: i }));
    box.setAttribute("aria-label", name);
    label.append(name);
  }

  async function request(url, body) {
    const res = await fetch(url, body && {
      method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body),
    });
    const json = await res.json().catch(() => null);
    if (!res.ok) throw new Error(json && typeof json.detail === "string" ? json.detail : "Please check the values.");
    return json;
  }
  const act = (name, body) => request("/api/actions/" + name, body);

  function describe(r) {
    const every = (unit) => r.interval === 1 ? "every " + unit : "every " + r.interval + " " + unit + "s";
    let text = r.freq === "dates" ? "on " + r.dates.split(",").length + " selected date(s)"
      : r.freq === "daily" ? every("day")
      : r.freq === "weekly" ? every("week") + " on " + r.weekdays.split(",").map((d) => DAYS[d]).join(", ")
      : every("month") + " on day " + Number(r.start_date.slice(8));
    if (r.end_date) text += ", until " + r.end_date;
    if (r.paused) text += " (paused)";
    return text;
  }

  async function changed() {
    await load();
    window.dispatchEvent(new Event("repeats-changed"));
  }

  async function load() {
    const series = await request("/api/recurrences");
    const list = $("list");
    list.textContent = "";
    for (const r of series) {
      const row = list.appendChild(document.createElement("div"));
      row.className = "inbox-item";
      const add = (tag, text, className) => {
        const el = row.appendChild(document.createElement(tag));
        el.textContent = text;
        if (className) el.className = className;
        return el;
      };
      add("b", r.title);
      add("div", describe(r), "meta");
      if (r.recent.length) {
        add("div", "Recent: " + r.recent.map((o) => o.day.slice(5) + (o.status === "created" ? "" : " " + o.status)).join(", "), "meta");
      }
      const button = (label, action) => add("button", label).addEventListener("click", () => action().catch((e) => alert(e.message)));
      const update = (values) => act("update_recurring_task", { recurrence_id: r.id, today: today(), ...values }).then(changed);
      button("Edit future", () => open(r));
      button(r.paused ? "Resume" : "Pause", () => update({ paused: !r.paused }));
      button("End", async () => { if (confirm("Stop repeating after today?")) await update({ end_date: today() }); });
      button("Delete", async () => {
        if (!confirm("Delete this repeating task? Tasks already created stay.")) return;
        await act("delete_recurring_task?confirm=true", { recurrence_id: r.id });
        await changed();
      });
    }
  }

  function showFields() {
    const freq = $("freq").value;
    $("weekdays").hidden = freq !== "weekly";
    $("dates-row").hidden = freq !== "dates";
    $("interval-row").hidden = $("end-row").hidden = freq === "dates";
    $("start-row").hidden = freq === "dates" || Boolean(editing);
  }

  async function open(r) {
    editing = r;
    const folders = $("folder");
    folders.length = 0;
    folders.add(new Option("Top level", ""));
    (function walk(nodes, prefix) {
      for (const node of nodes) {
        if (node.node_type === "task") continue;
        folders.add(new Option(prefix + node.title, node.id));
        walk(node.children, prefix + node.title + " / ");
      }
    })(await request("/api/tree"), "");
    $("heading").textContent = r ? "Edit future days" : "New repeating task";
    $("title").value = r ? r.title : "";
    folders.value = (r && r.parent_id) || "";
    $("freq").value = r ? r.freq : "daily";
    $("interval").value = r ? r.interval : 1;
    for (const box of $("weekdays").querySelectorAll("input")) box.checked = Boolean(r) && r.weekdays.split(",").includes(box.value);
    $("dates").value = r ? r.dates.split(",").join(", ") : "";
    $("start").value = r ? r.start_date : today();
    $("end").value = (r && r.end_date) || "";
    $("time").value = (r && r.due_time) || "";
    $("estimate").value = (r && r.estimate_minutes) || "";
    $("priority").value = r ? r.priority : 0;
    $("missed").value = r && r.keep_missed ? "1" : "";
    $("error").textContent = "";
    showFields();
    $("dialog").showModal();
  }

  $("freq").addEventListener("change", showFields);
  $("add").addEventListener("click", () => open(null).catch((e) => alert(e.message)));
  $("cancel").addEventListener("click", () => $("dialog").close());
  $("save").addEventListener("click", async () => {
    const button = $("save");
    button.disabled = true;
    const freq = $("freq").value;
    const body = {
      title: $("title").value.trim(),
      parent_id: Number($("folder").value) || null,
      freq,
      interval: Number($("interval").value) || 1,
      weekdays: [...$("weekdays").querySelectorAll("input:checked")].map((b) => Number(b.value)),
      dates: freq === "dates" ? $("dates").value.split(/[\s,]+/).filter(Boolean) : [],
      end_date: freq === "dates" ? null : $("end").value || null,
      due_time: $("time").value || null,
      estimate_minutes: Number($("estimate").value) || null,
      priority: Number($("priority").value),
      keep_missed: Boolean($("missed").value),
      today: today(),
    };
    try {
      if (editing) await act("update_recurring_task", { recurrence_id: editing.id, ...body });
      else await act("create_recurring_task", { ...body, start_date: $("start").value || today() });
      $("dialog").close();
      await changed();
    } catch (err) {
      $("error").textContent = err.message;
    }
    button.disabled = false;
  });
  Promise.resolve(window.repeatsSynced).then(load);
})();
