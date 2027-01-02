const $ = (id) => document.getElementById(id);

// ---------- helper ----------
async function api(method, url, body) {
  const options = { method };
  if (body) {
    options.headers = { "Content-Type": "application/json" };
    options.body = JSON.stringify(body);
  }
  const res = await fetch(url, options);
  if (!res.ok) {
    let message = await res.text();
    try {
      const d = JSON.parse(message).detail;
      message = typeof d === "string" ? d : JSON.stringify(d);
    } catch (err) { /* keep raw text */ }
    alert("Error " + res.status + ": " + message);
    throw new Error(message);
  }
  const used = res.headers.get("X-AI-Model");
  if (used) {
    const first = res.headers.get("X-AI-First-Choice");
    const failed = res.headers.get("X-AI-Failed");
    $("used-model").textContent = "Completed by " + res.headers.get("X-AI-Provider") + " / " + used +
      (first !== used ? " (first choice: " + first + "; failed: " + failed + ")" : "");
  }
  return res.json();
}

// ---------- state ----------
let info = null;        // from /api/ai/models
let geminiIds = null; // ids from Google, after "Refresh"
let liveIds = null;     // ids from NVIDIA, after "Refresh"
let plan = null;        // the editable preview
let planKind = null;    // "todo" or "syllabus"

function kind() {
  return document.querySelector("input[name=kind]:checked").value;
}
function chosenModel() {
  return $("custom-model").value.trim() || $("model").value;
}

// ---------- model dropdown + guidance ----------
function addGroup(select, label, options) {
  const group = document.createElement("optgroup");
  group.label = label;
  for (const o of options) {
    const opt = document.createElement("option");
    opt.value = o.value;
    opt.textContent = o.text;
    group.appendChild(opt);
  }
  select.appendChild(group);
}

function fillModels() {
  const select = $("model");
  const previous = select.value;
  select.innerHTML = "";
  select.appendChild(new Option("Auto Choose (with fallback)", "auto"));
  addGroup(select, "Recommended", info.models.map((m) => ({
    value: m.id,
    text: m.label + " (" + m.speed + ", " + m.accuracy + " accuracy)" +
      (liveIds && !liveIds.includes(m.id) ? " - not in your NVIDIA list" : ""),
  })));
  if (liveIds) {
    const known = new Set(info.models.map((m) => m.id));
    const others = liveIds.filter((id) => !known.has(id));
    if (others.length) addGroup(select, "Other models on your NVIDIA account", others.map((id) => ({ value: id, text: id })));
  }
  addGroup(select, "Google Gemini", info.gemini_models.map((m) => ({
    value: m.id,
    text: m.label + " (" + m.speed + ")" + (info.providers.gemini ? "" : " - no API key"),
  })));
  if (geminiIds) {
    const known = new Set(info.gemini_models.map((m) => m.id));
    const others = geminiIds.filter((id) => !known.has(id));
    if (others.length) addGroup(select, "Other models on your Gemini key", others.map((id) => ({ value: id, text: id })));
  }
  select.value = [...select.options].some((o) => o.value === previous) ? previous : info.default;
  showGuidance();
}

function showGuidance() {
  const id = chosenModel();
  const m = [...info.models, ...info.gemini_models].find((x) => x.id === id);
  $("model-info").textContent = id === "auto"
    ? "Picks a model by task and text length, and tries another if it fails."
    : m
    ? m.label + ": " + m.note + " Best for: " + m.best_for.join(", ") + "."
    : "No built-in advice for this model id. Ids starting with gemini- go to Google, others to NVIDIA.";
  const k = kind();
  const rec = info.models.find((x) => x.id === info.recommended[k]);
  $("task-advice").textContent = info.task_advice[k] + (rec ? " Suggested: " + rec.label + "." : "");
}

async function refreshModels() {
  try {
    const data = await api("GET", "/api/ai/models/live");
    liveIds = data.models;
    fillModels();
  } catch (err) { /* alert already shown */ }
}

$("refresh-gemini").addEventListener("click", async () => {
  try {
    geminiIds = (await api("GET", "/api/ai/models/live/gemini")).models;
    fillModels();
  } catch (err) { /* alert already shown */ }
});

// ---------- destination dropdown ----------
function flattenFolders(nodes, depth, out) {
  for (const n of nodes) {
    if (n.node_type === "task") continue;
    out.push({ id: n.id, label: "\u00A0\u00A0".repeat(depth) + n.title });
    flattenFolders(n.children, depth + 1, out);
  }
  return out;
}
async function loadDestinations() {
  const tree = await api("GET", "/api/tree");
  const select = $("destination");
  select.innerHTML = "";
  const top = document.createElement("option");
  top.value = "";
  top.textContent = "(Top level)";
  select.appendChild(top);
  for (const f of flattenFolders(tree, 0, [])) {
    const opt = document.createElement("option");
    opt.value = String(f.id);
    opt.textContent = f.label;
    select.appendChild(opt);
  }
}

// ---------- small DOM helpers ----------
function button(label, onClick, cls) {
  const b = document.createElement("button");
  b.textContent = label;
  if (cls) b.className = cls;
  b.addEventListener("click", onClick);
  return b;
}
function textInput(value, onInput) {
  const i = document.createElement("input");
  i.type = "text";
  i.value = value;
  i.addEventListener("input", () => onInput(i.value));
  return i;
}

