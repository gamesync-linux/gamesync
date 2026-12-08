// gamesync dashboard. Plain JavaScript, no libraries. Talks only to the local service.
"use strict";

const $ = (sel, root = document) => root.querySelector(sel);

// ---------- language (translations live in i18n.js; English is the text in this file)
const LANG_KEY = "gamesync-lang";
function storedLang() { try { return localStorage.getItem(LANG_KEY) || "auto"; } catch (e) { return "auto"; } }
const LANG = window.gsI18n ? gsI18n.pick(storedLang()) : "en";
const T = (s) => (window.gsI18n ? gsI18n.t(LANG, s) : s);
const LOCALE = window.gsI18n ? gsI18n.locale(LANG) : undefined;
document.documentElement.lang = LANG === "pt" ? "pt-BR" : "en";

// h("div.card", {onclick}, child, "text") -> element. Text is always set with
// textContent, never as HTML, so game names and log lines can't inject markup.
function h(spec, attrs, ...kids) {
  const [tag, ...classes] = spec.split(".");
  const el = document.createElement(tag || "div");
  if (classes.length) el.className = classes.join(" ");
  if (attrs && (typeof attrs !== "object" || attrs instanceof Node || Array.isArray(attrs))) {
    kids.unshift(attrs);
    attrs = null;
  }
  for (const [k, v] of Object.entries(attrs || {})) {
    if (v == null || v === false) continue;
    if (k.startsWith("on")) el.addEventListener(k.slice(2), v);
    else if (k === "dataset") Object.assign(el.dataset, v);
    else if (k === "text") el.textContent = T(v);
    else if (k === "style") el.style.cssText = v;   // CSSOM: allowed by the page's CSP
    else el.setAttribute(k, v === true ? "" : (k === "title" || k === "aria-label") ? T(v) : v);
  }
  for (const kid of kids.flat()) {
    if (kid == null || kid === false) continue;
    el.append(kid instanceof Node ? kid : document.createTextNode(typeof kid === "string" ? T(kid) : String(kid)));
  }
  return el;
}

const ICONS = {
  check: "M20 6 9 17l-5-5",
  warn: "M12 9v4m0 4h.01M10.3 3.9 1.8 18a2 2 0 0 0 1.7 3h17a2 2 0 0 0 1.7-3L13.7 3.9a2 2 0 0 0-3.4 0z",
  info: "M12 16v-4m0-4h.01M22 12a10 10 0 1 1-20 0 10 10 0 0 1 20 0z",
  x: "M18 6 6 18M6 6l12 12",
  trash: "M3 6h18M8 6V4h8v2m3 0-1 14H6L5 6m5 5v6m4-6v6",
  error: "M12 8v4m0 4h.01M22 12a10 10 0 1 1-20 0 10 10 0 0 1 20 0z",
  up: "M12 19V5m-6 6 6-6 6 6",
  down: "M12 5v14m6-6-6 6-6-6",
  sync: "M20 12a8 8 0 1 1-2.34-5.66M20 4v5h-5",
  lock: "M7 11V7a5 5 0 0 1 10 0v4M5 11h14v10H5z",
  wrench: "M14.7 6.3a4 4 0 0 0-5.4 5.4L3 18l3 3 6.3-6.3a4 4 0 0 0 5.4-5.4l-2.6 2.6-2.4-.6-.6-2.4z",
  restore: "M3 12a9 9 0 1 0 3-6.7L3 8m0-5v5h5",
  desktop: "M3 4h18v12H3zM8 20h8m-4-4v4",
  laptop: "M5 5h14v10H5zM2 19h20",
  handheld: "M7 7h10a5 5 0 0 1 0 10H7A5 5 0 0 1 7 7zm1 3v4m-2-2h4m6-1h.01M18 13h.01",
};
function icon(name) {
  const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
  svg.setAttribute("viewBox", "0 0 24 24");
  svg.setAttribute("aria-hidden", "true");
  const p = document.createElementNS("http://www.w3.org/2000/svg", "path");
  p.setAttribute("d", ICONS[name]);
  svg.append(p);
  return svg;
}

// ---------- formatting
const fmtDate = new Intl.DateTimeFormat(LOCALE, { day: "numeric", month: "short" });
const fmtTime = new Intl.DateTimeFormat(LOCALE, { hour: "2-digit", minute: "2-digit" });
const fmtFull = new Intl.DateTimeFormat(LOCALE, { dateStyle: "medium", timeStyle: "short" });
function when(ts) {
  if (!ts) return "never";
  const d = new Date(ts * 1000), diff = (Date.now() - d) / 1000;
  if (diff < 60) return "just now";
  if (diff < 3600) return `${Math.floor(diff / 60)} min ago`;
  const today = new Date(); today.setHours(0, 0, 0, 0);
  if (d >= today) return `today ${fmtTime.format(d)}`;
  if (d >= today - 86400000) return `yesterday ${fmtTime.format(d)}`;
  return `${fmtDate.format(d)} ${fmtTime.format(d)}`;
}
const decimal = (x) => (LANG === "pt" ? x.replace(".", ",") : x);
const hours = (min) => (min >= 600 ? `${Math.round(min / 60)} h` : `${decimal((min / 60).toFixed(1))} h`);
const plural = (n, one, many = one + "s") => `${n} ${n === 1 ? one : many}`;
const bytes = (n) => (n < 1024 ? `${n} B` : n < 1048576 ? `${(n / 1024).toFixed(0)} KB` : `${(n / 1048576).toFixed(1)} MB`);

const TONE = {
  synced: "ok", playing: "live", elsewhere: "warn", "cloud-newer": "info", changed: "warn",
  "not-uploaded": "warn", "not-setup": "warn", "not-installed": "", error: "err",
  conflict: "err", held: "warn",
};

// ---------- API
async function api(path, body) {
  const opts = body === undefined ? {} : {
    method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body),
  };
  const res = await fetch(path, { credentials: "same-origin", ...opts });
  if (res.status === 401) { showSignin(); throw new Error("Not signed in"); }
  const data = await res.json().catch(() => ({}));
  if (!res.ok) throw new Error(data.error || `HTTP ${res.status}`);
  return data;
}

function showSignin() { $("#signin").hidden = false; }

function toast(message, error = false) {
  const el = h("div.toast" + (error ? ".error" : ""), h("span.ico", icon(error ? "error" : "check")), h("span", message));
  $("#toasts").append(el);
  setTimeout(() => el.remove(), error ? 9000 : 5000);
}

function confirmBox(title, text, okLabel, danger = false) {
  return new Promise((resolve) => {
    const dlg = $("#confirm");
    dlg.replaceChildren(
      h("h3", title), h("p", text),
      h("div.row",
        h("button.btn", { type: "button", onclick: () => dlg.close("no") }, "Cancel"),
        h("button.btn." + (danger ? "danger" : "primary"), { type: "button", onclick: () => dlg.close("yes") }, okLabel)));
    dlg.onclose = () => resolve(dlg.returnValue === "yes");
    dlg.returnValue = "";
    dlg.showModal();
  });
}

// "Remove from gamesync": asks first, with the choice to also delete the cloud copy
function removeBox(g, steamOpen) {
  return new Promise((resolve) => {
    const dlg = $("#confirm");
    const cloud = h("input", { type: "checkbox" });
    const restarts = steamOpen && g.configured;
    dlg.replaceChildren(...[
      h("h3", `Remove ${g.name} from gamesync?`),
      h("p", "gamesync stops syncing it on this PC: it leaves the Launch Options and this list. " +
        "The saves on this PC stay as they are."),
      h("p", "The copy in the cloud is kept, so your other PCs still have it and you can set the game up again later."),
      h("label.check-row", cloud, h("span", "Also delete its cloud copy (saves, achievements, playtime and backups) for all your PCs. This can't be undone.")),
      restarts ? h("p.hint", "Steam closes and opens again to change the Launch Options.") : null,
      h("div.row",
        h("button.btn", { type: "button", onclick: () => dlg.close("no") }, "Cancel"),
        h("button.btn.danger", { type: "button", onclick: () => dlg.close("yes") }, "Remove"))].filter(Boolean));
    dlg.onclose = () => resolve(dlg.returnValue === "yes" ? { delete_cloud: cloud.checked, restart_steam: true } : null);
    dlg.returnValue = "";
    dlg.showModal();
  });
}

async function removeGame(g, btn) {
  const choice = await removeBox(g, overview?.steam_running);
  if (!choice) return;
  const r = await run(btn, () => api(`/api/games/${g.app}/remove`, choice));
  if (!r) return;
  toast(r.message.split("\n").map((l) => l.charAt(0).toUpperCase() + l.slice(1)).join("\n"));
  $("#detail").close();
  openApp = null;
  await refresh();
}

async function run(btn, fn) {
  if (btn) { btn.classList.add("busy"); btn.disabled = true; }
  try { return await fn(); }
  catch (e) { toast(e.message, true); }
  finally { if (btn) { btn.classList.remove("busy"); btn.disabled = false; } }
}

async function act(app, action, body = {}, btn = null) {
  const r = await run(btn, () => api(`/api/games/${app}/${action}`, body));
  if (r) toast(r.message.split("\n").map((l) => l.charAt(0).toUpperCase() + l.slice(1)).join("\n"));
  await refresh();
  if (openApp === app) await openDetail(app, true);
}

// ---------- state
let overview = null, openApp = null, detailTab = "timeline", lastLoad = 0;

function art(app, kind, list) {
  return list.includes(kind) ? `/api/games/${app}/art/${kind}` : null;
}

function primaryAction(g, steamRunning) {
  const map = {
    synced: ["Sync now", "push", "sync"], changed: ["Upload", "push", "up"], "not-uploaded": ["Upload", "push", "up"],
    "cloud-newer": ["Download", "pull", "down"], "not-setup": ["Set up", "setup", "wrench"],
    elsewhere: ["Remove lock", "unlock", "lock"],
    conflict: ["Choose saves", "choose", "warn"], held: ["Check", "choose", "warn"],
  };
  const a = map[g.state];
  if (!a) return null;
  const [label, action, ic] = a;
  const btn = h("button.btn.small" + (action === "unlock" ? ".danger" : ".primary"), { type: "button" }, icon(ic), label);
  if (action === "setup" && steamRunning) {
    btn.disabled = true;
    btn.title = T("Close Steam first: Steam rewrites Launch Options when it exits");
  }
  btn.addEventListener("click", async (ev) => {
    ev.stopPropagation();
    if (action === "choose") { openDetail(g.app); return; }
    if (action === "unlock" && !(await confirmBox("Remove the lock?",
      `${g.name} is marked as open on ${g.lock?.host || "another PC"} since ${when(g.lock?.time)}.\n` +
      "Only remove the lock if that PC crashed or is off. Otherwise its progress could be overwritten.", "Remove lock", true))) return;
    act(g.app, action, {}, btn);
  });
  return btn;
}

