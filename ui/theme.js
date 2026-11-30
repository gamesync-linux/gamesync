/* gamesync dashboard theme. Loaded first (not deferred) so the page never flashes the wrong
   colours. "auto" follows the system's dark/light setting, also when it changes. */
(function () {
  "use strict";
  var KEY = "gamesync-theme";
  var THEMES = ["auto", "dark", "light", "steam", "catppuccin", "catppuccin-latte", "oled"];
  var mq = window.matchMedia ? window.matchMedia("(prefers-color-scheme: light)") : null;

  function saved() {
    try {
      var t = localStorage.getItem(KEY);
      return THEMES.indexOf(t) >= 0 ? t : "auto";
    } catch (e) {
      return "auto";   // private window or blocked storage
    }
  }

  function apply(t) {
    var real = t === "auto" ? (mq && mq.matches ? "light" : "dark") : t;
    document.documentElement.setAttribute("data-theme", real);
  }

  apply(saved());
  if (mq && mq.addEventListener) {
    mq.addEventListener("change", function () { if (saved() === "auto") apply("auto"); });
  }

  window.gsTheme = {
    themes: THEMES,
    get: saved,
    set: function (t) {
      if (THEMES.indexOf(t) < 0) return;
      try { localStorage.setItem(KEY, t); } catch (e) { /* still applies to this page */ }
      apply(t);
    }
  };
})();
