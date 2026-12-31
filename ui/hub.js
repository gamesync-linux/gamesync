// gamesync dashboard: the pages, the Hub's tiles and the keyboard. Uses the helpers in app.js.
"use strict";

// ---------- pages (the address keeps the open one: #/hub, #/games... The slash keeps it from
// matching an element's id, which would make the browser scroll to it)
const PAGES = ["hub", "games", "play", "activity", "system"];
const currentPage = () => (PAGES.includes(location.hash.slice(2)) ? location.hash.slice(2) : "hub");
function showPage(id) {
  if (id === currentPage()) drawPage(); else location.hash = `/${id}`;
}
function drawPage() {
  const page = currentPage();
  document.body.dataset.page = page;   // style.css shows the sections with the same data-in
  for (const a of document.querySelectorAll(".nav-tab")) {
    if (a.dataset.page === page) a.setAttribute("aria-current", "page"); else a.removeAttribute("aria-current");
  }
  if (page === "activity") showActivity();
  drawKeys();
  window.scrollTo(0, 0);
}
window.addEventListener("hashchange", drawPage);

// ---------- top bar
function renderClock() {
  const now = new Date(), hour = now.getHours();
  $("#clock").textContent = fmtTime.format(now);
  const part = hour >= 5 && hour < 12 ? "Good morning" : hour >= 12 && hour < 18 ? "Good afternoon" : "Good evening";
  const name = overview?.player?.name;
  // the name is added after translating, so it never gets translated itself
  $("#hello").textContent = T(part) + (name ? `, ${name}` : "");
}

let shownAvatar = false;
function renderTop(o) {
  const pill = $("#steam-pill");
  pill.hidden = false;
  pill.classList.toggle("on", o.steam_running);
  pill.replaceChildren(h("span.dot"), "Steam");
  pill.title = T(o.steam_running ? "Steam open" : "Steam closed");
  if (o.player?.avatar && !shownAvatar) { $("#me img").src = "/api/avatar"; shownAvatar = true; }
}

// the current game's art, blurred, behind everything
let ambientSrc = null;
function renderAmbient(g) {
  const src = g ? art(g.app, "hero", g.art) || art(g.app, "header", g.art) : null;
  if (src === ambientSrc) return;
  ambientSrc = src;
  $("#ambient").replaceChildren(...(src ? [h("img", { src, alt: "" })] : []));
}

// ---------- the Hub
const QUIET = ["synced", "playing", "syncing", "not-installed"];   // states that need nothing from the player
const ago = (ts) => (Date.now() / 1000 - ts) / 86400;   // days

let starting = null;   // {app, until}: Play was pressed and the game isn't open yet
async function playGame(g, btn) {
  if (btn.disabled) return;
  const r = await run(btn, () => api(`/api/games/${g.app}/play`, {}));
  if (!r) return;
  toast(r.message);
  starting = { app: g.app, until: Date.now() + 120000 };
  redrawPlay();
}
function redrawPlay() {
  renderHub(overview); renderGames(overview);
  if (openApp && $("#detail").open) openDetail(openApp, true);
}
const isPlaying = (g) => g.state === "playing";
const waitText = (g) => (g.state === "syncing" ? "Syncing…" : starting?.app === g.app && !isPlaying(g) ? "Starting…" : null);

// The Play button of an installed game. While the game is open there is nothing to press: it
// gives way to a status. kbd: the key that presses it, shown on the button.
function playControl(g, kbd = null) {
  if (!g.installed) return null;
  const wait = waitText(g);
  if (isPlaying(g) || wait) {
    const min = isPlaying(g) && g.playing_since ? Math.floor((Date.now() / 1000 - g.playing_since) / 60) : 0;
    return h("div.now-playing" + (wait ? ".wait" : ""), { role: "status" }, h("span.dot"), h("b", wait || "Playing now"),
      min >= 1 ? h("span", dur(min)) : null);
  }
  const via = overview?.hydra_play?.apps.includes(g.app);
  const go = h("button.go-play", { type: "button", tabindex: kbd ? "-1" : "0", title: via ? "Hydra starts it in Steam" : null },
    kbd ? h("kbd", kbd) : icon("play"), "Play", via ? h("small", "via Hydra") : null);
  go.addEventListener("click", (e) => { e.stopPropagation(); playGame(g, go); });
  return go;
}