// ---------- rendering: overview
function renderChips(o) {
  $("#chips").replaceChildren(
    h("span.chip", h("span.dot"), o.host),
    h("span.chip" + (o.steam_running ? ".ok" : ""), h("span.dot"), o.steam_running ? "Steam open" : "Steam closed"),
    h("span.chip" + (o.fast ? ".ok" : ".info"), o.fast ? "⚡ Fast sync" : "Normal sync"),
    h("span.chip", o.remote || "No cloud yet"));
}

// ---------- language switch (saved in the config, so the panel inside Steam follows it)
function langSwitch() {
  if (!window.gsI18n) return null;
  const box = h("span.lang", { "aria-label": "Language" });
  gsI18n.choices.forEach(([code, name], i) => {
    if (i) box.append(" · ");
    const b = h("button.linkish" + (code === LANG ? ".on" : ""), { type: "button", "aria-pressed": String(code === LANG) });
    b.textContent = name;   // each language's own name, never translated
    b.addEventListener("click", async () => {
      if (code === LANG) return;
      try { await api("/api/settings/lang", { lang: code }); } catch (e) { /* still switch this page */ }
      try { localStorage.setItem(LANG_KEY, code); } catch (e) { /* private window */ }
      location.reload();
    });
    box.append(b);
  });
  return box;
}

// ---------- theme menu (theme.js applies it; each browser keeps its own choice)
const THEME_NAMES = { auto: "Auto", dark: "Dark", light: "Light", steam: "Steam", catppuccin: "Catppuccin Mocha",
  "catppuccin-latte": "Catppuccin Latte", oled: "OLED (pure black)" };
function themePick() {
  if (!window.gsTheme) return null;
  const sel = h("select", { "aria-label": "Theme" },
    ...gsTheme.themes.map((t) => h("option", { value: t }, THEME_NAMES[t] || t)));
  sel.value = gsTheme.get();
  sel.addEventListener("change", () => gsTheme.set(sel.value));
  return h("label.theme-pick", h("span", "Theme"), sel);
}

// the fixed text in index.html
function translatePage() {
  if (LANG === "en") return;
  const walk = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
  for (let n = walk.nextNode(); n; n = walk.nextNode()) n.nodeValue = T(n.nodeValue);
  document.querySelectorAll("[title],[aria-label]").forEach((el) => {
    for (const a of ["title", "aria-label"]) if (el.hasAttribute(a)) el.setAttribute(a, T(el.getAttribute(a)));
  });
}
translatePage();

// ---------- updates
let updating = false;

function updateBanner(o) {
  const u = o.update;
  if (!u || !u.available) return null;
  const how = u.how === "auto" ? null : u.how === "git"
    ? h("span", "Update with ", h("code", "git pull"), " in ", h("code", u.dir))
    : h("span", "Run the install command again to update.");
  const notes = (u.notes || []).length
    ? h("ul.notes", ...u.notes.map((n) => h("li", n))) : null;
  const kids = [h("span.icon", icon("up")),
    h("div.text", h("strong", `gamesync ${u.latest} is available`),
      h("span", `You have ${u.current}. `,
        h("a", { href: u.changes, target: "_blank", rel: "noopener noreferrer" }, "See what's new"),
        how ? " · " : "", how), notes)];
  if (u.how === "auto") {
    const b = h("button.btn.small.primary", { type: "button" }, updating ? "Updating…" : "Update now");
    b.disabled = updating;
    b.addEventListener("click", () => runUpdate(b, u.current));
    kids.push(b);
  }
  const off = h("button.linkish", { type: "button", title: "Stop checking GitHub for new versions" }, "Turn off");
  off.addEventListener("click", () => setUpdateCheck(false));
  kids.push(off);
  return h("div.alert.update", ...kids);
}

async function runUpdate(btn, from) {
  const r = await run(btn, () => api("/api/update", {}));
  if (!r) return;
  updating = true;
  btn.disabled = true;
  btn.textContent = T("Updating…");
  toast(r.message);
  const until = Date.now() + 180000;
  while (Date.now() < until) {   // the service restarts with the new version
    await new Promise((ok) => setTimeout(ok, 3000));
    try {
      const res = await fetch("/api/overview", { credentials: "same-origin" });
      if (res.ok && (await res.json()).version !== from) { location.reload(); return; }
    } catch (e) { /* restarting */ }
  }
  updating = false;
  toast("The update didn't finish. Details: ~/.local/state/gamesync/update/update.log", true);
  refresh();
}

async function setUpdateCheck(on) {
  const r = await run(null, () => api("/api/settings/update-check", { on }));
  if (r) toast(r.message);
  refresh();
}

function updateFoot(o) {
  const u = o.update;
  if (!u) return null;
  if (!u.enabled) {
    const on = h("button.linkish", { type: "button" }, "Turn on update checks");
    on.addEventListener("click", () => setUpdateCheck(true));
    return h("span", on);
  }
  const b = h("button.linkish", { type: "button" }, "Check for updates");
  b.addEventListener("click", async () => {
    const r = await run(b, () => api("/api/update/check", {}));
    if (r) { toast(r.message); refresh(); }
  });
  return h("span", b);
}

function renderAlerts(o) {
  const items = o.checks.filter((c) => c.level === "warn" || c.level === "error");
  const banner = updateBanner(o);
  $("#alerts").replaceChildren(...(banner ? [banner] : []), ...items.map((c) => {
    const kids = [h("span.icon", icon(c.level === "error" ? "error" : "warn")),
      h("div.text", h("strong", c.title), h("span", c.detail))];
    if (c.fix) {
      const b = h("button.btn.small.primary", { type: "button" }, c.fix.label);
      b.addEventListener("click", async () => {
        const r = await run(b, () => api(`/api/fix/${c.fix.id}`, {}));
        if (r) { toast(r.message); refresh(true); }
      });
      kids.push(b);
    }
    return h("div.alert" + (c.level === "error" ? ".error" : ""), ...kids);
  }));
}

function statTiles(g) {
  const a = g.achievements, s = g.saves, p = g.playtime;
  const achTotal = a.total || Math.max(a.local, a.cloud);
  const achSub = a.cloud === a.local ? (a.total ? `of ${a.total}` : "unlocked") :
    `${a.cloud} in cloud`;
  const ptSub = p.cloud === p.local ? (p.last_played ? when(p.last_played) : "") :
    `cloud ${hours(p.cloud)}`;
  return h("div.stats",
    h("div.stat", h("div.label", "Saves"),
      h("div.value", s.cloud_rev ? `rev ${s.cloud_rev}` : "—"),
      h("div.sub" + (s.files ? "" : ".warn"), s.files ? `${plural(s.files, "file")} · ${bytes(s.bytes)}` : "no local saves")),
    h("div.stat", h("div.label", "Achievements"),
      h("div.value", `${Math.max(a.local, a.cloud)}`),
      h("div.sub" + (a.cloud !== a.local ? ".warn" : ""), achSub),
      achTotal ? h("div.bar", h("i", { style: `width:${Math.round(100 * Math.max(a.local, a.cloud) / achTotal)}%` })) : null),
    h("div.stat", h("div.label", "Playtime"),
      h("div.value", hours(Math.max(p.local, p.cloud))),
      h("div.sub" + (p.cloud !== p.local ? ".warn" : ""), ptSub)));
}

function stateBadge(g) {
  return h("span.state", { dataset: { tone: TONE[g.state] || "" } }, h("span.dot"), g.state_text);
}

function artBox(g, kind = "header") {
  const src = art(g.app, kind, g.art) || art(g.app, "header", g.art) || art(g.app, "hero", g.art);
  return h("div.art",
    src ? h("img", { src, alt: "", loading: "lazy" }) : h("div.placeholder", initials(g.name)));
}
// ---------- game info: scores and ratings (Steam, Metacritic, ProtonDB)
const TIER_NAME = { native: "Native", platinum: "Platinum", gold: "Gold", silver: "Silver",
  bronze: "Bronze", borked: "Borked", pending: "Pending" };
const mcTone = (s) => (s >= 75 ? "good" : s >= 50 ? "mixed" : "bad");
const reviewTone = (score) => (score >= 6 ? "good" : score === 5 ? "mixed" : "bad");
const compact = (n) => (n >= 1e6 ? `${(n / 1e6).toFixed(1)}M` : n >= 1e3 ? `${Math.round(n / 1e3)}k` : String(n));

function artRatings(g) {   // small pills on the game card's picture
  const i = g.info || {};
  const pills = [];
  if (i.metacritic) pills.push(h("span.pill.mc", { dataset: { tone: mcTone(i.metacritic.score) },
    title: `Metacritic score: ${i.metacritic.score}` }, String(i.metacritic.score)));
  if (i.protondb) pills.push(h("span.pill.tier", { dataset: { tier: i.protondb.tier },
    title: `Runs on Linux: ${TIER_NAME[i.protondb.tier]} (ProtonDB)` }, TIER_NAME[i.protondb.tier]));
  return pills.length ? h("div.art-rates", ...pills) : null;
}

async function setGameInfo(on, app) {
  try { toast((await api("/api/settings/game-info", { on })).message); }
  catch (e) { toast(e.message, true); return; }
  if (app) openDetail(app, true);
  refresh();
}

function ratings(g) {
  if (!g.info_enabled) {
    const on = h("button.linkish", { type: "button" }, "Show scores from Steam, ProtonDB and SteamSpy");
    on.addEventListener("click", () => setGameInfo(true, g.app));
    return h("div.rates-foot", on);
  }
  const i = g.info || {};
  const tile = (href, label, value, sub, title) => h(href ? "a.rate" : "div.rate",
    href ? { href, target: "_blank", rel: "noopener noreferrer", title } : { title },
    h("div.label", label), h("div.value", ...value), h("div.sub", sub));
  const tiles = [];
  if (i.metacritic) {
    tiles.push(tile(i.metacritic.url, "Metacritic",
      [h("span.score", { dataset: { tone: mcTone(i.metacritic.score) } }, String(i.metacritic.score))],
      "critics", i.metacritic.url ? "Open on Metacritic" : "Metacritic score"));
  }
  if (i.reviews) {
    tiles.push(tile(`https://store.steampowered.com/app/${g.app}/#app_reviews_hash`, "Steam",
      [h("span.swatch", { dataset: { tone: reviewTone(i.reviews.score) } }), `${i.reviews.percent}%`],
      `${compact(i.reviews.count)} reviews`,
      `${i.reviews.label}: ${i.reviews.percent}% of ${i.reviews.count.toLocaleString()} reviews are positive`));
  }
  if (i.protondb) {
    const p = i.protondb;
    const trend = p.trending && p.trending !== p.tier ? ` · lately ${TIER_NAME[p.trending]}` : "";
    tiles.push(tile(`https://www.protondb.com/app/${g.app}`, "ProtonDB",
      [h("span.swatch", { dataset: { tier: p.tier } }), TIER_NAME[p.tier]],
      `${plural(p.reports, "report")}${trend}`,
      `How well it runs on Linux, from ${p.reports.toLocaleString()} player reports. Open on ProtonDB`));
  }
  const off = h("button.linkish", { type: "button" }, "Turn off");
  off.addEventListener("click", () => setGameInfo(false, g.app));
  const usual = usualPlay(g);
  return h("div.rates-block",
    tiles.length || usual ? null : h("div.rates-foot", "No scores found for this game."),
    tiles.length ? h("div.rates", ...tiles) : null,
    usual,
    h("div.rates-foot", "From Steam, Metacritic, ProtonDB and SteamSpy · ", off));
}

