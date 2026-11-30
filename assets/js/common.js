// Shared code for all pages: the nav bar, loading the two data files, and date math.
// Every number on the site is computed here in the browser from data/history.csv and data/status.json.

const JW = (() => {
  const PAGES = [
    ["index.html", "Today"],
    ["browse.html", "Browse"],
    ["market.html", "Market"],
  ];

  function nav(active) {
    const links = PAGES.map(([href, label]) =>
      `<a href="${href}" class="${href === active ? "active" : ""}">${label}</a>`).join("");
    document.body.insertAdjacentHTML("afterbegin",
      `<header class="nav"><div class="nav-inner">
        <a class="brand" href="index.html">Job <span>Watcher</span></a>
        <nav class="nav-links">${links}</nav>
        <div class="nav-meta" id="nav-meta">Financial analyst roles</div>
      </div></header>`);
    if ("serviceWorker" in navigator) {
      navigator.serviceWorker.register("sw.js").catch(() => {});
    }
    const showOffline = () => {
      const meta = document.getElementById("nav-meta");
      if (!navigator.onLine && meta && !meta.querySelector(".offline-badge")) {
        meta.insertAdjacentHTML("beforeend", '<span class="offline-badge">offline: last saved data</span>');
      }
    };
    window.addEventListener("offline", showOffline);
    showOffline();
  }

  // Minimal CSV parser that handles quoted fields with commas, quotes, and newlines.
  function parseCSV(text) {
    const rows = [];
    let row = [], field = "", i = 0, inQuotes = false;
    while (i < text.length) {
      const c = text[i];
      if (inQuotes) {
        if (c === '"') {
          if (text[i + 1] === '"') { field += '"'; i++; } else { inQuotes = false; }
        } else { field += c; }
      } else if (c === '"') { inQuotes = true; }
      else if (c === ",") { row.push(field); field = ""; }
      else if (c === "\n" || c === "\r") {
        if (c === "\r" && text[i + 1] === "\n") i++;
        row.push(field); rows.push(row); row = []; field = "";
      } else { field += c; }
      i++;
    }
    if (field !== "" || row.length) { row.push(field); rows.push(row); }
    const header = rows.shift();
    return rows.filter(r => r.length === header.length).map(r => {
      const o = {};
      header.forEach((h, k) => { o[h] = r[k]; });
      o.in_role = o.in_role === "true";
      o.first_run = o.first_run === "true";
      return o;
    });
  }

  async function load() {
    const [statusRes, histRes] = await Promise.all([
      fetch("data/status.json", { cache: "no-cache" }),
      fetch("data/history.csv", { cache: "no-cache" }),
    ]);
    const status = await statusRes.json();
    const history = parseCSV(await histRes.text());
    const meta = document.getElementById("nav-meta");
    if (meta) meta.firstChild.textContent = `Financial analyst roles · ${status.sources.length} employers`;
    return { status, history, runDate: status.run_time.slice(0, 10) };
  }

  // Dates are UTC calendar dates written YYYY-MM-DD.
  const toDay = s => Date.UTC(+s.slice(0, 4), +s.slice(5, 7) - 1, +s.slice(8, 10)) / 86400000;
  const daysBetween = (a, b) => toDay(b) - toDay(a);
  const fromDay = n => new Date(n * 86400000).toISOString().slice(0, 10);
  function dateRange(start, end) {
    const out = [];
    for (let d = toDay(start); d <= toDay(end); d++) out.push(fromDay(d));
    return out;
  }

  function median(values) {
    if (!values.length) return null;
    const v = [...values].sort((a, b) => a - b);
    const m = Math.floor(v.length / 2);
    return v.length % 2 ? v[m] : (v[m - 1] + v[m]) / 2;
  }

  function countBy(items, key) {
    const m = new Map();
    for (const it of items) m.set(key(it), (m.get(key(it)) || 0) + 1);
    return m;
  }

  const esc = s => String(s ?? "").replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  const fmt = n => Number(n).toLocaleString("en-US");

  function fmtRunTime(iso) {
    const d = new Date(iso);
    return d.toLocaleString("en-US", { dateStyle: "medium", timeStyle: "short", timeZone: "UTC" }) + " UTC";
  }

  const COLORS = { blue: "#1f6feb", orange: "#e8a33d", navy: "#12355b", grid: "#e3e6ea", ink2: "#5b6573" };

  function chartDefaults() {
    if (!window.Chart) return;
    Chart.defaults.font.family = getComputedStyle(document.body).fontFamily;
    Chart.defaults.color = COLORS.ink2;
    Chart.defaults.borderColor = COLORS.grid;
    Chart.defaults.maintainAspectRatio = false;
  }

  function showError(err) {
    document.querySelector("main").insertAdjacentHTML("afterbegin",
      `<div class="card fail">Could not load the data files: ${esc(err.message || err)}</div>`);
  }

  return { nav, load, parseCSV, toDay, daysBetween, dateRange, median, countBy, esc, fmt, fmtRunTime, COLORS, chartDefaults, showError };
})();
