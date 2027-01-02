// Loaded first on every page: sends you to the login page when you are not logged in,
// and adds a "Log out" link to the navigation.
(function () {
  // Friendly, non-blocking messages instead of pop-up alert() boxes.
  function friendly(text) {
    const m = /^Error (\d+): ([\s\S]*)$/.exec(text);
    if (!m) return text;
    try {
      const detail = JSON.parse(m[2]).detail;
      if (typeof detail === "string") return detail;
      if (Array.isArray(detail)) return detail.map((d) => (d.loc ? d.loc[d.loc.length - 1] + ": " : "") + d.msg).join("; ");
    } catch (err) { /* not JSON */ }
    return m[2].slice(0, 300);
  }
  window.alert = function (message) {
    if (!document.body) { console.warn(message); return; }
    let box = document.getElementById("toasts");
    if (!box) {
      box = document.createElement("div");
      box.id = "toasts";
      box.style.cssText = "position:fixed;right:1rem;bottom:1rem;z-index:1000;display:flex;flex-direction:column;gap:0.4rem;max-width:22rem;";
      document.body.appendChild(box);
    }
    const toast = document.createElement("div");
    toast.textContent = friendly(String(message));
    toast.title = "Click to dismiss";
    toast.style.cssText = "background:#fdecea;color:#611a15;border:1px solid #f5c2c0;border-radius:6px;padding:0.6rem 0.8rem;font:0.9rem sans-serif;cursor:pointer;box-shadow:0 2px 6px rgba(0,0,0,.15);";
    toast.addEventListener("click", () => toast.remove());
    box.appendChild(toast);
    setTimeout(() => toast.remove(), 7000);
  };

  const realFetch = window.fetch.bind(window);
  const onLoginPage = location.pathname.endsWith("/login.html");

  window.fetch = async function (...args) {
    const res = await realFetch(...args);
    if (res.status === 401 && !onLoginPage) {
      location.href = "/login.html";
      return new Promise(() => {}); // stop the page's own code from showing an error
    }
    return res;
  };
  if (onLoginPage) return;

  // Create today's repeating tasks once per page load. Pages that list tasks wait for this.
  const now = new Date();
  const today = now.getFullYear() + "-" + String(now.getMonth() + 1).padStart(2, "0") + "-" + String(now.getDate()).padStart(2, "0");
  window.repeatsSynced = window.fetch("/api/recurrences/sync?today=" + today, { method: "POST" }).catch(() => {});

  // The one place the main menu is defined, so every page shows the same tabs.
  const TABS = [["/", "Tasks"], ["/inbox.html", "Inbox"], ["/calendar.html", "Calendar"], ["/habits.html", "Habits"], ["/ai.html", "AI"], ["/stats.html", "Statistics"], ["/settings.html", "Settings"]];
  document.addEventListener("DOMContentLoaded", () => {
    const nav = document.querySelector("nav");
    if (!nav) return;
    const here = location.pathname === "/index.html" ? "/" : location.pathname;
    nav.textContent = "";
    TABS.forEach(([href, label], i) => {
      if (i) nav.append(" | ");
      const link = document.createElement("a");
      link.href = href;
      link.textContent = label;
      if (href === here) {
        link.setAttribute("aria-current", "page");
        link.style.cssText = "font-weight:bold;color:inherit;text-decoration:none;";
      }
      nav.appendChild(link);
    });
    // Quick Capture: a button in the menu and the "q" key on every page.
    const capture = document.createElement("button");
    capture.type = "button";
    capture.id = "capture-open";
    capture.textContent = "+ Capture";
    capture.title = "Quick capture (press q)";
    capture.addEventListener("click", () => window.openCapture && window.openCapture());
    nav.appendChild(capture);
    const script = document.createElement("script");
    script.src = "/capture.js?v=44";
    document.body.appendChild(script);
  });

  document.addEventListener("DOMContentLoaded", async () => {
    try {
      const me = await (await fetch("/api/auth/me")).json();
      const nav = document.querySelector("nav");
      if (!nav || !me.email) return;
      const link = document.createElement("a");
      link.href = "#";
      link.style.marginLeft = "1rem";
      link.textContent = "Log out (" + me.email + ")";
      link.addEventListener("click", async (e) => {
        e.preventDefault();
        await realFetch("/api/auth/logout", { method: "POST" });
        location.href = "/login.html";
      });
      nav.appendChild(link);
    } catch (err) { /* ignore */ }
  });
})();