// how long Steam owners usually play it (SteamSpy), next to your own playtime
function usualPlay(g) {
  const u = (g.info || {}).usual;
  if (!u || !u.median) return null;
  const mine = Math.max(g.playtime.local, g.playtime.cloud);
  const pct = Math.min(100, Math.round(100 * mine / u.median));
  const note = mine >= u.median ? "You've played more than most players" :
    mine ? `You're at ${pct}% of that` : "You haven't played it yet";
  const title = `Median playtime of people who own it on Steam` +
    (u.average ? `, average ${hours(u.average)}` : "") + (u.owners ? `, ${u.owners} owners` : "") +
    ". Estimates from SteamSpy. Not the same as time to beat: it counts everyone, including people who stopped early.";
  return h("a.usual", { href: `https://steamspy.com/app/${g.app}`, target: "_blank", rel: "noopener noreferrer", title },
    h("div.usual-head", h("span.label", "Players usually play"), h("b", `~${hours(u.median)}`)),
    h("div.bar", h("i", { style: `width:${Math.max(mine ? 2 : 0, pct)}%` })),
    h("div.usual-sub", h("span", note), h("span", `You: ${hours(mine)}`)));
}

// ---------- Steam's playtime lower than the cloud's: fix it (Steam has to close for that)
async function fixPlaytime(g, btn) {
  if (overview && overview.steam_running && !await confirmBox(T("Fix Steam's playtime?"),
    T("Steam closes for a moment and opens again by itself, so the cloud's playtime can be written into it."),
    T("Fix in Steam"))) return;
  await act(g.app, "fix-playtime", {}, btn);
}

function steamBehind(g) {
  const p = g.playtime;
  if (!p.steam_behind) return null;
  const b = h("button.btn.small.primary", { type: "button" }, icon("wrench"), "Fix in Steam");
  b.addEventListener("click", () => fixPlaytime(g, b));
  return h("div.behind", h("span.ico", icon("warn")),
    h("div.behind-text", h("strong", "Steam's playtime is behind"),
      h("span", T(`Steam shows ${hours(p.local)}, the cloud has ${hours(p.cloud)}`))), b);
}

// ---------- playtime per PC
function pcPlaytime(g) {
  const p = g.playtime;
  if (!p.pcs || !p.pcs.length) return null;
  const total = Math.max(1, ...p.pcs.map((x) => x.minutes), p.untracked || 0);
  const kindIcon = (d) => (d === "Laptop" ? "laptop" : d === "Steam Deck" || d === "Handheld" ? "handheld" : "desktop");
  const row = (ic, name, sub, minutes, title, extra = "") => h("div.pc" + extra, { title },
    h("span.pc-ico", icon(ic)),
    h("div.pc-text", h("div.pc-name", name), sub ? h("div.pc-sub", sub) : null),
    h("b.pc-time", hours(minutes)),
    h("div.bar", h("i", { style: `width:${Math.max(2, Math.round(100 * minutes / total))}%` })));
  const rows = p.pcs.map((pc) => row(kindIcon(pc.device),
    [pc.name, pc.this_pc ? h("span.badge", "this PC") : null],
    [pc.device, pc.os].filter(Boolean).join(" · "), pc.minutes,
    `${plural(pc.sessions, "session")} · last played ${when(pc.last_played)}`));
  if (p.untracked) {
    rows.push(row("info", "Not tracked", "earlier, before gamesync counted per PC", p.untracked,
      "Played before this version of gamesync, or without gamesync in the Launch Options", ".untracked"));
  }
  return h("div.pcs", h("div.label", "Playtime by PC"), ...rows);
}

// ---------- play history (sessions started through gamesync)
const fmtDayLong = new Intl.DateTimeFormat(LOCALE, { weekday: "short", day: "numeric", month: "short" });
const dateOf = (iso) => { const [y, m, d] = iso.split("-").map(Number); return new Date(y, m - 1, d); };
const dur = (min) => (min < 60 ? `${Math.round(min)} min` : hours(min));

function playStats(hist, perGame) {
  const diff = hist.week - hist.prev_week;
  const weekSub = hist.prev_week ? `${diff >= 0 ? "+" : "−"}${dur(Math.abs(diff))} vs last week`
    : hist.week ? "first week counted" : "nothing this week";
  const L = hist.longest;
  const tile = (label, value, sub, title) => h("div.stat", title ? { title } : null,
    h("div.label", label), h("div.value", value), h("div.sub", sub));
  return h("div.stats.play-stats",
    tile("This week", dur(hist.week), weekSub),
    tile("Streak", plural(hist.streak, "day"),
      hist.streak ? (hist.played_today ? "played today" : "play today to keep it") : "no days in a row yet",
      "Days in a row with at least one session"),
    tile("Sessions", String(hist.week_sessions), "this week"),
    tile("Longest session", L ? dur(Math.floor(L.seconds / 60)) : "—",
      L ? (perGame ? fmtDate.format(new Date(L.start * 1000)) : `${L.name} · ${fmtDate.format(new Date(L.start * 1000))}`) : "last 30 days",
      L ? `${L.name}, ${fmtFull.format(new Date(L.start * 1000))}${L.pc ? ` on ${L.pc}` : ""}` : null));
}

// one series (minutes per day), so no legend: the title names it
function playChart(hist, title) {
  const days = hist.days;
  const top = Math.max(1, Math.ceil(Math.max(...days.map((d) => d.minutes)) / 60)) * 60;   // whole hours
  const tip = h("div.ptip", { role: "status" });
  tip.hidden = true;
  const plot = h("div.pplot", h("div.pgrid"));
  for (const d of days) {
    const day = fmtDayLong.format(dateOf(d.date));
    const games = d.games.map((g) => `${g.name} ${dur(g.minutes)}`).join(", ");
    const col = h("div.pcol", {
      tabindex: d.minutes ? "0" : null,
      "aria-label": `${day}: ${d.minutes ? dur(d.minutes) : "not played"}${games && d.games.length > 1 ? ` (${games})` : ""}`,
    }, d.minutes ? h("i", { style: `height:${Math.max(3, 100 * d.minutes / top)}%` }) : null);
    const show = () => {
      tip.replaceChildren(h("div.ptip-head", h("b", d.minutes ? dur(d.minutes) : "Not played"), h("span", day)),
        ...(d.games.length > 1 ? d.games.map((g) => h("div.prow", h("span", g.name), h("b", dur(g.minutes))))
          : d.games.map((g) => h("div.prow", h("span", g.name)))));
      tip.hidden = false;
      const x = col.offsetLeft + col.offsetWidth / 2;
      tip.style.left = `${Math.min(Math.max(x, 90), plot.clientWidth - 90)}px`;
    };
    const hide = () => { tip.hidden = true; };
    col.addEventListener("pointerenter", show);
    col.addEventListener("pointerleave", hide);
    col.addEventListener("focus", show);
    col.addEventListener("blur", hide);
    plot.append(col);
  }
  plot.append(tip);
  return h("div.pchart",
    h("div.pchart-head", h("span", title), h("span.ptop", `${top / 60} h`)),
    plot,
    h("div.paxis", h("span", fmtDate.format(dateOf(days[0].date))), h("span", "Today")));
}

function sessionList(hist, perGame) {
  const all = hist.recent;
  if (!all.length) return null;
  const list = h("div.sessions" + (perGame ? ".per-game" : ""));
  let open = false;
  const more = all.length > 6 ? h("button.linkish", { type: "button" }) : null;
  const fill = () => {
    list.replaceChildren(...all.slice(0, open ? all.length : 6).map((r) => h("div.sess",
      h("time", { title: fmtFull.format(new Date(r.start * 1000)) },
        `${fmtDayLong.format(new Date(r.start * 1000))}, ${fmtTime.format(new Date(r.start * 1000))}`),
      perGame ? null : h("span.sg", { title: r.name }, r.name),
      h("span.sp", r.pc ? `${r.pc}${r.device ? ` · ${r.device}` : ""}` : ""),
      h("b", dur(Math.floor(r.seconds / 60))))));
    if (more) more.textContent = T(open ? "Show fewer" : `Show all ${all.length}`);
  };
  if (more) more.addEventListener("click", () => { open = !open; fill(); });
  fill();
  return h("div.sess-box", h("div.sub-head", "Recent sessions"), list, more);
}

function playView(hist, perGame) {
  if (!hist || !hist.since) {
    return h("div.empty", perGame
      ? "No sessions yet. Play it through gamesync (Launch Options) and each session shows up here."
      : "Play a game through gamesync and your sessions, daily playtime and streaks show up here.");
  }
  return h("div.play" + (perGame ? ".per-game" : ""),
    playStats(hist, perGame),
    h("div.play-main", playChart(hist, "Playtime per day · last 30 days"), sessionList(hist, perGame)));
}

function renderPlay(o) {
  const hist = o.history;
  $("#play-block").hidden = !o.games.length;
  $("#play-sub").textContent = hist && hist.since ? T(`Counted since ${fmtDate.format(new Date(hist.since * 1000))}, for games started through gamesync`) : "";
  $("#play").replaceChildren(playView(hist, false));
}

const initials = (name) => name.split(/\s+/).filter((w) => /\w/.test(w)).slice(0, 2).map((w) => w[0].toUpperCase()).join("");

function renderGames(o) {
  const grid = $("#grid");
  $("#games-count").textContent = o.games.length ? T(plural(o.games.length, "game")) : "";
  if (!o.games.length) {
    grid.replaceChildren(h("div.empty",
      h("div", "No games synced yet. Pick one below and press Set up, or run:"),
      h("code", "gamesync push <APPID>")));
    return;
  }
  grid.replaceChildren(...o.games.map((g) => {
    const s = g.saves;
    const meta = g.state === "elsewhere" ? `Since ${when(g.lock?.time)}` :
      s.cloud_time ? `Synced ${when(s.cloud_time)} · ${s.cloud_host}` : "Not synced yet";
    const card = h("article.card", { tabindex: "0", "aria-label": `${g.name}, ${g.state_text}` },
      h("div", { style: "position:relative" }, artBox(g), stateBadge(g), artRatings(g)),
      h("div.card-body",
        h("h3.card-title", { title: g.name }, g.name, g.hydra?.on ? h("span.hy-tag", { title: T("Hydra's copy is synced too") }, "Hydra") : null),
        statTiles(g),
        h("div.card-foot", h("span.meta", { title: meta }, meta), primaryAction(g, o.steam_running))));
    card.addEventListener("click", () => openDetail(g.app));
    card.addEventListener("keydown", (e) => { if (e.key === "Enter" && e.target === card) openDetail(g.app); });
    return card;
  }));
}