// asked often, and cheap (no cloud read): a game that opens or closes shows within seconds
let liveSig = "{}";
async function pollLive() {
  if (document.hidden || !overview) return;
  let live;
  try { live = (await api("/api/live")).live; } catch (e) { return; }   // refresh() says "Offline"
  if (starting && (live[starting.app]?.state === "playing" || Date.now() > starting.until)) { starting = null; redrawPlay(); }
  const sig = JSON.stringify(live);
  if (sig === liveSig) return;
  liveSig = sig;
  await refresh();
  if (openApp && $("#detail").open) openDetail(openApp, true);
}
setInterval(pollLive, 3000);

// One tile. `open` runs on a click, `enter` on the Enter key (the same unless given).
function tile(key, cls, label, open, kids, opts = {}) {
  const el = h("article.tile.sel" + cls, { tabindex: "0", role: "group", dataset: { key, app: opts.app || "" },
    "aria-label": opts.aria || label, "data-play": opts.play }, ...(opts.back || []), h("div.tile-label", label), ...kids);
  el.addEventListener("click", (e) => { if (!e.target.closest("button")) open(); });
  el.addEventListener("keydown", (e) => { if (e.key === "Enter" && e.target === el) { e.preventDefault(); (opts.enter || open)(el); } });
  return el;
}
const backdrop = (g) => {
  const src = art(g.app, "hero", g.art) || art(g.app, "header", g.art);
  return src ? [h("img.tile-bg", { src, alt: "" }), h("div.tile-shade")] : [];
};
const playedLine = (g) => {
  const min = Math.max(g.playtime.local, g.playtime.cloud);
  return h("div.tile-line", h("span", T(`${dur(min)} played`)),
    g.playtime.last_played ? h("span", T(`Last played ${T(when(g.playtime.last_played))}`)) : null);
};

function continueTile(g, o) {
  const logo = art(g.app, "logo", g.art), playing = isPlaying(g), wait = waitText(g);
  const go = playControl(g, "Enter");
  const fix = wait || QUIET.includes(g.state) ? null : primaryAction(g, o.steam_running);
  return tile("continue", ".wide.arted", playing ? "Playing now" : "Continue playing", () => openDetail(g.app), [
    logo ? h("img.tile-logo", { src: logo, alt: g.name }) : h("div.tile-name", document.createTextNode(g.name)),
    playedLine(g),
    h("div.tile-actions", go, fix, playing || wait ? null : stateBadge(g))],
  { app: g.app, back: backdrop(g), aria: g.name, enter: playing || wait ? null : () => playGame(g, go), play: !playing && !wait });
}

function savesTile(o) {
  const waiting = o.games.filter((g) => !QUIET.includes(g.state));
  const rows = [...waiting, ...byRecent(o.games).filter((g) => !waiting.includes(g))].slice(0, 4);
  return tile("saves", "", "Cloud saves", () => showPage("games"), [
    h("div.tile-big", waiting.length ? plural(waiting.length, "game needs a look", "games need a look") : "Everything in sync"),
    h("div.rows", ...rows.map((g) => {
      const b = h("button.row", { type: "button", tabindex: "-1" },
        art(g.app, "header", g.art) ? h("img", { src: art(g.app, "header", g.art), alt: "" }) : h("span.noart"),
        h("span.row-text", h("b", document.createTextNode(g.name)), h("span", g.state_text)),
        h("span.dot", { dataset: { tone: TONE[g.state] || "" } }));
      b.addEventListener("click", () => openDetail(g.app));
      return b;
    }))]);
}

function weekTile(hist) {
  const days = hist.days.slice(-7), top = Math.max(1, ...days.map((d) => d.minutes));
  const narrow = new Intl.DateTimeFormat(LOCALE, { weekday: "short" });
  const diff = hist.week - hist.prev_week;
  return tile("week", "", "This week", () => showPage("play"), [
    h("div.tile-big", dur(hist.week),
      hist.prev_week ? h("small", `${diff >= 0 ? "+" : "−"}${dur(Math.abs(diff))} vs last week`) : null),
    h("div.week", ...days.map((d, i) => h("div.wday" + (i === 6 ? ".today" : ""),
      { title: `${fmtDayLong.format(dateOf(d.date))}: ${d.minutes ? dur(d.minutes) : T("Not played")}` },
      h("div.wbar", h("i", { style: `height:${d.minutes ? Math.max(6, 100 * d.minutes / top) : 0}%` })),
      h("span", document.createTextNode(narrow.format(dateOf(d.date)).replace(".", ""))))))]);
}

