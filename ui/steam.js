/*
 * gamesync inside Steam: a button in Steam's menu bar (after Lumen's moon), a drop-down
 * panel with your synced games, a status badge on each synced game's library page (next to
 * Steam's own Play Time / Achievements), and small messages ("toasts") after a game closes.
 *
 * Injected into Steam's main window by the gamesync service over the DevTools port. The
 * page never talks to the network: every request goes through window.__gamesyncCall, a
 * DevTools binding the service answers with window.__gamesyncReply. The service puts
 * window.__gamesyncSteamVersion above this file; a new version replaces the old one.
 *
 * Shell-safe like Lumen's menu: no history patching and no document-wide observers. Only
 * the menu bar row is watched, to put the button back if Steam re-renders it. The game-page
 * badge uses a light 1 s check (one querySelector + getElementById); the page is only
 * scanned when the badge is missing and a synced game's page is showing.
 */
(function () {
  "use strict";
  var VERSION = window.__gamesyncSteamVersion || "dev";
  if (window.__gamesyncSteam === VERSION) return;
  if (typeof window.__gamesyncTeardown === "function") {
    try { window.__gamesyncTeardown(); } catch (e) {}
  }

  var BTN_ID = "gamesync-btn", PANEL_ID = "gamesync-panel", TOASTS_ID = "gamesync-toasts",
      STYLE_ID = "gamesync-style", BADGE_ID = "gamesync-badge";
  var timers = [], barObserver = null, outsideHandler = null, keyHandler = null;
  var last = null;            // last overview from the service
  var busy = {};              // app -> action running
  var notes = {};             // app -> {text, level} after an action
  var focusApp = null;        // game to highlight when the panel opens from the badge
  var expanded = {};          // app -> true when "More" is open
  var details = {};           // app -> {data, at, loading, error}: the game's full report

  function log() {
    try { console.log.apply(console, ["[gamesync]"].concat([].slice.call(arguments))); } catch (e) {}
  }

  // ── talking to the service ────────────────────────────────────────────────
  var pending = {}, seq = 0;
  window.__gamesyncReply = function (id, ok, data) {
    var p = pending[id];
    if (!p) return;
    delete pending[id];
    clearTimeout(p.timer);
    if (ok) p.resolve(data);
    else p.reject(new Error((data && data.error) || "gamesync error"));
  };

  function call(method, path, body) {
    return new Promise(function (resolve, reject) {
      if (typeof window.__gamesyncCall !== "function") {
        reject(new Error("The gamesync service is not connected"));
        return;
      }
      var id = "r" + (++seq);
      pending[id] = {
        resolve: resolve, reject: reject,
        timer: setTimeout(function () {
          delete pending[id];
          reject(new Error("gamesync didn't answer"));
        }, 310000)
      };
      window.__gamesyncCall(JSON.stringify({ id: id, method: method, path: path, body: body || null }));
    });
  }

  // ── small helpers ─────────────────────────────────────────────────────────
  // language: the dashboard's choice (saved in gamesync's config), or Steam's own language
  function lang() { return window.gsI18n ? gsI18n.pick((last && last.lang) || "auto") : "en"; }
  function T(s) { return window.gsI18n ? gsI18n.t(lang(), s) : s; }

  function h(tag, cls, text) {
    var el = document.createElement(tag);
    if (cls) el.className = cls;
    if (text != null) el.textContent = typeof text === "string" ? T(text) : text;
    return el;
  }

  var SVG_NS = "http://www.w3.org/2000/svg";
  function cloudIcon(size) {
    var s = document.createElementNS(SVG_NS, "svg");
    s.setAttribute("viewBox", "0 0 24 24");
    s.setAttribute("width", size);
    s.setAttribute("height", size);
    s.setAttribute("aria-hidden", "true");
    var p = document.createElementNS(SVG_NS, "path");
    p.setAttribute("d", "M7 18.5h10.5a4 4 0 0 0 .6-7.95A5.5 5.5 0 0 0 7.5 10a4.25 4.25 0 0 0-.5 8.5z");
    p.setAttribute("fill", "none");
    p.setAttribute("stroke", "currentColor");
    p.setAttribute("stroke-width", "1.8");
    p.setAttribute("stroke-linejoin", "round");
    var a = document.createElementNS(SVG_NS, "path");
    a.setAttribute("d", "M12 16.5v-5M9.75 13.5 12 11.25l2.25 2.25");
    a.setAttribute("fill", "none");
    a.setAttribute("stroke", "currentColor");
    a.setAttribute("stroke-width", "1.8");
    a.setAttribute("stroke-linecap", "round");
    a.setAttribute("stroke-linejoin", "round");
    s.appendChild(p);
    s.appendChild(a);
    return s;
  }

  function ago(ts) {
    if (!ts) return "never";
    var s = Math.max(0, Math.floor(Date.now() / 1000) - ts);
    if (s < 60) return "just now";
    if (s < 3600) return Math.floor(s / 60) + " min ago";
    if (s < 86400) return Math.floor(s / 3600) + " h ago";
    return Math.floor(s / 86400) + " d ago";
  }

  function hours(min) {
    min = Number(min) || 0;
    var x = (min / 60).toFixed(1);
    return min < 60 ? min + " min" : (lang() === "pt" ? x.replace(".", ",") : x) + " h";
  }

  var STATE_LEVEL = {
    "synced": "ok", "playing": "info", "elsewhere": "warn", "cloud-newer": "info",
    "changed": "warn", "not-uploaded": "warn", "not-setup": "warn", "not-installed": "muted",
    "error": "err", "conflict": "err", "held": "warn"
  };

  function overall(ov) {
    if (!ov) return { level: "muted", text: "Checking…" };
    var errs = 0, warns = 0;
    (ov.checks || []).forEach(function (c) {
      if (c.level === "error") errs++;
      else if (c.level === "warn") warns++;
    });
    (ov.games || []).forEach(function (g) {
      var l = STATE_LEVEL[g.state];
      if (l === "err") errs++;
      else if (l === "warn" && g.state !== "not-setup") warns++;
    });
    if (errs) return { level: "err", text: errs === 1 ? "1 problem" : errs + " problems" };
    if (warns) return { level: "warn", text: warns === 1 ? "1 thing needs a look" : warns + " things need a look" };
    var playing = (ov.games || []).some(function (g) { return g.state === "playing"; });
    return { level: "ok", text: playing ? "Playing — will sync when the game closes" : "Everything is in sync" };
  }

  // ── styles ────────────────────────────────────────────────────────────────
  function injectStyles() {
    if (document.getElementById(STYLE_ID)) return;
    var css = [
      "#" + BTN_ID + ",#" + PANEL_ID + ",#" + TOASTS_ID + "{",
      "--gs-bg:#1b1f26;--gs-bg2:#232831;--gs-bg3:#2c323d;--gs-line:rgba(255,255,255,.08);",
      "--gs-text:#dcdedf;--gs-muted:#8b929a;--gs-faint:#5f6670;--gs-accent:#5eead4;--gs-accent-ink:#04211e;",
      "--gs-ok:#4ade80;--gs-warn:#fbbf24;--gs-info:#60a5fa;--gs-err:#f87171;",
      "font-family:'Motiva Sans',Arial,Helvetica,sans-serif;}",
      // button
      "#" + BTN_ID + "{position:relative;display:inline-flex;align-items:center;justify-content:center;",
      "width:26px;height:22px;margin:0 2px;border-radius:999px;cursor:pointer;color:#b8bcbf;opacity:.85;",
      "-webkit-app-region:no-drag;user-select:none;transition:background-color .2s,opacity .2s,color .2s;}",
      "#" + BTN_ID + ":hover,#" + BTN_ID + ".open{opacity:1;color:#fff;background:rgba(94,234,212,.16);}",
      "#" + BTN_ID + ":focus-visible{outline:2px solid #66c0f4;outline-offset:1px;opacity:1;}",
      "#" + BTN_ID + " .gs-dot{position:absolute;right:3px;bottom:3px;width:7px;height:7px;border-radius:50%;",
      "background:var(--gs-faint);box-shadow:0 0 0 2px #171a21;}",
      "#" + BTN_ID + " .gs-dot.ok{background:var(--gs-ok);}",
      "#" + BTN_ID + " .gs-dot.warn{background:var(--gs-warn);}",
      "#" + BTN_ID + " .gs-dot.err{background:var(--gs-err);}",
      "#" + BTN_ID + " .gs-dot.info{background:var(--gs-info);}",
      "#" + BTN_ID + ".syncing svg{animation:gs-pulse 1.1s ease-in-out infinite;}",
      "@keyframes gs-pulse{50%{opacity:.35}}",
      // panel
      "#" + PANEL_ID + "{position:fixed;z-index:99990;width:380px;max-width:calc(100vw - 16px);",
      "max-height:calc(100vh - 60px);display:flex;flex-direction:column;background:var(--gs-bg);",
      "color:var(--gs-text);border:1px solid var(--gs-line);border-radius:8px;",
      "box-shadow:0 16px 48px rgba(0,0,0,.55);font-size:13px;overflow:hidden;}",
      "#" + PANEL_ID + " *{box-sizing:border-box;}",
      ".gs-head{display:flex;align-items:center;gap:10px;padding:12px 14px;border-bottom:1px solid var(--gs-line);}",
      ".gs-logo{display:inline-flex;color:var(--gs-accent);}",
      ".gs-title{font-weight:700;font-size:14px;letter-spacing:.2px;}",
      ".gs-status{font-size:12px;color:var(--gs-muted);margin-top:1px;}",
      ".gs-status.ok{color:var(--gs-ok);}.gs-status.warn{color:var(--gs-warn);}.gs-status.err{color:var(--gs-err);}",
      ".gs-grow{flex:1;min-width:0;}",
      ".gs-icon-btn{border:0;background:none;color:var(--gs-muted);cursor:pointer;width:28px;height:28px;",
      "border-radius:6px;font-size:16px;line-height:28px;padding:0;}",
      ".gs-icon-btn:hover{background:var(--gs-bg3);color:#fff;}",
      ".gs-body{overflow-y:auto;padding:6px 0;}",
      ".gs-section{padding:8px 14px 4px;font-size:11px;font-weight:700;letter-spacing:.6px;",
      "text-transform:uppercase;color:var(--gs-faint);}",
      ".gs-game{display:flex;gap:12px;padding:10px 14px;}",
      ".gs-game+.gs-game{border-top:1px solid var(--gs-line);}",
      ".gs-cap{flex:0 0 92px;height:43px;border-radius:4px;background:var(--gs-bg3) center/cover no-repeat;}",
      ".gs-name{font-weight:700;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;}",
      ".gs-pill{display:inline-block;margin-top:4px;padding:2px 8px;border-radius:999px;font-size:11px;",
      "font-weight:700;background:var(--gs-bg3);color:var(--gs-muted);}",
      ".gs-pill.ok{background:rgba(74,222,128,.13);color:var(--gs-ok);}",
      ".gs-pill.warn{background:rgba(251,191,36,.13);color:var(--gs-warn);}",
      ".gs-pill.info{background:rgba(96,165,250,.14);color:var(--gs-info);}",
      ".gs-pill.err{background:rgba(248,113,113,.14);color:var(--gs-err);}",
      ".gs-meta{margin-top:6px;font-size:12px;color:var(--gs-muted);line-height:1.45;}",
      ".gs-actions{display:flex;gap:6px;margin-top:8px;flex-wrap:wrap;}",
      ".gs-btn{border:1px solid var(--gs-line);background:var(--gs-bg2);color:var(--gs-text);cursor:pointer;",
      "border-radius:5px;padding:5px 10px;font:inherit;font-size:12px;font-weight:600;}",
      ".gs-btn:hover:not(:disabled){background:var(--gs-bg3);color:#fff;}",
      ".gs-btn:disabled{opacity:.45;cursor:default;}",
      ".gs-btn.primary{background:var(--gs-accent);border-color:var(--gs-accent);color:var(--gs-accent-ink);}",
      ".gs-btn.primary:hover:not(:disabled){background:#7ff0de;color:var(--gs-accent-ink);}",
      ".gs-note{margin-top:6px;font-size:12px;color:var(--gs-muted);white-space:pre-line;}",
      ".gs-note.ok{color:var(--gs-ok);}.gs-note.err{color:var(--gs-err);}.gs-note.warn{color:var(--gs-warn);}",
      ".gs-check{margin:4px 14px 8px;padding:9px 11px;border-radius:6px;background:rgba(251,191,36,.08);",
      "border-left:3px solid var(--gs-warn);}",
      ".gs-check.error{background:rgba(248,113,113,.08);border-left-color:var(--gs-err);}",
      ".gs-check.update{background:rgba(94,234,212,.08);border-left-color:var(--gs-accent);}",
      ".gs-check b{display:block;font-size:12.5px;}",
      ".gs-check span{display:block;margin-top:3px;font-size:12px;color:var(--gs-muted);line-height:1.4;}",
      ".gs-empty{padding:18px 14px;color:var(--gs-muted);line-height:1.5;}",
      ".gs-foot{display:flex;align-items:center;gap:8px;padding:10px 14px;border-top:1px solid var(--gs-line);",
      "background:var(--gs-bg2);}",
      ".gs-foot .gs-time{font-size:11.5px;color:var(--gs-faint);}",
      // game-page badge (Steam's own classes give it the native look; these are extras)
      "#" + BADGE_ID + "{cursor:pointer;--gs-ok:#4ade80;--gs-warn:#fbbf24;--gs-info:#60a5fa;--gs-err:#f87171;}",
      "#" + BADGE_ID + " .gs-badge-icon{display:flex;align-items:center;justify-content:center;color:#8b929a;}",
      "#" + BADGE_ID + ".ok .gs-badge-icon,#" + BADGE_ID + ".ok .gs-badge-icon svg{color:var(--gs-ok)!important;}",
      "#" + BADGE_ID + ".warn .gs-badge-icon,#" + BADGE_ID + ".warn .gs-badge-icon svg{color:var(--gs-warn)!important;}",
      "#" + BADGE_ID + ".info .gs-badge-icon,#" + BADGE_ID + ".info .gs-badge-icon svg{color:var(--gs-info)!important;}",
      "#" + BADGE_ID + ".err .gs-badge-icon,#" + BADGE_ID + ".err .gs-badge-icon svg{color:var(--gs-err)!important;}",
      "#" + BADGE_ID + ".syncing svg{animation:gs-pulse 1.1s ease-in-out infinite;}",
      "#" + BADGE_ID + ":hover .gs-badge-value{color:#fff;}",
      "#" + BADGE_ID + ".gs-plain{display:flex;align-items:center;gap:10px;padding:0 12px;font-family:'Motiva Sans',Arial,sans-serif;}",
      "#" + BADGE_ID + ".gs-plain .gs-badge-label{font-size:12px;font-weight:700;letter-spacing:.6px;text-transform:uppercase;color:#dcdedf;}",
      "#" + BADGE_ID + ".gs-plain .gs-badge-value{font-size:12px;color:#8b929a;}",
      ".gs-game.gs-focus{background:rgba(94,234,212,.07);box-shadow:inset 3px 0 0 var(--gs-accent);}",
      // scores and "More"
      ".gs-facts{display:flex;flex-wrap:wrap;gap:5px;margin-top:7px;}",
      ".gs-fact{display:inline-flex;align-items:center;gap:5px;padding:2px 7px;border-radius:4px;",
      "background:var(--gs-bg3);font-size:11.5px;color:var(--gs-text);white-space:nowrap;}",
      ".gs-mc{display:inline-block;min-width:22px;padding:0 3px;border-radius:3px;text-align:center;",
      "color:#111;font-weight:800;}",
      ".gs-mc.good{background:#66cc33;}.gs-mc.mixed{background:#ffcc33;}.gs-mc.bad{background:#ff6b6b;}",
      ".gs-sw{width:9px;height:9px;border-radius:2px;background:var(--gs-faint);}",
      ".gs-sw.good{background:#66c0f4;}.gs-sw.mixed{background:#b9a074;}.gs-sw.bad{background:#c35c2c;}",
      ".gs-sw.native{background:#22c55e;}.gs-sw.platinum{background:#b4c7dc;}.gs-sw.gold{background:#cfb53b;}",
      ".gs-sw.silver{background:#a6a6a6;}.gs-sw.bronze{background:#cd7f32;}.gs-sw.borked{background:#ef4444;}",
      ".gs-more{margin-top:9px;padding:10px 11px;border-radius:6px;background:var(--gs-bg2);display:grid;gap:9px;",
      "grid-template-columns:minmax(0,1fr);}",
      ".gs-more>div{min-width:0;}",
      ".gs-k{font-size:10.5px;font-weight:700;letter-spacing:.6px;text-transform:uppercase;color:var(--gs-faint);",
      "margin-bottom:4px;}",
      ".gs-line{display:flex;justify-content:space-between;gap:10px;font-size:12px;line-height:1.5;}",
      ".gs-line span{min-width:0;color:var(--gs-muted);overflow:hidden;text-overflow:ellipsis;white-space:nowrap;}",
      ".gs-line b{flex:none;}",
      ".gs-line b{font-weight:700;white-space:nowrap;}",
      ".gs-line .gs-me{color:var(--gs-accent);font-weight:700;}",
      ".gs-bar{height:4px;margin:4px 0;border-radius:3px;background:var(--gs-bg3);overflow:hidden;}",
      ".gs-bar i{display:block;height:100%;border-radius:3px;background:var(--gs-accent);}",
      ".gs-dim{color:var(--gs-faint);}",
      // toasts
      "#" + TOASTS_ID + "{position:fixed;right:18px;bottom:18px;z-index:99991;display:flex;flex-direction:column;",
      "gap:8px;pointer-events:none;}",
      ".gs-toast{pointer-events:auto;display:flex;gap:10px;align-items:flex-start;width:320px;padding:11px 13px;",
      "background:var(--gs-bg);color:var(--gs-text);border:1px solid var(--gs-line);border-left:3px solid var(--gs-ok);",
      "border-radius:7px;box-shadow:0 12px 36px rgba(0,0,0,.5);font-size:12.5px;cursor:pointer;",
      "animation:gs-in .22s ease-out;}",
      ".gs-toast.warn{border-left-color:var(--gs-warn);}.gs-toast.error,.gs-toast.err{border-left-color:var(--gs-err);}",
      ".gs-toast .gs-logo{margin-top:1px;}",
      ".gs-toast b{display:block;font-size:13px;margin-bottom:2px;}",
      ".gs-toast span{color:var(--gs-muted);line-height:1.4;}",
      "@keyframes gs-in{from{opacity:0;transform:translateY(8px)}}",
      "@media (prefers-reduced-motion:reduce){#" + BTN_ID + ",.gs-toast,#" + BTN_ID + " svg{animation:none!important;transition:none!important;}}"
    ].join("");
    var st = document.createElement("style");
    st.id = STYLE_ID;
    st.textContent = css;
    (document.head || document.documentElement).appendChild(st);
  }

  // ── the menu bar button (found the same way Lumen does: by shape, any language) ──
  function findMenubar() {
    function isItem(node) {
      var t = (node.textContent || "").trim();
      return t.length > 0 && t.length <= 24 && t.indexOf("\n") === -1;
    }
    var nodes = document.querySelectorAll("div,span,button,a");
    for (var i = 0; i < nodes.length; i++) {
      var bar = nodes[i], kids = bar.children;
      if (!kids || kids.length < 4 || kids.length > 12) continue;
      var items = 0, hasSteam = false;
      for (var j = 0; j < kids.length; j++) {
        if (!isItem(kids[j])) continue;
        items++;
        if ((kids[j].textContent || "").trim() === "Steam") hasSteam = true;
      }
      if (hasSteam && items >= 4) return bar;
    }
    return null;
  }

  function makeButton() {
    var b = h("div");
    b.id = BTN_ID;
    b.setAttribute("role", "button");
    b.setAttribute("tabindex", "0");
    b.setAttribute("aria-label", "gamesync");
    b.title = "gamesync";
    b.appendChild(cloudIcon(17));
    b.appendChild(h("span", "gs-dot"));
    b.addEventListener("click", function (e) { e.stopPropagation(); togglePanel(); });
    b.addEventListener("keydown", function (e) {
      if (e.key === "Enter" || e.key === " ") { e.preventDefault(); togglePanel(); }
    });
    return b;
  }

  function placeButton(bar) {
    if (document.getElementById(BTN_ID)) return;
    var btn = makeButton();
    var moon = document.getElementById("lumen-moon-btn");
    if (moon && moon.parentElement === bar) bar.insertBefore(btn, moon.nextSibling);
    else bar.appendChild(btn);
    paintButton();
  }

  function anchor() {
    if (document.getElementById(BTN_ID)) return true;
    var bar = findMenubar();
    if (!bar) return false;
    placeButton(bar);
    if (!barObserver && typeof MutationObserver === "function") {
      barObserver = new MutationObserver(function () {
        if (!document.getElementById(BTN_ID)) {
          var b = findMenubar();
          if (b) placeButton(b);
        } else {
          // keep ours right after Lumen's moon if Lumen adds it later
          var moon = document.getElementById("lumen-moon-btn"), mine = document.getElementById(BTN_ID);
          if (moon && mine && moon.parentElement === mine.parentElement && moon.nextSibling !== mine) {
            moon.parentElement.insertBefore(mine, moon.nextSibling);
          }
        }
      });
      try { barObserver.observe(bar, { childList: true }); } catch (e) {}
    }
    log("button added");
    return true;
  }

  function paintButton() {
    var btn = document.getElementById(BTN_ID);
    if (!btn) return;
    var o = overall(last);
    var dot = btn.querySelector(".gs-dot");
    if (dot) dot.className = "gs-dot " + o.level;
    btn.title = "gamesync — " + T(o.text);
    btn.classList.toggle("syncing", Object.keys(busy).length > 0);
    paintBadge();
  }

  // ── the badge on a game's library page ────────────────────────────────────
  function visible(el) {
    try {
      if (typeof el.checkVisibility === "function")
        return el.checkVisibility({ checkOpacity: true, checkVisibilityCSS: true });
    } catch (e) {}
    return !!el.offsetParent;
  }

  // The game shown on the page, from its hero art (steamloopback.host/assets/<app>/…), the
  // same locale-independent trick Lumen uses. Shelves around it use other art types.
  function pageApp() {
    var img = document.querySelector('img[src*="/library_hero"]') || document.querySelector('img[src*="/logo.png"]');
    var m = img && String(img.src || "").match(/\/assets\/(\d+)\//);
    return m ? m[1] : null;
  }

  function synced(app) {
    var games = (last && last.games) || [];
    for (var i = 0; i < games.length; i++) if (String(games[i].app) === String(app)) return games[i];
    return null;
  }

  // A "label over value" pair like Steam's PLAY TIME / 6.3 hours.
  function isPair(el) {
    if (!el || el.children.length !== 2) return false;
    for (var i = 0; i < 2; i++) {
      var c = el.children[i];
      if (c.tagName !== "DIV" || c.children.length || !(c.textContent || "").trim()) return false;
    }
    return true;
  }

  // Steam's row of game facts (Cloud Status, Last Played, Play Time, Achievements), found by
  // shape so it works in any language: the visible flex row holding the most label/value items.
  function findStatsRow() {
    var best = null, bestN = 0, rows = [];
    var divs = document.querySelectorAll("div");
    for (var i = 0; i < divs.length; i++) {
      var pair = divs[i];
      if (!isPair(pair)) continue;
      var item = pair, row = pair.parentElement;
      for (var up = 0; up < 3 && row; up++) {
        if (row.children.length >= 3) {
          var cs = getComputedStyle(row);
          if (cs.display.indexOf("flex") !== -1 && cs.flexDirection === "row") break;
        }
        item = row;
        row = row.parentElement;
      }
      if (!row || row.children.length < 3 || !visible(pair)) continue;
      var idx = rows.indexOf(row);
      if (idx === -1) { rows.push(row); idx = rows.length - 1; rows[idx]._gsN = 0; }
      rows[idx]._gsN++;
      if (rows[idx]._gsN > bestN) { best = row; bestN = rows[idx]._gsN; }
    }
    rows.forEach(function (r) { delete r._gsN; });
    return bestN >= 2 ? best : null;
  }

  // Copy Steam's class names from an item that has an icon (e.g. Play Time) so ours looks native.
  function templateFrom(row) {
    for (var i = 0; i < row.children.length; i++) {
      var item = row.children[i];
      if (item.children.length !== 2) continue;
      var icon = item.children[0], text = item.children[1];
      if (isPair(text) && !isPair(icon)) {
        return { item: item.className, icon: icon.className, text: text.className,
                 label: text.children[0].className, value: text.children[1].className };
      }
    }
    return null;
  }

  function makeBadge(app, row) {
    var t = templateFrom(row);
    var b = h("div", t ? t.item : "gs-plain");
    b.id = BADGE_ID;
    b.setAttribute("data-app", app);
    b.setAttribute("role", "button");
    b.setAttribute("tabindex", "0");
    var icon = h("div", (t ? t.icon + " " : "") + "gs-badge-icon");
    icon.appendChild(cloudIcon(24));
    var text = h("div", t ? t.text : "");
    text.appendChild(h("div", (t ? t.label + " " : "") + "gs-badge-label", "gamesync"));
    text.appendChild(h("div", (t ? t.value + " " : "") + "gs-badge-value", ""));
    b.appendChild(icon);
    b.appendChild(text);
    function open(e) {
      e.preventDefault();
      e.stopPropagation();
      focusApp = app;
      if (panelOpen()) closePanel();
      expanded[app] = true;   // opened from this game's page: show its details right away
      openPanel();
      loadDetail(app);
    }
    b.addEventListener("click", open);
    b.addEventListener("keydown", function (e) { if (e.key === "Enter" || e.key === " ") open(e); });
    return b;
  }

  function badgeText(g) {
    var running = busy[g.app];
    if (running) return running === "pull" ? "Downloading…" : running === "push" ? "Uploading…" : "Working…";
    var s = g.saves || {};
    if (g.state === "synced") return s.cloud_time ? "In sync · uploaded " + ago(s.cloud_time) : "In sync";
    if (g.state === "playing") return "Syncs when you close the game";
    return g.state_text || g.state;
  }

  function paintBadge() {
    var b = document.getElementById(BADGE_ID);
    if (!b) return;
    var g = synced(b.getAttribute("data-app"));
    if (!g) { b.remove(); return; }
    var level = STATE_LEVEL[g.state] || "muted";
    b.classList.remove("ok", "warn", "info", "err", "muted");
    b.classList.add(level);
    b.classList.toggle("syncing", !!busy[g.app]);
    var v = b.querySelector(".gs-badge-value");
    if (v) v.textContent = T(badgeText(g));
    var a = g.achievements || {}, s = g.saves || {};
    var tip = ["gamesync: " + (g.state_text || g.state)];
    if (s.cloud_rev) tip.push("Saves uploaded " + ago(s.cloud_time) +
      (s.cloud_host ? (last && s.cloud_host === last.host ? " from this PC" : " from " + s.cloud_host) : ""));
    if (a.total) tip.push(Math.max(a.local || 0, a.cloud || 0) + "/" + a.total + " achievements in the cloud copy");
    tip.push("Click for details");
    b.title = tip.map(T).join("\n");
  }

  var badgeRefreshedFor = null;
  function badgeTick() {
    var app = pageApp();
    var b = document.getElementById(BADGE_ID);
    if (!app || !synced(app)) {
      if (b) b.remove();
      // a game page we don't know yet: maybe it was set up since the last check
      if (app && last && badgeRefreshedFor !== app && Date.now() - loadedAt > 20000) {
        badgeRefreshedFor = app;
        refresh();
      }
      return;
    }
    if (b && b.getAttribute("data-app") === app && visible(b)) return;
    if (b) b.remove();
    var row = findStatsRow();
    if (!row) return;
    row.appendChild(makeBadge(app, row));
    paintBadge();
    if (badgeRefreshedFor !== app) {        // fresh numbers when you open a game's page
      badgeRefreshedFor = app;
      if (Date.now() - loadedAt > 20000) refresh();
    }
  }

  // ── "0/37 achievements" after a Steam start ───────────────────────────────
  // Lumen (GreenVapor) answers Steam's achievement calls from your local stats, numbering the
  // achievements 0, 1, 2… But it hooks in a moment after the library loads, so the first
  // achievement LIST of a game page can come from Valve instead (keys 256, 257…), and Steam
  // keeps that list for 24 h. Your unlocks then come from Lumen (keys 0, 1…), nothing matches,
  // and the page says "You've unlocked 0/37". When we see that, ask Steam to fetch again.
  var queryClient = null, achFixedAt = {};
  function findQueryClient() {
    if (queryClient) return queryClient;
    var qc = window._qc;   // Lumen keeps it here
    if (qc && typeof qc.getQueryCache === "function") return (queryClient = qc);
    var all = document.querySelectorAll("div");
    for (var i = 0; i < all.length && i < 400; i++) {
      var key = Object.keys(all[i]).find(function (k) { return k.indexOf("__reactFiber") === 0; });
      if (!key) continue;
      for (var f = all[i][key], n = 0; f && n < 400; f = f.return, n++) {
        var c = f.memoizedProps && f.memoizedProps.client;
        if (c && typeof c.getQueryCache === "function") return (queryClient = c);
      }
    }
    return null;
  }

  function achKeysMismatch(schema, user) {
    var mine = (user && user.achievements) || {}, unlocked = 0, k;
    for (k in mine) if (mine[k] && mine[k].unlocked) unlocked++;
    if (!unlocked || !schema || !schema.groups) return false;
    var listed = 0;
    for (var g = 0; g < schema.groups.length; g++) {
      var list = schema.groups[g].achievements || [];
      for (var i = 0; i < list.length; i++) {
        listed++;
        if (mine[list[i].internal_key] !== undefined) return false;   // keys line up
      }
    }
    return listed > 0;
  }

  function achFixTick() {
    var qc = findQueryClient();
    if (!qc) return;
    var byApp = {};
    qc.getQueryCache().getAll().forEach(function (q) {
      var key = q.queryKey;
      if (!Array.isArray(key) || key[0] !== "achievements" || !q.state.data) return;
      var app = key[1], e = byApp[app] || (byApp[app] = {});
      if (key[2] === "schema") e.schema = q.state.data;
      else if (key[2] === "user_achievements" && key.length === 4) (e.users = e.users || []).push(q.state.data);
    });
    Object.keys(byApp).forEach(function (app) {
      var e = byApp[app];
      if (!e.schema || !e.users) return;
      if (!e.users.some(function (u) { return achKeysMismatch(e.schema, u); })) return;
      if (Date.now() - (achFixedAt[app] || 0) < 30000) return;   // Lumen may not be hooked in yet
      achFixedAt[app] = Date.now();
      log("achievement list and your unlocks don't match for app", app, "- asking Steam to reload them");
      qc.invalidateQueries({ queryKey: ["achievements", Number(app)] });
    });
  }

  // ── the panel ─────────────────────────────────────────────────────────────
  function panelOpen() { return !!document.getElementById(PANEL_ID); }

  function togglePanel() {
    if (panelOpen()) closePanel();
    else openPanel();
  }

  function positionPanel(panel) {
    var btn = document.getElementById(BTN_ID);
    var r = btn ? btn.getBoundingClientRect() : { left: 8, bottom: 32 };
    var w = Math.min(380, window.innerWidth - 16);
    panel.style.top = Math.round(r.bottom + 6) + "px";
    panel.style.left = Math.round(Math.max(8, Math.min(r.left - 12, window.innerWidth - w - 8))) + "px";
  }

  function openPanel() {
    injectStyles();
    var panel = h("div");
    panel.id = PANEL_ID;
    panel.setAttribute("role", "dialog");
    panel.setAttribute("aria-label", "gamesync");
    document.body.appendChild(panel);
    positionPanel(panel);
    var btn = document.getElementById(BTN_ID);
    if (btn) btn.classList.add("open");
    render();
    refresh();
    outsideHandler = function (e) {
      var p = document.getElementById(PANEL_ID), b = document.getElementById(BTN_ID),
          g = document.getElementById(BADGE_ID);
      if (p && !p.contains(e.target) && !(b && b.contains(e.target)) && !(g && g.contains(e.target))) closePanel();
    };
    keyHandler = function (e) { if (e.key === "Escape") closePanel(); };
    document.addEventListener("mousedown", outsideHandler, true);
    document.addEventListener("keydown", keyHandler, true);
  }

  function closePanel() {
    var p = document.getElementById(PANEL_ID);
    if (p) p.remove();
    var b = document.getElementById(BTN_ID);
    if (b) b.classList.remove("open");
    focusApp = null;
    if (outsideHandler) document.removeEventListener("mousedown", outsideHandler, true);
    if (keyHandler) document.removeEventListener("keydown", keyHandler, true);
    outsideHandler = keyHandler = null;
  }

  var loading = false, loadError = null, loadedAt = 0;
  function refresh() {
    if (loading) return;
    loading = true;
    render();
    call("GET", "/api/overview").then(function (ov) {
      last = ov;
      loadError = null;
      loadedAt = Date.now();
    }).catch(function (e) {
      loadError = e.message;
    }).then(function () {
      loading = false;
      paintButton();
      render();
    });
  }

  function act(game, action, body) {
    busy[game.app] = action;
    delete notes[game.app];
    paintButton();
    render();
    call("POST", "/api/games/" + game.app + "/" + action, body || {}).then(function (r) {
      var msg = String((r && r.message) || "Done").split("\n").map(function (l) {
        return l.charAt(0).toUpperCase() + l.slice(1);
      }).join("\n");
      notes[game.app] = { text: msg, level: "ok" };
    }).catch(function (e) {
      notes[game.app] = { text: e.message, level: "err" };
    }).then(function () {
      delete busy[game.app];
      paintButton();
      refresh();
    });
  }

  var TIER = { native: "Native", platinum: "Platinum", gold: "Gold", silver: "Silver",
    bronze: "Bronze", borked: "Borked", pending: "Pending" };
  function mcTone(n) { return n >= 75 ? "good" : n >= 50 ? "mixed" : "bad"; }
  function reviewTone(n) { return n >= 6 ? "good" : n === 5 ? "mixed" : "bad"; }
  function pct(p) {
    var x = p < 10 ? p.toFixed(1) : String(Math.round(p));
    return (lang() === "pt" ? x.replace(".", ",") : x) + "%";
  }

  function fact(parts, title) {
    var f = h("span", "gs-fact");
    if (title) f.title = T(title);
    parts.forEach(function (x) { f.appendChild(typeof x === "string" ? document.createTextNode(x) : x); });
    return f;
  }

  // Metacritic, Steam reviews, ProtonDB and "usually play" as small chips
  function facts(info) {
    info = info || {};
    var out = h("div", "gs-facts");
    if (info.metacritic) out.appendChild(fact([h("span", "gs-mc " + mcTone(info.metacritic.score),
      String(info.metacritic.score))], "Metacritic score"));
    if (info.reviews) out.appendChild(fact([h("span", "gs-sw " + reviewTone(info.reviews.score)),
      info.reviews.percent + "%"], "Steam reviews: " + info.reviews.label + " (" + info.reviews.count + " reviews)"));
    if (info.protondb && TIER[info.protondb.tier]) out.appendChild(fact([h("span", "gs-sw " + info.protondb.tier),
      TIER[info.protondb.tier]], "How well it runs on Linux (ProtonDB)"));
    if (info.usual && info.usual.median) out.appendChild(fact(["~" + hours(info.usual.median)],
      "How long players usually play it (SteamSpy)"));
    return out.children.length ? out : null;
  }

  function line(left, right, leftCls) {
    var l = h("div", "gs-line");
    var sp = h("span", leftCls || null, left);
    sp.title = T(left);   // full text when it's cut short
    l.appendChild(sp);
    l.appendChild(h("b", null, right));
    return l;
  }

  function loadDetail(app) {
    var d = details[app];
    if (d && (d.loading || Date.now() - d.at < 60000)) return;
    details[app] = { data: d && d.data, at: Date.now(), loading: true };
    call("GET", "/api/games/" + app).then(function (r) {
      details[app] = { data: r, at: Date.now() };
    }).catch(function (e) {
      details[app] = { data: d && d.data, at: Date.now(), error: e.message };
    }).then(render);
  }

  // the "More" part of a game: playtime by PC, usual playtime, easiest achievements left
  function moreBlock(g) {
    var box = h("div", "gs-more");
    var d = details[g.app] || {};
    var r = d.data;
    if (!r) {
      box.appendChild(h("div", "gs-dim", d.error ? "Couldn't load: " + d.error : "Loading…"));
      return box;
    }
    var p = r.playtime || {};
    var mine = Math.max(p.local || 0, p.cloud || 0);
    var u = (r.info || {}).usual;
    if (u && u.median) {
      var sec = h("div");
      sec.appendChild(h("div", "gs-k", "Players usually play"));
      sec.appendChild(line("You: " + hours(mine), "~" + hours(u.median)));
      var bar = h("div", "gs-bar"), fill = h("i");
      fill.style.width = Math.min(100, Math.round(100 * mine / u.median)) + "%";
      bar.appendChild(fill);
      sec.appendChild(bar);
      sec.title = T("Median playtime of people who own it on Steam (SteamSpy estimate). Not the same as time to beat.");
      box.appendChild(sec);
    }
    if ((p.pcs || []).length) {
      var pcs = h("div");
      pcs.appendChild(h("div", "gs-k", "Playtime by PC"));
      p.pcs.forEach(function (pc) {
        var name = pc.name + (pc.this_pc ? " (this PC)" : "") +
          [pc.device, pc.os].filter(Boolean).map(function (x) { return " · " + x; }).join("");
        pcs.appendChild(line(name, hours(pc.minutes), pc.this_pc ? "gs-me" : null));
      });
      if (p.untracked) pcs.appendChild(line("Not tracked (earlier)", hours(p.untracked), "gs-dim"));
      box.appendChild(pcs);
    }
    var next = (r.achievement_list || []).filter(function (a) {
      return !a.unlocked && !a.hidden && a.percent != null;
    }).sort(function (x, y) { return y.percent - x.percent; }).slice(0, 3);
    if (next.length) {
      var ach = h("div");
      ach.appendChild(h("div", "gs-k", "Easiest achievements left"));
      next.forEach(function (a) {
        var l = line(a.name, pct(a.percent) + " have it");
        l.title = a.desc || "";
        ach.appendChild(l);
      });
      box.appendChild(ach);
    }
    if (!box.children.length) box.appendChild(h("div", "gs-dim", "Nothing more to show for this game yet."));
    return box;
  }

  function gameRow(g) {
    var row = h("div", "gs-game" + (focusApp && String(focusApp) === String(g.app) ? " gs-focus" : ""));
    row.setAttribute("data-app", g.app);
    var cap = h("div", "gs-cap");
    var art = (g.steam_art || {}).header || (g.steam_art || {}).hero;
    if (art && /^\/assets\/[\w%./-]+$/.test(art)) cap.style.backgroundImage = "url(" + JSON.stringify(art) + ")";
    row.appendChild(cap);
    var info = h("div", "gs-grow");
    info.appendChild(h("div", "gs-name", g.name));
    info.appendChild(h("span", "gs-pill " + (STATE_LEVEL[g.state] || "muted"), g.state_text || g.state));
    var s = g.saves || {}, a = g.achievements || {}, p = g.playtime || {};
    var meta = [];
    if (s.cloud_rev) {
      var from = !s.cloud_host ? "" : (last && s.cloud_host === last.host) ? " from this PC" : " from " + s.cloud_host;
      meta.push("Saves uploaded " + ago(s.cloud_time) + from);
    }
    else meta.push("No saves in the cloud yet");
    var line2 = [];
    if (a.total) line2.push(Math.max(a.local || 0, a.cloud || 0) + "/" + a.total + " achievements");
    if (p.local || p.cloud) line2.push(hours(Math.max(p.local || 0, p.cloud || 0)) + " played");
    var m = h("div", "gs-meta", meta.join(" · "));
    if (line2.length) { m.appendChild(document.createElement("br")); m.appendChild(document.createTextNode(line2.map(T).join(" · "))); }
    info.appendChild(m);
    var f = facts(g.info);
    if (f) info.appendChild(f);

    var actions = h("div", "gs-actions");
    var running = busy[g.app];
    var playing = g.state === "playing";
    function button(label, action, primary, body) {
      var b = h("button", "gs-btn" + (primary ? " primary" : ""),
        running === action ? (action === "pull" ? "Downloading…" : action === "push" ? "Uploading…" : "Working…") : label);
      b.type = "button";
      b.disabled = !!running || playing;
      b.addEventListener("click", function () { act(g, action, body); });
      actions.appendChild(b);
    }
    var host = s.cloud_host || "another PC";
    var c = g.conflict || {};
    if (g.state === "conflict" && c.via && (c.via !== "steam" || c.here !== "this PC")) {
      // Steam and Hydra on this PC (or Hydra and another PC)
      var body = c.via === "steam" ? undefined : { launcher: c.via };
      info.appendChild(h("div", "gs-note err", (s.waiting ? "The game is waiting for your choice. " : "") +
        "The saves changed in " + c.here + " and in " + c.there + " since the last sync. Keep one; the other is kept as a backup in the cloud."));
      button("Use the saves from " + c.there, "keep-cloud", true, body);
      button("Keep the saves from " + c.here, "keep-local", false, body);
    } else if (g.state === "conflict") {
      info.appendChild(h("div", "gs-note err", (s.waiting ? "The game is waiting for your choice. " : "") +
        "The saves changed on this PC and on " + host + " since the last sync. Keep one; the other is kept as a backup in the cloud."));
      button("Use the cloud saves (" + host + ")", "keep-cloud", true);
      button("Keep this PC's saves", "keep-local", false);
    } else if (g.state === "held") {
      info.appendChild(h("div", "gs-note warn", "Upload held: this PC has " + s.files + " save files, the cloud has " +
        s.cloud_files + ". Files look deleted here."));
      button("Download the cloud saves", "pull", true, { force: true });
      button("Upload anyway", "push", false, { force: true });
    } else if (g.state === "elsewhere") button("Unlock", "unlock", false);
    else if (g.installed) {
      button("Upload now", "push", g.state === "changed" || g.state === "not-uploaded");
      if (s.cloud_rev) button("Download", "pull", g.state === "cloud-newer");
    }
    var open = !!expanded[g.app];
    var more = h("button", "gs-btn", open ? "Less ▴" : "More ▾");
    more.type = "button";
    more.setAttribute("aria-expanded", String(open));
    more.addEventListener("click", function () {
      expanded[g.app] = !expanded[g.app];
      if (expanded[g.app]) loadDetail(g.app);
      render();
    });
    actions.appendChild(more);
    info.appendChild(actions);
    if (open) info.appendChild(moreBlock(g));
    if (playing) info.appendChild(h("div", "gs-note", "Syncs by itself when you close the game."));
    var n = notes[g.app];
    if (n) info.appendChild(h("div", "gs-note " + n.level, n.text));
    row.appendChild(info);
    return row;
  }

  function render() {
    var panel = document.getElementById(PANEL_ID);
    if (!panel) return;
    var oldBody = panel.querySelector(".gs-body");
    var keepScroll = oldBody ? oldBody.scrollTop : 0;
    panel.textContent = "";
    var o = overall(last);

    var head = h("div", "gs-head");
    var logo = h("span", "gs-logo");
    logo.appendChild(cloudIcon(22));
    head.appendChild(logo);
    var t = h("div", "gs-grow");
    t.appendChild(h("div", "gs-title", "gamesync"));
    t.appendChild(h("div", "gs-status " + (loadError ? "err" : o.level),
      loadError ? "Can't reach gamesync" : (loading && !last ? "Checking…" : o.text)));
    head.appendChild(t);
    var rf = h("button", "gs-icon-btn", "↻");
    rf.type = "button";
    rf.title = T("Check again");
    rf.addEventListener("click", function () {
      call("POST", "/api/refresh", {}).catch(function () {}).then(refresh);
    });
    head.appendChild(rf);
    var x = h("button", "gs-icon-btn", "✕");
    x.type = "button";
    x.title = T("Close");
    x.addEventListener("click", closePanel);
    head.appendChild(x);
    panel.appendChild(head);

    var body = h("div", "gs-body");
    if (loadError && !last) {
      body.appendChild(h("div", "gs-empty", loadError + ". Is the gamesync service running?"));
    } else if (!last) {
      body.appendChild(h("div", "gs-empty", "Loading your games…"));
    } else {
      var up = last.update;
      if (up && up.available) {
        var ub = h("div", "gs-check update");
        ub.appendChild(h("b", null, "gamesync " + up.latest + " is available"));
        ub.appendChild(h("span", null, up.how === "auto" ? "Open the dashboard and press Update now."
          : up.how === "git" ? "Update with git pull in " + up.dir + "."
          : "Run the install command again to update."));
        body.appendChild(ub);
      }
      var problems = (last.checks || []).filter(function (c) { return c.level === "warn" || c.level === "error"; });
      problems.forEach(function (c) {
        var box = h("div", "gs-check" + (c.level === "error" ? " error" : ""));
        box.appendChild(h("b", null, c.title));
        if (c.detail) box.appendChild(h("span", null, c.detail));
        body.appendChild(box);
      });
      // the bell's list ("Needs you"); system problems are shown just above already
      var needs = (last.needs || []).filter(function (x) { return x.key.indexOf("check:") !== 0; });
      if (needs.length) body.appendChild(h("div", "gs-section", "Needs you"));
      needs.forEach(function (x) {
        var box = h("div", "gs-check" + (x.level === "err" ? " error" : ""));
        box.appendChild(h("b", null, x.title));
        box.appendChild(h("span", null, x.text));
        // fixing it closes Steam, and this panel lives in Steam: that's done from the dashboard
        if (x.action === "fix-playtime") box.appendChild(h("span", null, "Fix it in the gamesync dashboard (Steam closes for a moment)."));
        var row = h("div", "gs-actions");
        if (x.app) {
          var show = h("button", "gs-btn primary", "Show");
          show.type = "button";
          show.addEventListener("click", function () {
            focusApp = x.app;
            expanded[x.app] = true;
            loadDetail(x.app);
            render();
          });
          row.appendChild(show);
        }
        if (x.can_dismiss) {
          var dis = h("button", "gs-btn", "Dismiss");
          dis.type = "button";
          dis.addEventListener("click", function () {
            dis.disabled = true;
            call("POST", "/api/needs/dismiss", { key: x.key }).then(refresh, refresh);
          });
          row.appendChild(dis);
        }
        if (row.children.length) box.appendChild(row);
        body.appendChild(box);
      });
      var games = last.games || [];
      if (games.length) {
        body.appendChild(h("div", "gs-section", games.length === 1 ? "Synced game" : "Synced games"));
        games.forEach(function (g) { body.appendChild(gameRow(g)); });
      } else {
        body.appendChild(h("div", "gs-empty",
          "No games are synced yet. Open the dashboard and press Set up on a game."));
      }
    }
    panel.appendChild(body);

    var foot = h("div", "gs-foot");
    foot.appendChild(h("span", "gs-time gs-grow", loadedAt ? "Checked " + ago(Math.floor(loadedAt / 1000)) : ""));
    var dash = h("button", "gs-btn primary", "Open dashboard");
    dash.type = "button";
    dash.addEventListener("click", function () {
      dash.disabled = true;
      dash.textContent = T("Opening…");
      call("POST", "open-dashboard", {}).then(closePanel).catch(function (e) {
        dash.disabled = false;
        dash.textContent = T("Open dashboard");
        toast("Couldn't open the dashboard", e.message, "error");
      });
    });
    foot.appendChild(dash);
    panel.appendChild(foot);
    body.scrollTop = keepScroll;
    if (focusApp) {
      var f = body.querySelector(".gs-focus");
      if (f && f.scrollIntoView) f.scrollIntoView({ block: "nearest" });
    }
  }

  // ── toasts ────────────────────────────────────────────────────────────────
  function toast(title, body, level) {
    injectStyles();
    var box = document.getElementById(TOASTS_ID);
    if (!box) {
      box = h("div");
      box.id = TOASTS_ID;
      box.setAttribute("role", "status");
      box.setAttribute("aria-live", "polite");
      document.body.appendChild(box);
    }
    var t = h("div", "gs-toast " + (level || "ok"));
    var logo = h("span", "gs-logo");
    logo.appendChild(cloudIcon(18));
    t.appendChild(logo);
    var txt = h("div", "gs-grow");
    txt.appendChild(h("b", null, title || "gamesync"));
    if (body) txt.appendChild(h("span", null, body));
    t.appendChild(txt);
    t.addEventListener("click", function () { t.remove(); });
    box.appendChild(t);
    while (box.children.length > 3) box.firstChild.remove();
    setTimeout(function () { t.remove(); }, level === "error" ? 15000 : 7000);
    if (last) refresh();   // a game just synced: update the dot
  }
  window.__gamesyncToast = toast;

  // a game launch waits for "which saves?": open the panel on that game
  window.__gamesyncFocus = function (app) {
    app = String(app);
    focusApp = app;
    expanded[app] = true;
    if (panelOpen()) closePanel();
    focusApp = app;   // closePanel() forgets it
    openPanel();
    loadDetail(app);
    refresh();
  };

  // ── start / stop ──────────────────────────────────────────────────────────
  window.__gamesyncTeardown = function () {
    closePanel();
    timers.forEach(function (id) { clearTimeout(id); clearInterval(id); });
    if (barObserver) barObserver.disconnect();
    window.removeEventListener("resize", onResize);
    [BTN_ID, BADGE_ID, TOASTS_ID, STYLE_ID].forEach(function (id) {
      var el = document.getElementById(id);
      if (el) el.remove();
    });
    Object.keys(pending).forEach(function (id) { clearTimeout(pending[id].timer); });
    delete window.__gamesyncSteam;
  };

  injectStyles();
  var tries = 0;
  (function tryAnchor() {
    if (anchor()) {
      refresh();
      return;
    }
    if (++tries <= 150) timers.push(setTimeout(tryAnchor, tries <= 30 ? 1000 : 2000));
  })();
  // keep the status dot fresh (cheap: the service caches cloud lookups)
  timers.push(setInterval(function () { if (!panelOpen()) refresh(); }, 60000));
  timers.push(setInterval(function () { try { badgeTick(); } catch (e) {} }, 1000));
  timers.push(setInterval(function () { try { achFixTick(); } catch (e) {} }, 2000));
  function onResize() {
    var p = document.getElementById(PANEL_ID);
    if (p) positionPanel(p);
  }
  window.addEventListener("resize", onResize);
  window.__gamesyncSteam = VERSION;
  log("loaded", VERSION);
})();