function renderOthers(o) {
  $("#others-block").hidden = !o.others.length;
  $("#others").replaceChildren(...o.others.map((g) => {
    const src = art(g.app, "header", g.art);
    const b = h("button.btn.small", { type: "button" }, icon("wrench"), "Set up");
    if (o.steam_running) { b.disabled = true; b.title = T("Close Steam first: Steam rewrites Launch Options when it exits"); }
    b.addEventListener("click", () => act(g.app, "setup", {}, b));
    return h("div.other",
      h("div.thumb", src ? h("img", { src, alt: "", loading: "lazy" }) : null),
      h("div.name", { title: g.name }, g.name), b);
  }));
}

function renderHydra(o) {
  const list = o.hydra?.others || [];
  $("#hydra-block").hidden = !list.length;
  $("#hydra-others").replaceChildren(...list.map((g) => {
    const src = art(g.app, "header", g.art);
    const b = h("button.btn.small", { type: "button" }, icon("sync"), "Sync");
    b.addEventListener("click", () => act(g.app, "hydra-on", { launcher: "hydra" }, b));
    return h("div.other",
      h("div.thumb", src ? h("img", { src, alt: "", loading: "lazy" }) : h("div.placeholder", initials(g.name))),
      h("div.name", { title: g.name }, g.name), b);
  }));
}

function renderChecks(o) {
  const ok = o.checks.filter((c) => c.level === "ok").length;
  $("#checks-summary").textContent = T(`${ok} of ${o.checks.length} OK`);
  const ic = { ok: "check", warn: "warn", error: "error", info: "info" };
  $("#checks").replaceChildren(...o.checks.map((c) =>
    h("div.check", { dataset: { level: c.level } }, h("span.ico", icon(ic[c.level])),
      h("div", h("div.t", c.title), h("div.d", c.detail)))));
  $("#foot").replaceChildren(...[h("span", `gamesync ${o.version}`), updateFoot(o), langSwitch(), themePick()].filter(Boolean), h("span", `Cloud folder: ${o.remote}`),
    h("span", "Log: ~/.local/state/gamesync/gamesync.log"));
}

async function refresh(force = false) {
  try {
    if (force) await api("/api/refresh", {});
    overview = await api("/api/overview");
    lastLoad = Date.now();
    if (overview.lang && overview.lang !== storedLang()) {
      try { localStorage.setItem(LANG_KEY, overview.lang); } catch (e) { /* private window */ }
      if (gsI18n.pick(overview.lang) !== LANG) { location.reload(); return; }
    }
    renderChips(overview); renderBell(overview); renderAlerts(overview); renderGames(overview); renderPlay(overview); renderOthers(overview); renderHydra(overview); renderChecks(overview);
    renderWelcome(overview);
    tick();
  } catch (e) {
    if (e.message !== "Not signed in") $("#updated").textContent = T("Offline — retrying");
  }
}
function tick() {
  if (!lastLoad) return;
  const s = Math.round((Date.now() - lastLoad) / 1000);
  $("#updated").textContent = T(s < 5 ? "Updated just now" : `Updated ${s < 60 ? s + " s" : Math.floor(s / 60) + " min"} ago`);
}

// ---------- welcome wizard: connect a cloud, then pick games
let wiz = null;          // null = closed; {step, picked, cloud, drawn, result}
let wizPoll = null;

function renderWelcome(o) {
  const box = $("#welcome");
  if (!o.welcome && !wiz) {
    box.hidden = true;
    document.body.classList.remove("wizard");
    return;
  }
  if (!wiz) wiz = { step: null, picked: new Set(), cloud: null, drawn: null, result: "" };
  if (wiz.step !== "done") wiz.step = o.remote ? "games" : "cloud";
  box.hidden = false;
  document.body.classList.add("wizard");
  if (wiz.drawn !== wiz.step) drawWelcome();   // don't redraw on every refresh (keeps ticks/scroll)
}

function closeWizard() {
  wiz = null;
  clearInterval(wizPoll);
  wizPoll = null;
  $("#welcome").hidden = true;
  document.body.classList.remove("wizard");
  refresh(true);
}

function wizHeader() {
  const step = wiz.step;
  const pill = (n, label, state) => h("span" + (state ? "." + state : ""), h("b", state === "done" ? "✓" : n), label);
  return [
    h("h1", step === "done" ? "You're all set" : "Welcome to gamesync"),
    h("p.lead", "Keep your game saves, achievements and playtime the same on every PC. Two quick steps:"),
    h("div.steps",
      pill(1, "Connect a cloud", step === "cloud" ? "now" : "done"),
      pill(2, "Pick your games", step === "games" ? "now" : step === "done" ? "done" : "")),
  ];
}

async function drawWelcome() {
  const box = $("#welcome");
  wiz.drawn = wiz.step;
  let card;
  if (wiz.step === "cloud") card = await cloudCard();
  else if (wiz.step === "games") card = gamesCard(overview);
  else card = doneCard();
  if (!wiz) return;   // closed while loading
  box.replaceChildren(...wizHeader(), card);
}

async function cloudCard() {
  try { wiz.cloud = await api("/api/cloud"); }
  catch (e) { return h("div.wz-card", h("div.wz-err", e.message)); }
  const c = wiz.cloud, st = c.connect || {};
  const card = h("div.wz-card");
  if (!c.rclone) {
    card.append(h("h2", "One thing is missing"),
      h("div.wz-err", "rclone (the program gamesync uses to talk to the cloud) isn't installed. Run the gamesync installer again; it installs it for you."));
    return card;
  }
  if (st.status === "waiting") {
    const cancel = h("button.btn.small", { type: "button" }, "Cancel");
    cancel.addEventListener("click", () => run(cancel, async () => { await api("/api/cloud/cancel", {}); redrawCloud(); }));
    card.append(h("h2", st.signed_in ? "Signed in!" : `Sign in to ${st.label}`),
      h("div.wz-wait", h("span.spin"),
        st.signed_in ? h("div.grow", `Finishing the connection to ${st.label}… this takes a few seconds.`) :
        h("div.grow",
          h("div", `A browser tab opened for you to sign in to ${st.label}. Sign in, allow access, then come back here.`),
          st.url ? h("div", { style: "margin-top:6px" }, "No tab? ",
            h("a", { href: st.url, target: "_blank", rel: "noopener" }, "Open the sign-in page")) : null)),
      h("div.wz-row", h("span.grow.wz-note", "This page moves on by itself when you're done."), cancel));
    startCloudPoll();
    return card;
  }
  card.append(h("h2", "Where should gamesync keep your saves?"),
    h("p", "Pick a cloud you already have. A browser tab opens so you can sign in. Your saves go into a folder called GameSync there; they're small, so the free space is plenty."));
  if (st.status === "error") card.append(h("div.wz-err", `That didn't work: ${st.error}`));
  const subs = { drive: "Sign in with Google", onedrive: "Sign in with Microsoft", dropbox: "Sign in with Dropbox" };
  card.append(h("div.clouds", ...c.clouds.map((cl) => {
    const b = h("button.cloud", { type: "button" }, h("b", cl.label), h("span", subs[cl.id] || "Sign in"),
      cl.id === "drive" ? h("span.tag", "Recommended") : null);
    b.addEventListener("click", () => run(b, async () => {
      wiz.cloud.connect = await api("/api/cloud/connect", { cloud: cl.id });
      redrawCloud();
    }));
    return b;
  })));
  if (c.remotes.length) {
    card.append(h("p", { style: "margin-top:4px" }, "Or use a cloud that's already connected on this PC:"),
      h("div.pick", ...c.remotes.map((r) => {
        const use = h("button.btn.small", { type: "button" }, "Use this");
        use.addEventListener("click", () => run(use, async () => {
          const res = await api("/api/cloud/use", { remote: r.name });
          toast(res.message);
          await refresh(true);
        }));
        return h("label", h("span.name", `${r.name}`, h("span.muted", { style: "font-weight:400" }, ` · ${r.label}`)), use);
      })));
  }
  return card;
}

function redrawCloud() { if (wiz && wiz.step === "cloud") drawWelcome(); }

function startCloudPoll() {
  if (wizPoll) return;
  wizPoll = setInterval(async () => {
    if (!wiz || wiz.step !== "cloud") { clearInterval(wizPoll); wizPoll = null; return; }
    let c;
    try { c = await api("/api/cloud"); } catch { return; }
    const before = wiz.cloud?.connect || {}, now = c.connect || {};
    if (now.status === "waiting" && now.url === before.url && !!now.signed_in === !!before.signed_in) return;
    clearInterval(wizPoll); wizPoll = null;
    if (now.status === "done") { toast(`${now.label} connected`); await refresh(true); }
    else redrawCloud();
  }, 1000);
}