// ---------- preview: todo ----------
function renderTodo(box) {
  const title = document.createElement("p");
  title.append("List name: ", textInput(plan.title, (v) => (plan.title = v)));
  box.appendChild(title);

  plan.groups.forEach((group, gi) => {
    const set = document.createElement("fieldset");
    const legend = document.createElement("legend");
    legend.append("Group: ", textInput(group.name, (v) => (group.name = v)),
      button("Remove group", () => { plan.groups.splice(gi, 1); renderPreview(); }, "small"));
    set.appendChild(legend);

    const table = document.createElement("table");
    table.innerHTML = "<tr><th>Task</th><th>Subtasks (one per line)</th><th></th></tr>";
    group.tasks.forEach((task, ti) => {
      const tr = document.createElement("tr");
      const td1 = document.createElement("td");
      td1.appendChild(textInput(task.title, (v) => (task.title = v)));
      const td2 = document.createElement("td");
      const area = document.createElement("textarea");
      area.rows = Math.max(1, task.subtasks.length);
      area.value = task.subtasks.join("\n");
      area.addEventListener("input", () => (task.subtasks = area.value.split("\n")));
      td2.appendChild(area);
      const td3 = document.createElement("td");
      td3.appendChild(button("Remove", () => { group.tasks.splice(ti, 1); renderPreview(); }, "small"));
      tr.append(td1, td2, td3);
      table.appendChild(tr);
    });
    set.appendChild(table);
    set.appendChild(button("+ Add task", () => { group.tasks.push({ title: "New task", subtasks: [] }); renderPreview(); }, "small"));
    box.appendChild(set);
  });
  box.appendChild(button("+ Add group", () => { plan.groups.push({ name: "New group", tasks: [{ title: "New task", subtasks: [] }] }); renderPreview(); }, "small"));

  const ms = document.createElement("fieldset");
  ms.innerHTML = "<legend>Milestones</legend>";
  plan.milestones.forEach((m, mi) => {
    const p = document.createElement("div");
    p.append(textInput(m, (v) => (plan.milestones[mi] = v)),
      button("Remove", () => { plan.milestones.splice(mi, 1); renderPreview(); }, "small"));
    ms.appendChild(p);
  });
  ms.appendChild(button("+ Add milestone", () => { plan.milestones.push("New milestone"); renderPreview(); }, "small"));
  box.appendChild(ms);
}

// ---------- preview: syllabus ----------
function renderNodes(nodes) {
  const ul = document.createElement("ul");
  nodes.forEach((node, i) => {
    const li = document.createElement("li");
    li.append(textInput(node.title, (v) => (node.title = v)),
      button("+ Child", () => { node.children.push({ title: "New item", children: [] }); renderPreview(); }, "small"),
      button("Remove", () => { nodes.splice(i, 1); renderPreview(); }, "small"));
    if (node.children.length) li.appendChild(renderNodes(node.children));
    ul.appendChild(li);
  });
  return ul;
}
function renderSyllabus(box) {
  const subject = document.createElement("p");
  subject.append("Subject: ", textInput(plan.subject, (v) => (plan.subject = v)));
  box.appendChild(subject);
  box.appendChild(renderNodes(plan.units));
  box.appendChild(button("+ Add top-level unit", () => { plan.units.push({ title: "New unit", children: [] }); renderPreview(); }, "small"));
}

function renderPreview() {
  const box = $("preview");
  box.innerHTML = "";
  if (!plan) return;
  const heading = document.createElement("h2");
  heading.textContent = "Check the preview, edit anything, then save";
  box.appendChild(heading);
  if (planKind === "todo") renderTodo(box);
  else renderSyllabus(box);
  const actions = document.createElement("p");
  actions.append(
    button("Confirm and save", confirmPlan),
    button("Discard", () => { plan = null; renderPreview(); })
  );
  box.appendChild(actions);
}

// ---------- actions ----------
async function generate() {
  const text = $("source").value.trim();
  if (text.length < 3) { alert("Paste some text first."); return; }
  const k = kind();
  $("generate").disabled = true;
  $("busy").textContent = "Asking the model... this can take up to a minute.";
  $("result").textContent = "";
  try {
    const path = k === "todo" ? "/api/ai/todos/preview" : "/api/ai/syllabus/preview";
    plan = await api("POST", path, { text, model: chosenModel() });
    planKind = k;
    renderPreview();
  } catch (err) {
    /* alert already shown */
  } finally {
    $("generate").disabled = false;
    $("busy").textContent = "";
  }
}

let saving = false; // a second click must not save the same plan twice

async function confirmPlan() {
  if (saving || !plan) return;
  saving = true;
  $("generate").disabled = true;
  const path = planKind === "todo" ? "/api/ai/todos/confirm" : "/api/ai/syllabus/confirm";
  const value = $("destination").value;
  const parent_id = value === "" ? null : Number(value);
  try {
    const out = await api("POST", path, { plan, parent_id });
    $("result").className = "ok";
    $("result").innerHTML = "";
    $("result").append("Saved " + out.created + " items. ");
    const link = document.createElement("a");
    link.href = "/";
    link.textContent = "Open the Tasks page";
    $("result").appendChild(link);
    plan = null;
    renderPreview();
    await loadDestinations();
  } catch (err) { /* alert already shown */ }
  finally {
    saving = false;
    $("generate").disabled = false;
  }
}

// ---------- start ----------
async function init() {
  const destinations = loadDestinations(); // both at once
  info = await api("GET", "/api/ai/models");
  if (!info.configured) {
    $("key-warning").textContent = "No AI key is set. Add one on the Settings page.";
  }
  fillModels();
  await destinations;
}
$("model").addEventListener("change", showGuidance);
$("custom-model").addEventListener("input", showGuidance);
$("refresh-models").addEventListener("click", refreshModels);
$("generate").addEventListener("click", generate);
document.querySelectorAll("input[name=kind]").forEach((r) => r.addEventListener("change", showGuidance));
init();
