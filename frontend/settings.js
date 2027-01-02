const NAMES = { nvidia: "NVIDIA NIM", gemini: "Google Gemini" };
const STATUS = { saved: "Your saved key: ", env: "Using the key ", none: "Not configured", unreadable: "Saved key unreadable, enter it again" };

async function api(method, url, body) {
  const options = { method };
  if (body) {
    options.headers = { "Content-Type": "application/json" };
    options.body = JSON.stringify(body);
  }
  const res = await fetch(url, options);
  if (!res.ok) {
    const text = await res.text();
    alert("Error " + res.status + ": " + text);
    throw new Error(text);
  }
  return res.json();
}

function make(tag, props) {
  return Object.assign(document.createElement(tag), props);
}

function card(p) {
  const url = "/api/settings/" + p.provider;
  const box = make("fieldset", {});
  const key = make("input", { type: "password", size: 40, autocomplete: "off", placeholder: "Paste a new key" });
  const model = make("select", {});
  for (const id of new Set(["", ...p.models, p.model])) {
    model.add(new Option(id || "App default model", id, false, id === p.model));
  }
  key.setAttribute("aria-label", NAMES[p.provider] + " API key");
  model.setAttribute("aria-label", NAMES[p.provider] + " model");
  const byDefault = make("input", { type: "checkbox", checked: p.is_default });
  const label = make("label", {});
  label.append(byDefault, " Use this provider by default");
  const result = make("p", {});
  const button = (textContent, onclick) => make("button", { textContent, onclick });

  const save = button("Save", async () => {
    const body = { model: model.value, is_default: byDefault.checked };
    if (key.value.trim()) body.api_key = key.value.trim();
    await api("PUT", url, body);
    await load();
  });
  const test = button("Test saved connection", async () => {
    result.textContent = "Testing...";
    test.disabled = true;
    try {
      result.textContent = (await api("POST", url + "/test")).message;
    } catch (err) {
      result.textContent = "The test could not be completed.";
    } finally {
      test.disabled = false;
    }
  });
  const remove = button("Remove saved key", async () => {
    if (!confirm("Remove your saved " + NAMES[p.provider] + " key?")) return;
    await api("DELETE", url);
    await load();
  });
  remove.disabled = p.source !== "saved" && p.source !== "unreadable";

  box.append(make("legend", { textContent: NAMES[p.provider] }),
    make("p", { textContent: STATUS[p.source] + p.masked }),
    key, make("br", {}), model, label, make("br", {}), save, test, remove, result);
  return box;
}

async function load() {
  const providers = await api("GET", "/api/settings");
  document.getElementById("providers").replaceChildren(...providers.map(card));
}
load();