function gamesCard(o) {
  const card = h("div.wz-card");
  const synced = o.games.filter((g) => g.configured);
  const choices = [...o.games.filter((g) => !g.configured && g.installed), ...o.others];
  card.append(h("h2", "Pick the games to sync"),
    h("p", "gamesync adds itself to each game's Launch Options in Steam. Then it brings your latest saves right before the game starts, and uploads them right after it closes."));
  if (!choices.length && !synced.length) {
    card.append(h("div.empty", "No installed Steam games found. Install a game in Steam, then come back."));
    return card;
  }
  const list = h("div.pick");
  const btn = h("button.btn.primary", { type: "button" });
  const update = () => {
    const n = wiz.picked.size;
    btn.disabled = !n;
    btn.textContent = !n ? "Pick at least one game" :
      (overview.steam_running ? `Close Steam and set up ${plural(n, "game")}` : `Set up ${plural(n, "game")}`);
  };
  for (const g of synced) {
    const src = art(g.app, "header", g.art);
    list.append(h("label", { style: "cursor:default" }, h("input", { type: "checkbox", checked: true, disabled: true }),
      h("div.thumb", src ? h("img", { src, alt: "", loading: "lazy" }) : null),
      h("span.name", { title: g.name }, g.name), h("span.note", "Already synced")));
  }
  const boxes = [];
  for (const g of choices) {
    const src = art(g.app, "header", g.art);
    const cb = h("input", { type: "checkbox", checked: wiz.picked.has(g.app) });
    cb.addEventListener("change", () => { cb.checked ? wiz.picked.add(g.app) : wiz.picked.delete(g.app); update(); });
    boxes.push([cb, g.app]);
    list.append(h("label", cb, h("div.thumb", src ? h("img", { src, alt: "", loading: "lazy" }) : null),
      h("span.name", { title: g.name }, g.name)));
  }
  const all = h("button.linkish", { type: "button" }, "Select all");
  all.addEventListener("click", () => { boxes.forEach(([cb, app]) => { cb.checked = true; wiz.picked.add(app); }); update(); });
  const skip = h("button.linkish", { type: "button" }, "Skip for now");
  skip.addEventListener("click", () => run(skip, async () => { await api("/api/welcome/skip", {}); closeWizard(); }));
  btn.addEventListener("click", async () => {
    const r = await run(btn, () => api("/api/setup-games", { apps: [...wiz.picked], restart_steam: true }));
    if (r) { wiz.step = "done"; wiz.result = r.message; drawWelcome(); }
  });
  update();
  if (!choices.length) {   // everything installed is already synced: nothing to pick
    const finish = h("button.btn.primary", { type: "button" }, "Finish");
    finish.addEventListener("click", () => run(finish, async () => { await api("/api/welcome/skip", {}); closeWizard(); }));
    card.append(list, h("div.wz-note", "All your installed games are already synced."),
      h("div.wz-row", h("span.grow"), finish));
    return card;
  }
  card.append(h("div.wz-row", h("span.grow.muted", plural(choices.length, "game") + " to pick from"), all), list);
  if (overview.steam_running) {
    card.append(h("div.wz-note", "Steam needs to be closed to change Launch Options. It closes for a moment and opens again by itself."));
  }
  card.append(h("div.wz-row", skip, h("span.grow"), btn));
  return card;
}

function doneCard() {
  const go = h("button.btn.primary", { type: "button" }, "Go to the dashboard");
  go.addEventListener("click", closeWizard);
  return h("div.wz-card.wz-done",
    h("h2", "Done!"),
    h("p", { style: "white-space:pre-line" }, wiz.result),
    h("ul",
      h("li", h("b", "Play as usual. "), "gamesync brings your latest saves before a game starts and uploads them when it closes."),
      h("li", h("b", "On your other PC: "), "install gamesync, sign in to the same cloud account and pick the same games."),
      h("li", h("b", "Something wrong? "), "The dashboard shows what's going on and keeps backups of your saves.")),
    h("div.wz-row", h("span.grow"), go));
}

// ---------- rendering: detail
async function openDetail(app, keepTab = false) {
  const dlg = $("#detail");
  openApp = app;
  if (!keepTab) detailTab = "timeline";
  if (!dlg.open) {
    dlg.replaceChildren(h("div.hero"), h("div.detail-body", h("div.muted", "Loading…")));
    dlg.showModal();
  }
  let g;
  try { g = await api(`/api/games/${app}`); } catch (e) { toast(e.message, true); return; }
  if (openApp !== app) return;
  const heroSrc = art(app, "hero", g.art) || art(app, "header", g.art);
  const logoSrc = art(app, "logo", g.art);
  const close = h("button.btn.small.close", { type: "button", "aria-label": "Close" }, icon("x"));
  close.addEventListener("click", () => dlg.close());
  const hero = h("div.hero", heroSrc ? h("img.bg", { src: heroSrc, alt: "" }) : null,
    logoSrc ? h("img.logo", { src: logoSrc, alt: g.name }) : h("div.title-fallback", g.name), close);

  const steamOpen = overview?.steam_running;
  const btn = (label, ic, action, opts = {}) => {
    const b = h("button.btn" + (opts.cls || ""), { type: "button" }, icon(ic), label);
    if (opts.disabled) { b.disabled = true; b.title = T(opts.disabled); }
    b.addEventListener("click", async () => {
      if (opts.confirm && !(await confirmBox(...opts.confirm))) return;
      act(app, action, opts.body || {}, b);
    });
    return b;
  };
  const busyHere = g.state === "playing" ? "The game is running on this PC" : null;
  const actions = h("div.actions",
    btn("Upload", "up", "push", { cls: ".primary", disabled: busyHere }),
    btn("Download", "down", "pull", {
      disabled: busyHere,
      confirm: g.state === "changed" || g.state === "conflict" ? ["Download from the cloud?",
        "This PC has save changes that are not in the cloud. They are backed up on this PC first, then replaced by the cloud saves.", "Download"] : null,
      body: { force: true },
    }),
    g.configured ? null : btn("Set up Launch Options", "wrench", "setup", {
      cls: ".wide", disabled: steamOpen ? "Close Steam first: Steam rewrites Launch Options when it exits" : null,
    }),
    g.lock ? btn("Remove lock", "lock", "unlock", {
      cls: ".wide.danger",
      confirm: ["Remove the lock?", `Locked by ${g.lock.host} since ${when(g.lock.time)}. Only do this if that PC crashed or is off.`, "Remove lock", true],
    }) : null);
  const remove = h("button.btn.small.wide.subtle-danger", { type: "button" }, icon("trash"), "Remove from gamesync");
  if (busyHere) { remove.disabled = true; remove.title = T(busyHere); }
  remove.addEventListener("click", () => removeGame(g, remove));
  actions.append(remove);

  const s = g.saves;
  const info = h("div.kv",
    h("div", "Status: ", h("b", g.state_text)),
    h("div", "Cloud: ", h("b", s.cloud_rev ? `rev ${s.cloud_rev}` : "nothing yet"),
      s.cloud_time ? ` · ${when(s.cloud_time)} from ${s.cloud_host}` : ""),
    h("div", "This PC last saw: ", h("b", s.seen_rev != null ? `rev ${s.seen_rev}` : "—")),
    h("div", "Launch Options: ", g.launch_options ? h("code", g.launch_options) : h("b", "empty")),
    g.configured ? null : h("div.hint", "Needs: ", h("code", g.suggested_launch_options)),
    h("div", "Save folder: ", h("code", s.folder)));

  const side = h("div.side", h("div", stateBadge(g)), statTiles(g), steamBehind(g), pcPlaytime(g), ratings(g), actions,
    hydraBox(g), info);

  const tabs = h("div.tabs", { role: "tablist" });
  const panel = h("div.panel");
  const tabDefs = [["timeline", `Saves & history`], ["achievements", `Achievements ${g.achievements.total ? `(${Math.max(g.achievements.local, g.achievements.cloud)}/${g.achievements.total})` : ""}`],
    ["play", "Play history"], ...(g.launch_tips ? [["launch", "Launch options"]] : [])];
  for (const [id, label] of tabDefs) {
    const t = h("button.tab", { type: "button", role: "tab", "aria-selected": String(detailTab === id) }, label);
    t.addEventListener("click", () => { detailTab = id; openDetail(app, true); });
    tabs.append(t);
  }
  const choice = choiceBox(g);
  if (choice) panel.append(choice);
  panel.append(...(detailTab === "timeline" ? timeline(g) : detailTab === "play" ? [playView(g.history, true)]
    : detailTab === "launch" ? launchTips(g) : achievements(g)).filter((x) => x != null));
  dlg.replaceChildren(hero, h("div.detail-body", side, h("div", tabs, panel)));
}

// Hydra Launcher's copy of the game on this PC (same cloud folder: one game, two places)
function hydraBox(g) {
  const x = g.hydra;
  if (!x) return null;
  const via = { launcher: "hydra" };
  const head = h("div.hy-head", h("span.hy-tag", "Hydra"), h("b", "Hydra's copy"));
  if (!x.on) {
    const on = h("button.btn.small.primary", { type: "button" }, icon("sync"), "Sync Hydra's copy too");
    on.addEventListener("click", async () => {
      if (!(await confirmBox("Sync Hydra's copy too?",
        "gamesync keeps the copy of this game in Hydra Launcher in step with Steam's and your other PCs: it gets the newest saves "
        + "and achievements while the game is closed, and what you do in Hydra is uploaded when you close it. If both have "
        + "different progress, gamesync asks which to keep (the other is kept as a backup).", "Sync it"))) return;
      act(g.app, "hydra-on", via, on);
    });
    if (!x.prefix)
      return h("div.hydra", head, h("div.muted", "In Hydra's library, not installed in Hydra on this PC."), hydraTime(g, x));
    return h("div.hydra", head, h("div.muted", "Hydra Launcher has this game too, not synced yet."), hydraTime(g, x), on);
  }
  const busy = x.state === "playing" ? "The game is running in Hydra" : null;
  const b = (label, ic, action, opts = {}) => {
    const el = h("button.btn.small" + (opts.cls || ""), { type: "button" }, icon(ic), label);
    if (opts.disabled) { el.disabled = true; el.title = T(opts.disabled); }
    el.addEventListener("click", async () => {
      if (opts.confirm && !(await confirmBox(...opts.confirm))) return;
      act(g.app, action, { ...via, ...(opts.body || {}) }, el);
    });
    return el;
  };
  const noPrefix = x.state === "not-set-up" ? "Start the game once in Hydra first" : null;
  const off = h("button.linkish", { type: "button" }, "Stop syncing Hydra's copy");
  off.addEventListener("click", async () => {
    if (await confirmBox("Stop syncing Hydra's copy?", "Nothing is deleted: Hydra's saves and the cloud stay as they are. gamesync just stops keeping Hydra's copy in step on this PC.", "Stop syncing"))
      act(g.app, "hydra-off", via, off);
  });
  return h("div.hydra", head,
    h("div.kv",
      h("div", "Status: ", h("b", x.state_text)),
      h("div", "Saves: ", h("b", x.files ? `${plural(x.files, "file")} · ${bytes(x.bytes)}` : "none yet")),
      h("div", "Achievements in Hydra: ", h("b", String(x.achievements))),
      h("div", "Last saw: ", h("b", x.seen_rev != null ? `rev ${x.seen_rev}` : "—")),
      h("div", "Save folder: ", h("code", x.folder))),
    h("div.actions",
      b("Upload", "up", "push", { disabled: busy || noPrefix }),
      b("Download", "down", "pull", {
        disabled: busy || noPrefix, body: { force: true },
        confirm: x.state === "changed" || x.state === "conflict" ? ["Download into Hydra's copy?",
          "Hydra's copy has save changes that are not in the cloud. They are backed up on this PC first, then replaced by the cloud saves.", "Download"] : null,
      })),
    hydraTime(g, x),
    off);
}