function achTile(key, label, g, a, line, extra) {
  const file = key === "ach-next" ? a.icon || a.icon_gray : a.icon;
  return tile(key, "", label, () => { detailTab = "achievements"; openDetail(g.app, true); }, [
    h("div.tile-ach", file ? h("img", { src: `/api/games/${g.app}/icon/${file}`, alt: "" }) : h("span.noicon", "★"),
      h("div", h("div.tile-name", { title: a.name }, document.createTextNode(a.name)), h("div.tile-line", ...line))),
    extra], { app: g.app });
}

function latestTile(games) {
  const g = games.filter((x) => x.highlights?.last).sort((a, b) => b.highlights.last.time - a.highlights.last.time)[0];
  if (!g) return null;
  const got = Math.max(g.achievements.local, g.achievements.cloud), all = g.achievements.total;
  return achTile("ach-last", "Latest achievement", g, g.highlights.last,
    [h("span", document.createTextNode(g.name)), h("span", `${got} / ${all}`)],
    h("div.bar", h("i", { style: `width:${all ? Math.round(100 * got / all) : 0}%` })));
}

function nextTile(g) {
  const a = g?.highlights?.next;
  return a ? achTile("ach-next", "Easiest achievement left", g, a,
    [h("span", document.createTextNode(g.name)), h("span", `${achPct(a.percent)} of players have it`)],
    a.desc ? h("div.tile-desc", document.createTextNode(a.desc)) : null) : null;
}

const artTile = (key, label, g) => tile(key, ".arted.low", label, () => openDetail(g.app), [
  h("div.tile-name", document.createTextNode(g.name)), playedLine(g)],
{ app: g.app, back: backdrop(g), aria: g.name });

function capturesTile(shots) {
  return tile("shots", "", "Recent captures", () => openShot(shots, 0), [
    h("div.shots", ...shots.slice(0, 3).map((s, i) => {
      const b = h("button.shot-b", { type: "button", tabindex: "-1", title: s.game }, h("img", { src: s.src, alt: "", loading: "lazy" }));
      b.addEventListener("click", () => openShot(shots, i));
      return b;
    }))]);
}

function streakTile(hist) {
  const L = hist.longest;
  return tile("streak", "", "Streak", () => showPage("play"), [
    h("div.tile-big", plural(hist.streak, "day")),
    h("div.tile-line", h("span", hist.streak ? (hist.played_today ? "played today" : "play today to keep it") : "no days in a row yet")),
    L ? h("div.tile-desc", T("Longest session"), `: ${dur(Math.floor(L.seconds / 60))} · ${L.name}`) : null]);
}

let hubSig = "";
function renderHub(o) {
  renderTop(o);
  const here = byRecent(o.games.filter((g) => g.installed));
  const now = here.find((g) => g.state === "playing") || here.find((g) => g.state === "syncing" || g.app === starting?.app) || here[0];
  renderAmbient(now);
  // draw again only when something changed (or a minute passed, for "5 min ago")
  const sig = JSON.stringify([o.games, o.history, o.steam_running, o.hydra_play, starting, Math.floor(Date.now() / 60000)]);
  if (sig === hubSig) return;
  hubSig = sig;
  const box = $("#tiles"), rest = here.filter((g) => g !== now && g.playtime.last_played);
  const shots = o.games.flatMap((g) => (g.shots || []).map((s) => ({ ...s, game: g.name, src: `/api/games/${g.app}/shot/${s.name}` })))
    .sort((a, b) => b.time - a.time).slice(0, 12);
  const again = rest[0];
  const old = rest.slice(1).filter((g) => ago(g.playtime.last_played) > 7).pop();
  const tiles = [
    now ? continueTile(now, o) : tile("continue", ".wide", "Continue playing", () => showPage("games"),
      [h("div.tile-big", "No games here yet"), h("div.tile-line", h("span", "Pick the games to sync on the Games page"))]),
    savesTile(o),
    o.history ? weekTile(o.history) : null,
    latestTile(o.games),
    nextTile(now?.highlights?.next ? now : here.find((g) => g.highlights?.next)),
    again ? artTile("again", "Jump back in", again) : null,
    shots.length ? capturesTile(shots) : null,
    old ? artTile("old", "It's been a while", old) : null,
    o.history?.since ? streakTile(o.history) : null,
  ].filter(Boolean).slice(0, 8);   // 3 rows of 3; the first tile takes two places
  const spare = (3 - (tiles.length + 1) % 3) % 3;   // no holes: the last tile takes what's left of its row
  if (spare) tiles[tiles.length - 1].classList.add(`span${spare + 1}`);
  keepFocus(box, () => box.replaceChildren(...tiles));
}

