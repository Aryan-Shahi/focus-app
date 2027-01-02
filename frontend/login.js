const $ = (id) => document.getElementById(id);

let sending = false;

async function send(path) {
  if (sending) return; // ignore double clicks and repeated Enter
  sending = true;
  $("msg").textContent = "";
  try {
    await submit(path);
  } catch (err) {
    $("msg").textContent = "Could not reach the server. Check that it is running and try again.";
  } finally {
    sending = false;
  }
}

async function submit(path) {
  const res = await fetch("/api/auth/" + path, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ email: $("email").value, password: $("password").value }),
  });
  if (res.ok) {
    location.href = "/";
    return;
  }
  let message = "Something went wrong (" + res.status + ")";
  try {
    const detail = (await res.json()).detail;
    message = typeof detail === "string" ? detail : detail.map((d) => d.msg).join("; ");
  } catch (err) { /* keep default */ }
  $("msg").textContent = message;
}

$("login").addEventListener("click", () => send("login"));
$("register").addEventListener("click", () => send("register"));
$("password").addEventListener("keydown", (e) => { if (e.key === "Enter") send("login"); });

fetch("/api/auth/me").then((r) => { if (r.ok) location.href = "/"; }); // already logged in