// Hydra's own playtime counter (in its library) next to gamesync's: move the bigger one over
function hydraTime(g, x) {
  const pt = x.playtime;
  if (!pt) return null;
  const hm = (m) => (m >= 60 ? `${Math.floor(m / 60)} h ${m % 60} min` : `${m} min`);
  if (pt.error) return h("div.hy-time", h("div.muted", pt.error));
  const row = h("div.hy-time",
    h("div", "Playtime in Hydra: ", h("b", hm(pt.minutes)), h("span.muted", " · gamesync: "), h("b", hm(pt.ours))));
  const btn = (label, action, title, text) => {
    const el = h("button.btn.small", { type: "button" }, icon("sync"), label);
    if (pt.open) { el.disabled = true; el.title = T("Close Hydra first"); }
    el.addEventListener("click", async () => {
      if (!(await confirmBox(title, text, label))) return;
      act(g.app, action, { launcher: "hydra" }, el);
    });
    return el;
  };
  if (pt.ours > pt.minutes)
    row.appendChild(btn("Send to Hydra", "hydra-time-send", "Send the playtime to Hydra?",
      `Hydra's library shows ${hm(pt.minutes)} for this game. gamesync writes ${hm(pt.ours)} there (Steam's and the cloud's). Hydra has to be closed; its library is backed up first.`));
  else if (pt.minutes > pt.ours)
    row.appendChild(btn("Bring to gamesync", "hydra-time-bring", "Bring Hydra's playtime?",
      `The cloud gets ${hm(pt.minutes)} from Hydra (now ${hm(pt.ours)}). Then "Fix in Steam" puts it in Steam too.`));
  else row.appendChild(h("div.muted", "Same in both"));
  if (pt.open && pt.minutes !== pt.ours) row.appendChild(h("div.muted", "Close Hydra to change it."));
  return row;
}

// "both changed" and "upload held": the player decides, nothing is overwritten before that
function choiceBox(g) {
  const s = g.saves;
  const host = s.cloud_host || "another PC";
  const choose = (label, ic, action, opts = {}) => {
    const b = h("button.btn" + (opts.cls || ""), { type: "button" }, icon(ic), label);
    b.addEventListener("click", async () => {
      if (opts.confirm && !(await confirmBox(...opts.confirm))) return;
      act(g.app, action, opts.body || {}, b);
    });
    return b;
  };
  if (g.state === "conflict") {
    const c = g.conflict || {};
    if (c.via && (c.via !== "steam" || c.here !== "this PC")) {   // Steam and Hydra on this PC, or Hydra and another PC
      const body = c.via === "steam" ? {} : { launcher: c.via };
      return h("div.choice.error",
        h("div.text", h("strong", "Which saves do you want to keep?"),
          h("span", `The saves changed in ${c.here} and in ${c.there} since the last sync. ` +
            "Pick one. The other one is kept as a backup in the cloud, so you can go back."),
          s.waiting ? h("span.waiting", "The game is waiting for your choice.") : null),
        h("div.buttons",
          choose(`Use the saves from ${c.there}`, "down", "keep-cloud", { cls: ".primary", body }),
          choose(`Keep the saves from ${c.here}`, "up", "keep-local", { body })));
    }
    return h("div.choice.error",
      h("div.text", h("strong", "Which saves do you want to keep?"),
        h("span", `The saves changed on this PC and on ${host} since the last sync. ` +
          "Pick one. The other one is kept as a backup in the cloud, so you can go back."),
        s.waiting ? h("span.waiting", "The game is waiting for your choice.") : null),
      h("div.buttons",
        choose(`Use the cloud saves (${host})`, "down", "keep-cloud", { cls: ".primary" }),
        choose("Keep this PC's saves", "up", "keep-local")));
  }
  if (g.state === "held") {
    return h("div.choice",
      h("div.text", h("strong", "Upload held: save files are missing here"),
        h("span", `This PC has ${plural(s.files, "save file")}, the cloud has ${s.cloud_files}. ` +
          "Uploading would delete them in the cloud too, so gamesync waits for you.")),
      h("div.buttons",
        choose("Download the cloud saves", "down", "pull", { cls: ".primary", body: { force: true } }),
        choose("Upload anyway", "up", "push", {
          body: { force: true },
          confirm: ["Upload anyway?", `The cloud saves become this PC's ${plural(s.files, "file")} on all your PCs. ` +
            "The cloud saves you have now are backed up first.", "Upload anyway", true],
        })));
  }
  return null;
}

function shotImg(g, name) {
  if (name) return h("img", { src: `/api/games/${g.app}/shot/${encodeURIComponent(name)}`, alt: "", loading: "lazy" });
  const src = art(g.app, "header", g.art) || art(g.app, "hero", g.art);
  return src ? h("img", { src, alt: "", loading: "lazy", style: "filter:grayscale(.5) brightness(.7)" }) : null;
}

// ---------- other save folders (Ludusavi's list): shown, synced only after "Sync these too"
async function setSaveFinder(on, app) {
  const r = await run(null, () => api("/api/settings/save-finder", { on }));
  if (r) toast(r.message);
  if (app) openDetail(app, true);
}

function extraSaves(g, x = g.extra_saves, launcher = "steam") {
  if (!x) return null;
  const via = launcher === "steam" ? {} : { launcher };
  const head = h("div.sub-head", launcher === "hydra" ? "Other save folders · in Hydra" : "Other save folders");
  const kids = [head];
  const syncedNow = new Set(x.synced);
  const rows = [];
  const picks = [];
  const listed = x.enabled && x.ready ? x.found : x.found.filter((f) => f.synced);
  const seen = x.seen || [];
  if (x.enabled && !x.ready) kids.push(h("div.muted", "Looking up where this game keeps its saves…"));
  for (const f of [...listed, ...seen]) {
    const size = f.missing ? "not on this PC yet · comes with the next download"
      : `${plural(f.files, "file")} · ${bytes(f.bytes)}`;
    const box = h("input", { type: "checkbox", disabled: !f.ok, "aria-label": f.label });
    // nothing synced yet: tick what the list knows, and what looks like saves
    box.checked = f.ok && (syncedNow.size ? syncedNow.has(f.key) : (!f.seen || f.likely));
    if (f.ok) picks.push([f.key, box]);
    const from = f.seen ? (f.likely ? "the game saved here while you played" : "the game wrote here while you played") : null;
    rows.push(h("label.xrow" + (f.ok ? "" : ".off"),
      box,
      h("div.xtext", h("code", { title: f.label }, f.label),
        h("div.xsub", f.ok ? size : f.why, from ? ` · ${T(from)}` : "")),
      f.synced ? h("span.badge", "synced") : null));
  }
  if (rows.length) kids.push(h("div.xlist", ...rows));
  else if (x.ready || !x.enabled) {
    kids.push(h("div.muted", "None found yet. gamesync looks again after you play. If you know where the game saves, add the folder below."));
  }
  if (x.registry) {
    kids.push(h("div.xnote", "This game also keeps something in the Windows registry. gamesync can't sync that part."));
  }
  if (picks.length) {
    const label = syncedNow.size ? "Save changes" : "Sync these too";
    const btn = h("button.btn.small" + (syncedNow.size ? "" : ".primary"), { type: "button" }, label);
    const refreshBtn = () => {
      const keys = picks.filter(([, b]) => b.checked).map(([k]) => k);
      const same = keys.length === syncedNow.size && keys.every((k) => syncedNow.has(k));
      btn.disabled = syncedNow.size ? same : !keys.length;
    };
    picks.forEach(([, b]) => b.addEventListener("change", refreshBtn));
    refreshBtn();
    btn.addEventListener("click", async () => {
      const keys = picks.filter(([, b]) => b.checked).map(([k]) => k);
      if (!syncedNow.size && !(await confirmBox("Sync these folders too?",
        `gamesync will upload ${plural(keys.length, "folder")} now and keep ${keys.length === 1 ? "it" : "them"} in step on all your PCs, `
        + "with backups like your other saves.", "Sync them"))) return;
      await act(g.app, "extra", { keys, ...via }, btn);
    });
    const actions = [btn];
    if (syncedNow.size) {
      const stop = h("button.linkish", { type: "button" }, "Stop syncing these");
      stop.addEventListener("click", async () => {
        if (!(await confirmBox("Stop syncing these folders?",
          "They stay on this PC and in the cloud. gamesync just stops keeping them in step.", "Stop syncing"))) return;
        await act(g.app, "extra", { keys: [], ...via }, stop);
      });
      actions.push(stop);
    }
    kids.push(h("div.xactions", ...actions));
  }
  // a folder the player knows about
  const input = h("input.xadd-path", { type: "text", spellcheck: "false", "aria-label": "Folder to sync",
    placeholder: T("Folder path, e.g. C:\\Users\\steamuser\\Documents\\My Game\\Saves") });
  const add = h("button.btn.small", { type: "button" }, "Add folder");
  const sync = () => { add.disabled = !input.value.trim(); };
  input.addEventListener("input", sync);
  input.addEventListener("keydown", (e) => { if (e.key === "Enter" && !add.disabled) add.click(); });
  sync();
  add.addEventListener("click", async () => {
    if (!(await confirmBox("Sync this folder too?",
      "gamesync uploads it now and keeps it in step on all your PCs, with backups like your other saves. "
      + (launcher === "hydra" ? "It must be inside this game's folder in Hydra (its Wine prefix)."
        : "It must be inside this game's Proton folder or game folder."), "Sync it"))) return;
    await act(g.app, "extra", { add: input.value, ...via }, add);
  });
  kids.push(h("div.xadd", input, add));
  const foot = [];
  if (x.enabled) {
    const off = h("button.linkish", { type: "button" }, "Turn off");
    off.addEventListener("click", () => setSaveFinder(false, g.app));
    foot.push("Save locations from ",
      h("a", { href: "https://github.com/mtkennerly/ludusavi-manifest", target: "_blank", rel: "noopener noreferrer" }, "Ludusavi"),
      " (PCGamingWiki) and from what the game wrote while you played · ", off);
  } else {
    const on = h("button.linkish", { type: "button" }, "Turn on the save list");
    on.addEventListener("click", () => setSaveFinder(true, g.app));
    foot.push("Ludusavi's save list is off. ", on);
  }
  kids.push(h("div.rates-foot", ...foot));
  return h("div.extra", ...kids);
}

// ---------- launch option tips (ProtonDB reports from players with the same kind of GPU)
async function setLaunchTips(on, app) {
  const r = await run(null, () => api("/api/settings/launch-tips", { on }));
  if (r) toast(r.message);
  if (app) openDetail(app, true);
}