// ---------- capture viewer
function openShot(shots, i) {
  const dlg = $("#viewer");
  const draw = () => {
    const s = shots[i];
    const step = (by) => () => { i = (i + by + shots.length) % shots.length; draw(); };
    const btn = (cls, label, d, fn) => {
      const b = h("button.round" + cls, { type: "button", "aria-label": label }, d);
      b.addEventListener("click", fn);
      return b;
    };
    dlg.replaceChildren(h("img", { src: s.src, alt: "" }),
      h("div.viewer-text", h("b", document.createTextNode(s.game)), h("span", fmtFull.format(new Date(s.time * 1000)))),
      ...(shots.length > 1 ? [btn(".prev", "Previous", "‹", step(-1)), btn(".next", "Next", "›", step(1))] : []),
      btn(".close", "Close", icon("x"), () => dlg.close()));
    dlg.onkeydown = (e) => {
      if (e.key === "ArrowLeft") step(-1)(); else if (e.key === "ArrowRight") step(1)(); else return;
      e.preventDefault();
    };
  };
  draw();
  if (!dlg.open) dlg.showModal();
}
$("#viewer").addEventListener("click", (e) => { if (e.target === e.currentTarget) e.currentTarget.close(); });

// ---------- keyboard: arrows move between tiles and cards, Enter opens, M = details, PgUp/PgDn = pages
function moveSel(key) {
  const all = [...document.querySelectorAll("main .sel")].filter((x) => x.offsetParent);
  if (!all.length) return false;
  const cur = document.activeElement;
  if (!all.includes(cur)) { all[0].focus(); return true; }
  const a = cur.getBoundingClientRect(), side = key === "ArrowLeft" || key === "ArrowRight";
  const sign = key === "ArrowRight" || key === "ArrowDown" ? 1 : -1;
  let best = null, score = Infinity;
  for (const x of all) {
    if (x === cur) continue;
    const b = x.getBoundingClientRect();
    // how far ahead it is, and how far off the line (0 when the two overlap)
    const ahead = side ? (sign > 0 ? b.left - a.right : a.left - b.right) : (sign > 0 ? b.top - a.bottom : a.top - b.bottom);
    if (ahead < -4) continue;
    const off = side ? Math.max(0, b.top - a.bottom, a.top - b.bottom) : Math.max(0, b.left - a.right, a.left - b.right);
    if (side && off > 0) continue;   // left/right stay on the same row
    const s = ahead + off * 3 + Math.abs(side ? b.top - a.top : b.left - a.left) * 0.05;
    if (s < score) { score = s; best = x; }
  }
  if (!best) return false;
  best.focus({ preventScroll: true });
  best.scrollIntoView({ block: "nearest", behavior: "smooth" });
  return true;
}

document.addEventListener("keydown", (e) => {
  if (e.defaultPrevented || e.ctrlKey || e.altKey || e.metaKey || e.shiftKey) return;
  if (document.querySelector("dialog[open]") || document.body.classList.contains("wizard") || !$("#signin").hidden) return;
  if (e.target.closest?.("input, select, textarea, .bell-pop")) return;
  const page = PAGES.indexOf(currentPage()), focused = document.activeElement;
  if (e.key === "PageDown" || e.key === "PageUp") {
    showPage(PAGES[(page + (e.key === "PageDown" ? 1 : -1) + PAGES.length) % PAGES.length]);
  } else if (e.key.startsWith("Arrow")) {
    if (!moveSel(e.key)) return;   // nothing that way: the page scrolls as usual
  } else if (e.key.toLowerCase() === "m" && focused?.matches(".sel") && focused.dataset.app) {
    openDetail(focused.dataset.app);
  } else if (e.key.toLowerCase() === "p" && focused?.matches(".sel") && focused.querySelector(".go-play")) {
    focused.querySelector(".go-play").click();
  } else return;
  e.preventDefault();
});

function drawKeys() {
  const el = document.activeElement, on = el?.matches?.("main .sel") ? el : null;
  const keys = [["↑↓←→", "Move"]];
  if (on) keys.push(["Enter", "play" in on.dataset ? "Play" : "Open"]);
  if (on && "play" in on.dataset) keys.push(["M", "Details"]);
  else if (on?.querySelector(".go-play")) keys.push(["P", "Play"]);
  $("#keys").replaceChildren(...(["hub", "games"].includes(currentPage()) ? keys : [])
    .map(([k, label]) => h("span", h("kbd", document.createTextNode(k)), label)));
}
document.addEventListener("focusin", drawKeys);
document.addEventListener("focusout", () => setTimeout(drawKeys));

renderClock();
drawPage();
refresh();
