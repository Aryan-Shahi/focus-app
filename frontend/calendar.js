// Day, week and month calendar. Changes are actions (app/actions/schedule.py); deadlines are only shown.
(function () {
  const $ = (id) => document.getElementById(id);
  const pad = (n) => String(n).padStart(2, "0");
  const iso = (d) => d.getFullYear() + "-" + pad(d.getMonth() + 1) + "-" + pad(d.getDate());
  const parse = (s) => new Date(s + "T00:00");
  const addDays = (d, n) => new Date(d.getFullYear(), d.getMonth(), d.getDate() + n);
  const toMinutes = (t) => Number(t.slice(0, 2)) * 60 + Number(t.slice(3));
  const toTime = (m) => pad(Math.floor(m / 60)) + ":" + pad(m % 60);

  let selected = new Date(), data = null, editing = null, latest = 0;

  async function request(url, body) {
    const res = await fetch(url, body && {
      method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body),
    });
    const json = await res.json();
    if (!res.ok) throw new Error(typeof json.detail === "string" ? json.detail : "Please check the values.");
    return json;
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
  function doneBox(task, parent) {
    const box = make("input", "", parent);
    box.type = "checkbox";
    box.checked = task.is_done;
    box.setAttribute("aria-label", "Done: " + task.title);
    box.addEventListener("change", async () => {
      try { await act("complete_task", { task_id: task.node_id, done: box.checked }); } catch (err) { alert(err.message); }
      await load();
    });
  }

  const mondayOf = (d) => addDays(d, -((d.getDay() + 6) % 7));

  function range() {
    const view = $("cal-view").value;
    if (view === "day") return [selected, selected];
    if (view === "week") return [mondayOf(selected), addDays(mondayOf(selected), 6)];
    // month: whole weeks, from the week of the 1st to the week of the last day
    const first = new Date(selected.getFullYear(), selected.getMonth(), 1);
    const last = new Date(selected.getFullYear(), selected.getMonth() + 1, 0);
    return [mondayOf(first), addDays(mondayOf(last), 6)];
  }

  // ---------- drag and drop (mouse; on touch screens use Edit) ----------
  let dragging = null; // { block } or { task }. Deadlines are never draggable.

  function draggable(el, what) {
    el.draggable = true;
    el.addEventListener("dragstart", (e) => {
      dragging = what;
      e.dataTransfer.setData("text/plain", ""); // Firefox needs some data to start a drag
    });
    el.addEventListener("dragend", () => { dragging = null; });
  }

  function dropTarget(el, key) {
    el.addEventListener("dragover", (e) => { if (dragging) { e.preventDefault(); el.classList.add("drop"); } });
    el.addEventListener("dragleave", () => el.classList.remove("drop"));
    el.addEventListener("drop", async (e) => {
      e.preventDefault();
      el.classList.remove("drop");
      const what = dragging;
      dragging = null;
      if (!what) return;
      try {
        if (what.task) return await open(null, what.task, key); // choose the times
        if (what.block.day === key) return;
        await act("update_block", { block_id: what.block.id, day: key }); // times stay
        const [entry] = await request("/api/actions/history?limit=1");
        await load();
        offerUndo(entry.id, "Moved to " + parse(key).toLocaleDateString(undefined, { day: "numeric", month: "short" }) + ".");
      } catch (err) {
        alert(err.message);
      }
    });
  }

  function offerNote(text) {
    $("cal-moved").querySelector("span").textContent = text;
    $("cal-moved").querySelector("button").hidden = true;
    $("cal-moved").hidden = false;
  }

  let undoId = null;
  function offerUndo(id, text) {
    undoId = id;
    $("cal-moved").querySelector("button").hidden = false;
    $("cal-moved").querySelector("span").textContent = text;
    $("cal-moved").hidden = false;
  }

  function drawMonth(start, end) {
    const list = $("cal-days");
    for (const name of ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]) make("div", name, list, "cal-weekday");
    for (let day = start; day <= end; day = addDays(day, 1)) {
      const date = day, key = iso(date);
      const cell = make("div", "", list, "cal-cell" + (key === iso(new Date()) ? " today" : "") +
        (date.getMonth() !== selected.getMonth() ? " other" : ""));
      dropTarget(cell, key);
      const number = make("button", String(date.getDate()), cell, "cal-number");
      const deadlines = data.deadlines.filter((d) => d.due_date === key);
      const blocks = data.blocks.filter((b) => b.day === key);
      const repeats = data.repeats.filter((r) => r.day === key);
      number.setAttribute("aria-label", date.toDateString() + ": " + deadlines.length + " deadlines, " +
        blocks.length + " planned. Open day.");
      cell.addEventListener("click", () => { selected = date; $("cal-view").value = "day"; load(); });

      const entries = [
        ...repeats.map((r) => ({ text: "Repeats: " + r.title, kind: "break" })),
        ...deadlines.map((d) => ({ text: "Due: " + d.title, kind: "due", done: d.is_done })),
        ...blocks.map((b) => ({ text: b.start_time + " " + (b.task ? b.task.title : b.title), kind: b.kind,
          done: b.task && b.task.is_done, block: b })),
      ];
      for (const entry of entries.slice(0, 3)) {
        const chip = make("div", (entry.done ? "\u2713 " : "") + entry.text, cell,
          "cal-chip " + entry.kind + (entry.done ? " done" : ""));
        if (entry.block) draggable(chip, { block: entry.block });
      }
      if (entries.length > 3) make("div", "+" + (entries.length - 3) + " more", cell, "meta");
      if (entries.length) make("span", String(entries.length), cell, "cal-count"); // phones show this
    }
  }

  async function load() {
    const ticket = ++latest;
    const [start, end] = range();
    $("cal-date").value = iso(selected);
    const result = await request("/api/calendar?start=" + iso(start) + "&end=" + iso(end) + "&today=" + iso(new Date()));
    if (ticket !== latest) return; // a newer date was chosen meanwhile
    data = result;
    draw(start, end);
  }

  function draw(start, end) {
    const list = $("cal-days");
    list.textContent = "";
    list.className = $("cal-view").value;
    if (list.className === "month") drawMonth(start, end);
    else for (let day = start; day <= end; day = addDays(day, 1)) {
      const key = iso(day);
      const box = make("section", "", list, "cal-day" + (key === iso(new Date()) ? " today" : ""));
      dropTarget(box, key);
      make("h3", day.toLocaleDateString(undefined, { weekday: "short", day: "numeric", month: "short" }), box);

      for (const task of data.deadlines.filter((d) => d.due_date === key)) {
        const row = make("div", "", box, "cal-deadline");
        doneBox(task, row);
        make("span", "Deadline" + (task.due_time ? " " + task.due_time : "") + ": " + task.title, row,
          task.is_done ? "done" : "");
      }

      for (const repeat of data.repeats.filter((r) => r.day === key)) {
        const row = make("div", "", box, "cal-repeat");
        make("span", "Repeats: " + repeat.title + (repeat.due_time ? " " + repeat.due_time : ""), row);
        const one = { recurrence_id: repeat.recurrence_id, day: key };
        button("Edit this day", row, async () => {
          const task = await act("add_occurrence", one);
          await load();
          offerNote("Created \"" + task.title + "\" for this day. Edit it on Tasks (More > Details).");
        });
        button("Skip", row, async () => { await act("skip_occurrence", one); await load(); });
      }

      const blocks = data.blocks.filter((b) => b.day === key);
      for (const block of blocks) {
        const row = make("div", "", box, "cal-block " + block.kind);
        draggable(row, { block });
        const clash = blocks.some((o) => o !== block && o.start_time < block.end_time && block.start_time < o.end_time);
        make("b", block.start_time + " - " + block.end_time + (clash ? " (overlaps)" : ""), row);
        const task = block.task;
        if (task && !task.is_done && key < iso(new Date())) make("div", "Not finished", row, "warn");
        const line = make("div", "", row);
        if (task) doneBox(task, line);
        make("span", task ? task.title : block.title, line, task && task.is_done ? "done" : "");
        if (task && task.folder) make("div", task.folder, row, "meta");
        if (task && !task.is_done) {
          button("Start", row, async () => {
            let mode = "stopwatch";
            try { mode = JSON.parse(localStorage.getItem("timerSettings")).mode || mode; } catch (err) { /* default */ }
            await request("/api/timers/start", { node_id: task.node_id, mode });
            location.href = "/"; // the Tasks page runs the timer
          });
        }
        button("Edit", row, () => open(block));
        button("Remove", row, async () => {
          await act("unschedule", { block_id: block.id });
          await load();
        });
      }
      if (!blocks.length) make("p", "Nothing planned.", box, "meta");
      button("+ Add", box, () => open(null, null, key));
    }

    const rest = $("cal-unscheduled");
    rest.textContent = "";
    if (!data.unscheduled.length) make("p", "Every open task is planned.", rest, "meta");
    for (const task of data.unscheduled) {
      const row = make("div", "", rest, "cal-open");
      make("span", task.title + (task.folder ? " (" + task.folder + ")" : "") +
        (task.due_date ? " - due " + task.due_date : ""), row);
      button("Plan", row, () => open(null, task));
      draggable(row, { task });
    }
  }

  async function open(block, task, day) {
    const tree = await request("/api/tree");
    const select = $("block-node");
    select.length = 0;
    select.add(new Option("No task", ""));
    const estimates = {};
    (function walk(nodes, prefix) {
      for (const node of nodes) {
        const chosen = block && block.node_id === node.id;
        if (node.node_type !== "folder" && (!node.is_done || chosen)) {
          select.add(new Option(prefix + node.title, node.id));
          estimates[node.id] = node.estimate_minutes;
        }
        walk(node.children, prefix + node.title + " / ");
      }
    })(tree, "");

    editing = block;
    const date = block ? block.day : day || iso(selected);
    // a new entry starts when the day's last one ends
    const taken = data.blocks.filter((b) => b.day === date).map((b) => toMinutes(b.end_time));
    const from = Math.min(taken.length ? Math.max(...taken) : 8 * 60, 23 * 60);
    const length = (task && task.estimate_minutes) || 60;
    $("block-heading").textContent = block ? "Edit entry" : "Add to calendar";
    $("block-kind").value = block ? block.kind : "work";
    select.value = String((block ? block.node_id : task && task.node_id) || "");
    $("block-title").value = block ? block.title : "";
    $("block-day").value = date;
    $("block-start").value = block ? block.start_time : toTime(from);
    $("block-end").value = block ? block.end_time : toTime(Math.min(from + length, 23 * 60 + 59));
    $("block-error").textContent = "";
    $("block-task-row").hidden = $("block-kind").value === "break";
    $("block-dialog").showModal();
  }

  $("block-kind").addEventListener("change", () => { $("block-task-row").hidden = $("block-kind").value === "break"; });
  $("block-cancel").addEventListener("click", () => $("block-dialog").close());
  $("block-save").addEventListener("click", async () => {
    const save = $("block-save");
    save.disabled = true;
    const body = {
      kind: $("block-kind").value,
      node_id: Number($("block-node").value) || null,
      title: $("block-title").value.trim(),
      day: $("block-day").value,
      start_time: $("block-start").value,
      end_time: $("block-end").value,
    };
    try {
      if (editing) await act("update_block", { block_id: editing.id, ...body });
      else await act("schedule_task", body);
      $("block-dialog").close();
      selected = parse(body.day);
      await load();
    } catch (err) {
      $("block-error").textContent = err.message;
    }
    save.disabled = false;
  });

  const step = (direction) => {
    const view = $("cal-view").value;
    selected = view === "month" ? new Date(selected.getFullYear(), selected.getMonth() + direction, 1)
      : addDays(selected, direction * (view === "day" ? 1 : 7));
    load();
  };
  $("cal-moved").querySelector("button").addEventListener("click", async () => {
    $("cal-moved").hidden = true;
    try { await request("/api/actions/history/" + undoId + "/undo", {}); } catch (err) { alert(err.message); }
    await load();
  });
  $("cal-prev").addEventListener("click", () => step(-1));
  $("cal-next").addEventListener("click", () => step(1));
  $("cal-today").addEventListener("click", () => { selected = new Date(); load(); });
  $("cal-add").addEventListener("click", () => data && open(null));
  $("cal-date").addEventListener("change", () => { if ($("cal-date").value) { selected = parse($("cal-date").value); load(); } });
  $("cal-view").addEventListener("change", () => {
    try { localStorage.setItem("calendarView", $("cal-view").value); } catch (err) { /* ignore */ }
    load();
  });
  try { $("cal-view").value = localStorage.getItem("calendarView") || "day"; } catch (err) { /* ignore */ }
  window.addEventListener("repeats-changed", load);
  Promise.resolve(window.repeatsSynced).then(load);
})();