let tipsTimer = null;
function launchTips(g) {
  const x = g.launch_tips;
  if (!x) return [h("div.muted", "Install the game to see launch option tips.")];
  const foot = (...more) => {
    const off = h("button.linkish", { type: "button" }, "Turn off");
    off.addEventListener("click", () => setLaunchTips(false, g.app));
    return h("div.rates-foot", "From ",
      h("a", { href: "https://www.protondb.com/app/" + g.app, target: "_blank", rel: "noopener noreferrer" }, "ProtonDB"),
      " reports (ODbL) · tips from other players, not guarantees · ", ...more, off);
  };
  if (!x.enabled) {
    const on = h("button.linkish", { type: "button" }, "Turn them on");
    on.addEventListener("click", () => setLaunchTips(true, g.app));
    return [h("div.extra", h("div.sub-head", "Launch option tips"),
      h("div.muted", "Launch option tips are off. ", on))];
  }
  if (x.failed) {
    return [h("div.extra", h("div.sub-head", "Launch option tips"),
      h("div.muted", "Couldn't download ProtonDB's reports. gamesync tries again in a few hours."), foot())];
  }
  if (!x.ready) {
    clearTimeout(tipsTimer);
    tipsTimer = setTimeout(() => { if (openApp === g.app && detailTab === "launch") openDetail(g.app, true); }, 5000);
    return [h("div.extra", h("div.sub-head", "Launch option tips"),
      h("div.muted", "Getting ProtonDB's reports… This is a download of about 70 MB, once a month."))];
  }
  const out = [];
  const current = h("div.kv", h("div", "Now: ", x.current ? h("code", x.current) : h("b", "empty")));
  if (!x.reports) {
    out.push(h("div.extra", h("div.sub-head", "Launch option tips"),
      h("div.muted", "No ProtonDB reports for this game from the last 2 years."), current, foot()));
    return out;
  }
  const kids = [h("div.sub-head", `What players with ${x.gpu_label} use`),
    h("div.muted", `${x.working} of ${plural(x.reports, "report")} say the game works · ${x.with_options} of them changed the launch options`)];
  if (x.model) kids.push(h("div.xsub", `Your GPU: ${x.model}`));
  if (x.my_gpu && x.gpu === "all") {
    kids.push(h("div.xsub", `Few reports from ${x.my_gen || x.my_gpu} players, so these come from all players.`));
  } else if (x.my_gen && x.gpu_label !== x.my_gen) {
    kids.push(h("div.xsub", `Few reports from ${x.my_gen} players, so these come from all ${x.gpu_label} players.`));
  }
  if (x.anticheat) {
    kids.push(h("div.xnote", "Players say anti-cheat blocks part of this game (often online play). Launch options can't fix that."));
  }
  const picks = [];   // [token, checkbox, group, in use now]
  const rows = [];
  for (const grp of x.groups) {
    const alt = grp.length > 1;
    for (const c of grp) {
      const box = h("input", { type: "checkbox", disabled: !c.in_use && !c.ok, "aria-label": c.token });
      box.checked = c.in_use;
      if (c.in_use || c.ok) picks.push([c.token, box, c.group, c.in_use]);
      const sub = c.in_use ? "Uncheck to take it out."
        : !c.ok ? c.why
        : c.other_value_in_use ? "You use another value now; this one replaces it."
        : alt ? "Players disagree on this one: pick one value at most." : null;
      rows.push(h("label.xrow" + (c.ok || c.in_use ? "" : ".off"),
        box,
        h("div.xtext", h("code", { title: c.token }, c.token),
          h("div.xsub", c.explain), sub ? h("div.xsub.warnish", sub) : null),
        c.in_use ? h("span.badge", "in use") : h("span.tip-count", plural(c.count, "player"))));
    }
  }
  if (!rows.length) {
    kids.push(h("div.muted", `No launch options stand out: most players with ${x.gpu_label} run it without changes.`), current, foot());
    out.push(h("div.extra", ...kids));
    return out;
  }
  kids.push(h("div.xlist", ...rows));
  const preview = h("code.tip-preview", x.current || "—");
  const add = h("button.btn.small.primary", { type: "button" }, "Save Launch Options");
  const chosen = () => picks.filter(([, b, , used]) => b.checked && !used).map(([t]) => t);
  const dropped = () => picks.filter(([, b, , used]) => !b.checked && used).map(([t]) => t);
  let seq = 0;
  const update = async () => {
    const tokens = chosen(), remove = dropped();
    add.disabled = !tokens.length && !remove.length;
    if (add.disabled) { preview.textContent = x.current || "—"; return; }
    const mine = ++seq;
    try {
      const r = await api(`/api/games/${g.app}/launch-options`, { tokens, remove, preview: true });
      if (mine === seq) preview.textContent = r.options || "—";
    } catch (e) { if (mine === seq) preview.textContent = e.message; }
  };
  for (const [token, box, group] of picks) {
    box.addEventListener("change", () => {
      if (box.checked && token.includes("=")) {   // one value per setting
        for (const [t2, b2, g2] of picks) if (g2 === group && t2 !== token) b2.checked = false;
      }
      update();
    });
  }
  add.disabled = true;
  add.addEventListener("click", async () => {
    const tokens = chosen(), remove = dropped();
    const steamOpen = overview?.steam_running;
    if (!(await confirmBox("Change the Launch Options?",
      `${g.name} will start with:\n${preview.textContent}`
      + (steamOpen ? "\n\nSteam closes and opens again to save them." : "")
      + "\n\nIf the game gets worse, uncheck the option here again.", "Change"))) return;
    const r = await run(add, () => api(`/api/games/${g.app}/launch-options`, { tokens, remove, restart_steam: true }));
    if (!r) return;
    toast(r.message.split("\n").map((l) => l.charAt(0).toUpperCase() + l.slice(1)).join("\n"));
    openDetail(g.app, true);
  });
  kids.push(h("div.kv", h("div", "Now: ", x.current ? h("code", x.current) : h("b", "empty")),
    h("div", "After: ", preview)));
  kids.push(h("div.xactions", add));
  kids.push(foot());
  out.push(h("div.extra", ...kids));
  return out;
}

function timeline(g) {
  const out = [];
  const s = g.saves;
  if (s.cloud_rev) {
    out.push(h("div.tl.current",
      h("div.shot", shotImg(g, g.current_shot)),
      h("div", h("div.what", `Current saves · rev ${s.cloud_rev}`, h("span.badge", "in cloud")),
        h("div.when", `${s.cloud_time ? fmtFull.format(new Date(s.cloud_time * 1000)) : ""} · from ${s.cloud_host || "?"}${s.cloud_via === "hydra" ? " (Hydra)" : ""}`)),
      h("div")));
  }
  const busy = g.state === "playing" || g.lock;
  for (const b of g.backup_list) {
    const restore = h("button.btn.small.go", { type: "button" }, icon("restore"), "Restore");
    restore.addEventListener("click", async () => {
      const ok = await confirmBox("Restore these saves?",
        `Saves backed up ${fmtFull.format(new Date(b.time * 1000))}${b.rev ? ` (rev ${b.rev})` : ""} become the current saves on all your PCs.\n\n` +
        `Your current saves (rev ${s.cloud_rev}) are backed up first, so you can go back.`, "Restore");
      if (ok) act(g.app, "restore", { backup: b.name, ...(!g.installed && g.hydra?.on ? { launcher: "hydra" } : {}) }, restore);
    });
    if (busy) { restore.disabled = true; restore.title = T("Close the game first"); }
    const same = !b.named && b.rev && b.rev === s.cloud_rev;   // copy of what is already current
    let title = b.rev ? `Backup of rev ${b.rev}` : "Backup", badge = same ? h("span.badge", "same as current") : null;
    if (b.kept) {
      title = b.rev ? `Kept: rev ${b.rev} from ${b.host}` : `Kept: saves from ${b.host}`;
      badge = h("span.badge", { title: T("Kept when you chose between two versions. Not removed with the other backups.") }, "kept");
    } else if (b.named) {
      title = document.createTextNode(b.label);   // the player's own words: not translated
      badge = h("span.badge.named", { title: T("A backup you named. gamesync never deletes it; you can.") }, "named");
    }
    const sub = [fmtFull.format(new Date(b.time * 1000))];
    if (b.named && b.host) sub.push(b.source === "cloud" ? `cloud saves${b.rev ? ` (rev ${b.rev})` : ""}` : `saves from ${b.host}`);
    const buttons = h("div.tl-buttons", same ? null : restore);
    if (b.kept || b.named) {
      const del = h("button.btn.small.subtle-danger", { type: "button", "aria-label": "Delete this backup", title: "Delete this backup" }, icon("trash"));
      del.addEventListener("click", async () => {
        if (await confirmBox("Delete this backup?", `${b.named ? `"${b.label}"` : title} will be deleted from the cloud. This can't be undone.`, "Delete", true))
          act(g.app, "delete-backup", { backup: b.name }, del);
      });
      buttons.append(del);
    }
    out.push(h("div.tl" + (b.named ? ".named" : ""),
      h("div.shot", shotImg(g, b.shot)),
      h("div", h("div.what", title, badge), h("div.when", sub.join(" · "))),
      buttons));
  }
  if (!out.length) out.push(h("div.empty", "No saves in the cloud yet."));
  const extra = extraSaves(g);
  const hx = g.hydra?.on ? extraSaves(g, g.hydra.extra_saves, "hydra") : null;
  const list = [extra, hx, backupNow(g, busy), h("div.timeline", ...out)].filter(Boolean);
  if (g.events.length) {
    list.push(h("div.sub-head", "Activity on this PC"),
      h("div.events", ...g.events.map((e) => h("div.ev", h("time", when(e.time)), h("span", e.text)))));
  }
  return list;
}

// "Back up now" with a name: kept until you delete it
function backupNow(g, busy) {
  if (!g.saves.files && !g.saves.cloud_rev) return null;
  const input = h("input", { type: "text", maxlength: "60", placeholder: "Name it, like: before the final boss",
    "aria-label": "Backup name" });
  const btn = h("button.btn.small.primary", { type: "button" }, icon("up"), "Back up now");
  const go = () => {
    const label = input.value.trim();
    if (!label) { input.focus(); toast("Give the backup a name", true); return; }
    act(g.app, "backup", { label }, btn);
  };
  btn.addEventListener("click", go);
  input.addEventListener("keydown", (e) => { if (e.key === "Enter") go(); });
  if (busy) { btn.disabled = input.disabled = true; btn.title = T("Close the game first"); }
  return h("div.backup-now", input, btn,
    h("div.hint", g.saves.files ? "Backs up the saves on this PC. gamesync never deletes named backups."
      : "Backs up the cloud saves. gamesync never deletes named backups."));
}

let achSort = "recent";
const ACH_SORTS = [["recent", "Recent"], ["common", "Most common"], ["rare", "Rarest"]];
const achPct = (p) => (p < 10 ? decimal(p.toFixed(1)) : Math.round(p)) + "%";

