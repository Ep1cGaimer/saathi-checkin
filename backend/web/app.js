// Shared helpers for the family dashboard and the phone page.
const Saathi = (() => {
  const TOKEN_KEY = "saathi-token";
  async function api(method, path, body) {
    const headers = { "content-type": "application/json" };
    const token = localStorage.getItem(TOKEN_KEY);
    if (token) headers["x-saathi-token"] = token;
    const res = await fetch("/api" + path, { method, headers, body: body ? JSON.stringify(body) : undefined });
    if (res.status === 401) {
      const t = prompt("Enter the Saathi access code");
      if (t) { localStorage.setItem(TOKEN_KEY, t); return api(method, path, body); }
    }
    const data = await res.json().catch(() => ({}));
    if (!res.ok) throw new Error(data.error || res.statusText);
    return data;
  }
  async function upload(url, blob, contentType) {
    const res = await fetch(url, { method: "PUT", body: blob, headers: { "content-type": contentType } });
    if (!res.ok) throw new Error("upload failed (" + res.status + ")");
  }
  function toast(msg) {
    let el = document.querySelector(".toast");
    if (!el) { el = document.createElement("div"); el.className = "toast"; document.body.appendChild(el); }
    el.textContent = msg; el.style.display = "block";
    clearTimeout(el._t); el._t = setTimeout(() => (el.style.display = "none"), 3500);
  }
  function esc(s) { return String(s ?? "").replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c])); }
  function when(iso) { if (!iso) return ""; return new Date(iso.endsWith("Z") || iso.includes("+") ? iso : iso + "Z").toLocaleString([], { dateStyle: "medium", timeStyle: "short" }); }
  async function showMode() {
    try { const h = await api("GET", "/health"); const el = document.querySelector(".mode"); if (el) el.textContent = h.mode === "mock" ? "local demo mode" : "live on AWS"; return h.mode; }
    catch { return "unknown"; }
  }
  return { api, upload, toast, esc, when, showMode };
})();