function achRow(g, a) {
  const secret = a.hidden && !a.unlocked;
  const ic = a.unlocked ? a.icon : secret ? null : a.icon_gray;   // no spoilers
  return h("div.ach" + (a.unlocked ? "" : ".locked"),
    ic ? h("img", { src: `/api/games/${g.app}/icon/${ic}`, alt: "", loading: "lazy" }) : h("div.noicon", "?"),
    h("div", { style: "min-width:0" },
      h("div.n", { title: secret ? "Hidden achievement" : a.name }, secret ? "Hidden achievement" : a.name),
      h("div.s" + (a.unlocked ? ".ok" : ""), { title: a.desc },
        a.unlocked ? `Unlocked ${a.time ? when(a.time) : ""}` : (secret ? "Keep playing to find out" : a.desc || "Locked"))),
    a.percent != null ? h("div.pct" + (a.percent < 10 ? ".rare" : ""),
      { title: `${a.percent}% of players have this${a.percent < 10 ? " (rare)" : ""}` }, achPct(a.percent)) : null);
}

function sortedAchs(all) {
  if (achSort === "recent") return all;   // the server's order: newest unlocks first, then locked
  const dir = achSort === "common" ? -1 : 1;
  return [...all].sort((x, y) => (x.percent == null) - (y.percent == null) || dir * (x.percent - y.percent));
}

function achievements(g) {
  const all = g.achievement_list;
  if (!all.length) return [h("div.empty", "Steam has no achievement list for this game on this PC yet.")];
  const got = all.filter((a) => a.unlocked).length;
  const hasPct = all.some((a) => a.percent != null);
  const rarest = all.filter((a) => a.unlocked && a.percent != null).sort((x, y) => x.percent - y.percent)[0];
  // the locked ones most players have: a good "what to go for next" list (hidden ones left out: no spoilers)
  const next = all.filter((a) => !a.unlocked && !a.hidden && a.percent != null)
    .sort((x, y) => y.percent - x.percent).slice(0, 3);
  const list = h("div.achs");
  const fill = () => list.replaceChildren(...sortedAchs(all).map((a) => achRow(g, a)));
  fill();
  let sorter = null;
  if (hasPct) {
    sorter = h("div.tabs.small", { role: "group", "aria-label": "Sort achievements" });
    for (const [id, label] of ACH_SORTS) {
      const b = h("button.tab", { type: "button", "aria-pressed": String(achSort === id) }, label);
      b.addEventListener("click", () => {
        achSort = id;
        for (const x of sorter.children) x.setAttribute("aria-pressed", String(x === b));
        fill();
      });
      sorter.append(b);
    }
  }
  return [
    h("div.ach-summary", h("b", `${got} / ${all.length}`),
      h("div.bar", h("i", { style: `width:${Math.round(100 * got / all.length)}%` })),
      h("span.muted", `${Math.round(100 * got / all.length)}%`)),
    rarest ? h("div.rarest", "Rarest you have: ", h("b", rarest.name),
      ` · only ${achPct(rarest.percent)} of players`) : null,
    next.length ? h("div.next-achs", h("div.sub-head", "Easiest left"),
      h("div.achs", ...next.map((a) => achRow(g, a)))) : null,
    h("div.ach-head", h("div.sub-head", "All achievements"), sorter),
    list,
  ];
}

// ---------- the bell: what needs you right now
function renderBell(o) {
  const n = (o.needs || []).length, c = $("#bell-count");
  c.hidden = !n;
  c.textContent = n > 9 ? "9+" : String(n);
  $("#bell").classList.toggle("has", !!n);
  $("#bell").classList.toggle("err", (o.needs || []).some((x) => x.level === "err"));
  if (!$("#bell-pop").hidden) fillBell(o);
}

function fillBell(o) {
  const needs = o.needs || [];
  const close = () => { $("#bell-pop").hidden = true; $("#bell").setAttribute("aria-expanded", "false"); };
  const rows = needs.map((x) => {
    const btns = [];
    if (x.action === "open" && x.app) {
      const b = h("button.btn.small.primary", { type: "button" }, "Open");
      b.addEventListener("click", () => { close(); openDetail(x.app); });
      btns.push(b);
    } else if (x.action === "setup" && x.app) {
      const b = h("button.btn.small.primary", { type: "button" }, icon("wrench"), "Set up");
      if (o.steam_running) { b.disabled = true; b.title = T("Close Steam first: Steam rewrites Launch Options when it exits"); }
      b.addEventListener("click", () => act(x.app, "setup", {}, b));
      btns.push(b);
    } else if (x.action === "fix-playtime" && x.app) {
      const b = h("button.btn.small.primary", { type: "button" }, icon("wrench"), "Fix in Steam");
      b.addEventListener("click", () => { close(); fixPlaytime({ app: x.app }, b); });
      btns.push(b);
    }
    if (x.can_dismiss) {
      const d = h("button.btn.small.subtle-danger", { type: "button", "aria-label": "Dismiss", title: "Dismiss" }, icon("x"));
      d.addEventListener("click", async () => { if (await run(d, () => api("/api/needs/dismiss", { key: x.key }))) refresh(); });
      btns.push(d);
    }
    return h("div.need." + x.level, h("span.dot"),
      h("div.text", h("strong", x.title), h("span", x.text)), h("div.need-buttons", ...btns));
  });
  const all = h("button.linkish", { type: "button" }, "See all activity");
  all.addEventListener("click", () => { close(); openActivity(); });
  $("#bell-pop").replaceChildren(h("div.pop-head", "Needs you"),
    ...(rows.length ? rows : [h("div.empty", "Nothing needs you. All good.")]), h("div.pop-foot", all));
}

$("#bell").addEventListener("click", (e) => {
  e.stopPropagation();
  const pop = $("#bell-pop"), open = pop.hidden;
  pop.hidden = !open;
  $("#bell").setAttribute("aria-expanded", String(open));
  if (open && overview) fillBell(overview);
});
document.addEventListener("click", (e) => {
  if (!$("#bell-pop").hidden && !e.target.closest(".bell-wrap")) { $("#bell-pop").hidden = true; $("#bell").setAttribute("aria-expanded", "false"); }
});
document.addEventListener("keydown", (e) => {
  if (e.key === "Escape" && !$("#bell-pop").hidden) { $("#bell-pop").hidden = true; $("#bell").setAttribute("aria-expanded", "false"); $("#bell").focus(); }
});

// ---------- activity: everything gamesync did, all games, all PCs
const ACT_KINDS = [["", "Everything"], ["sync", "Syncs"], ["play", "Play"], ["backup", "Backups"], ["problem", "Problems"]];
const act_ = { app: "", kind: "", events: [], more: false, games: [] };
const fmtWeekday = new Intl.DateTimeFormat(LOCALE, { weekday: "long", day: "numeric", month: "long" });

function dayLabel(ts) {
  const d = new Date(ts * 1000), today = new Date(); today.setHours(0, 0, 0, 0);
  if (d >= today) return T("Today");
  if (d >= today - 86400000) return T("Yesterday");
  return fmtWeekday.format(d);
}

async function loadActivity(more = false) {
  const q = new URLSearchParams();
  if (act_.app) q.set("app", act_.app);
  if (act_.kind) q.set("kind", act_.kind);
  if (more && act_.events.length) q.set("before", String(act_.events[act_.events.length - 1].t));
  const r = await api(`/api/activity?${q}`);
  act_.events = more ? act_.events.concat(r.events) : r.events;
  act_.more = r.more;
  if (!act_.app && !act_.kind) act_.games = r.games;
}

function activityRow(e) {
  const text = e.kind === "session" ? T(`Played ${dur(Math.max(1, e.seconds / 60))}`) : T(e.text || e.kind);
  const pc = e.mine ? h("span.pc.mine", "this PC") : e.pc_name ? h("span.pc", e.pc_name) : null;
  const name = h("button.linkish.game", { type: "button" }, document.createTextNode(e.name));
  name.addEventListener("click", () => { $("#activity").close(); openDetail(e.app); });
  return h("div.ev-row." + (e.level || "ok") + ".k-" + e.kind,
    h("time", fmtTime.format(new Date(e.t * 1000))), h("span.dot"),
    h("div.what", name, h("span", text)), pc);
}

function renderActivity() {
  const dlg = $("#activity");
  const close = h("button.btn.small", { type: "button", "aria-label": "Close" }, icon("x"));
  close.addEventListener("click", () => dlg.close());
  const pick = h("select", { "aria-label": "Game" }, h("option", { value: "" }, "All games"),
    ...act_.games.map((g) => h("option", { value: g.app }, document.createTextNode(g.name))));
  pick.value = act_.app;
  pick.addEventListener("change", async () => { act_.app = pick.value; await loadActivity(); renderActivity(); });
  const kinds = h("div.seg", { role: "group", "aria-label": "Show" }, ...ACT_KINDS.map(([id, label]) => {
    const b = h("button", { type: "button", "aria-pressed": String(act_.kind === id) }, label);
    b.addEventListener("click", async () => { act_.kind = id; await loadActivity(); renderActivity(); });
    return b;
  }));
  const list = h("div.ev-list");
  let day = "";
  for (const e of act_.events) {
    const d = dayLabel(e.t);
    if (d !== day) { day = d; list.append(h("div.ev-day", document.createTextNode(d))); }
    list.append(activityRow(e));
  }
  if (!act_.events.length) list.append(h("div.empty", act_.kind || act_.app ? "Nothing here yet." :
    "Nothing yet. Play a game and its syncs show up here."));
  if (act_.more) {
    const more = h("button.btn.small", { type: "button" }, "Show more");
    more.addEventListener("click", async () => {
      const keep = list.scrollTop;
      if (await run(more, () => loadActivity(true))) { renderActivity(); $("#activity .ev-list").scrollTop = keep; }
    });
    list.append(h("div.ev-more", more));
  }
  dlg.replaceChildren(h("div.act-head", h("h2", "Activity"),
    h("span.muted", "On all your PCs: syncs, play sessions, backups and problems"), close),
    h("div.act-filters", pick, kinds), list);
}

async function openActivity(app = "") {
  const dlg = $("#activity");
  act_.app = app; act_.kind = "";
  if (!dlg.open) {
    dlg.replaceChildren(h("div.act-head", h("h2", "Activity")), h("div.ev-list", h("div.muted", "Loading…")));
    dlg.showModal();
  }
  try { await loadActivity(); } catch (e) { toast(e.message, true); dlg.close(); return; }
  renderActivity();
}
$("#activity-btn").addEventListener("click", () => openActivity());
$("#activity").addEventListener("click", (e) => { if (e.target === e.currentTarget) e.currentTarget.close(); });

// ---------- start
$("#refresh").addEventListener("click", (e) => run(e.currentTarget, () => refresh(true)));
$("#detail").addEventListener("close", () => { openApp = null; });
$("#detail").addEventListener("click", (e) => { if (e.target === e.currentTarget) e.currentTarget.close(); });
setInterval(() => { if (!document.hidden) refresh(); }, 20000);
setInterval(tick, 5000);
document.addEventListener("visibilitychange", () => { if (!document.hidden && Date.now() - lastLoad > 10000) refresh(); });
refresh();
