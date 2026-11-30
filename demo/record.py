"""Record the README demo: drives the demo dashboard in a headless browser, captures frames,
and turns them into an MP4 and a GIF with ffmpeg.

    python3 demo/record.py /tmp/gamesync-demo out/        # demo/serve.py must be running
    python3 demo/record.py /tmp/gamesync-demo out/ --shot  # one screenshot per step (to check)
"""

import base64
import json
import os
import shutil
import signal
import subprocess
import sys
import tempfile
import threading
import time
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build  # noqa: E402

DEMO = Path(sys.argv[1]).resolve()
OUT = Path(sys.argv[2]).resolve()
SHOT_MODE = "--shot" in sys.argv
W, H = 1280, 800
FPS = 12
BROWSERS = ["brave", "brave-origin", "chromium", "google-chrome-stable", "google-chrome"]

gs = build.load_gamesync(DEMO)

# a fake mouse pointer, so viewers can follow the clicks
CURSOR_JS = r"""
(() => {
  if (window.__demo) return;
  const c = document.createElement('div');
  c.id = '__demo_cursor';
  c.innerHTML = '<svg width="26" height="26" viewBox="0 0 24 24"><path d="M4 2l15 11-6.5 1 4 7.5-3 1.5-4-7.5L4 20z" fill="#fff" stroke="#111" stroke-width="1.5" stroke-linejoin="round"/></svg>';
  Object.assign(c.style, {position: 'fixed', left: '640px', top: '420px', zIndex: 2147483647,
    pointerEvents: 'none', transition: 'left .7s cubic-bezier(.4,0,.2,1), top .7s cubic-bezier(.4,0,.2,1), transform .12s',
    filter: 'drop-shadow(0 2px 3px rgba(0,0,0,.4))'});
  document.documentElement.appendChild(c);
  const find = (sel, text) => {
    const els = [...document.querySelectorAll(sel)].filter(e => e.offsetParent !== null);
    return text ? els.find(e => e.textContent.trim().includes(text)) : els[0];
  };
  // an open <dialog> sits above everything, so the cursor has to live inside it then
  const host = () => {
    const h = document.querySelector('dialog[open]') || document.documentElement;
    if (c.parentNode !== h) h.appendChild(c);
  };
  window.__demo = {
    find,
    move(sel, text) {
      host();
      const e = find(sel, text);
      if (!e) return 'missing ' + sel + ' ' + (text || '');
      e.scrollIntoView({block: 'nearest', behavior: 'smooth'});
      const r = e.getBoundingClientRect();
      c.style.left = (r.left + Math.min(r.width / 2, 60)) + 'px';
      c.style.top = (r.top + r.height / 2) + 'px';
      return 'ok';
    },
    point(e) {   // move to an element (for hovering one picked by script)
      host();
      e.scrollIntoView({block: 'nearest', behavior: 'smooth'});
      const r = e.getBoundingClientRect();
      c.style.left = (r.left + r.width / 2) + 'px';
      c.style.top = (r.top + r.height * 0.6) + 'px';
      e.dispatchEvent(new PointerEvent('pointerenter'));
      e.dispatchEvent(new MouseEvent('mouseover', {bubbles: true}));
      return 'ok';
    },
    leave(e) { e.dispatchEvent(new PointerEvent('pointerleave')); return 'ok'; },
    click(sel, text) {
      host();
      const e = find(sel, text);
      if (!e) return 'missing ' + sel + ' ' + (text || '');
      c.style.transform = 'scale(.8)';
      setTimeout(() => c.style.transform = '', 150);
      e.click();
      return 'ok';
    },
    scroll(y) { window.scrollTo({top: y, behavior: 'smooth'}); return 'ok'; },
  };
})();
"""


class Browser:
    def __init__(self):
        exe = next((shutil.which(b) for b in BROWSERS if shutil.which(b)), None)
        if not exe:
            raise SystemExit("no Chromium-based browser found")
        self.profile = tempfile.mkdtemp(prefix="gamesync-rec-")
        self.proc = subprocess.Popen(
            [exe, "--headless=new", f"--user-data-dir={self.profile}", "--remote-debugging-port=9334",
             f"--window-size={W},{H}", "--force-device-scale-factor=1", "--hide-scrollbars",
             "--no-first-run", "--no-default-browser-check", "--disable-extensions",
             "--force-color-profile=srgb", "--blink-settings=preferredColorScheme=0", "about:blank"],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            start_new_session=True)   # its own process group, so close() can stop all its helpers
        for _ in range(50):
            try:
                with urllib.request.urlopen("http://127.0.0.1:9334/json/list", timeout=1) as r:
                    page = next(t for t in json.loads(r.read()) if t["type"] == "page")
                break
            except (OSError, StopIteration, ValueError):
                time.sleep(0.2)
        else:
            raise SystemExit("browser didn't start")
        self.ws = gs.CdpSocket(page["webSocketDebuggerUrl"])
        threading.Thread(target=self._reader, daemon=True).start()
        self.ws.request("Emulation.setDeviceMetricsOverride",
                        {"width": W, "height": H, "deviceScaleFactor": 1, "mobile": False})
        self.ws.request("Emulation.setEmulatedMedia",
                        {"features": [{"name": "prefers-color-scheme", "value": "dark"}]})
        self.frames: list[tuple[float, bytes]] = []
        self.recording = False
        self.offset = 0.0          # time cut out while paused (a page reload)

    def _reader(self):
        try:
            while True:
                self.ws.recv()
        except (OSError, ValueError):
            pass

    def js(self, expr):
        r = self.ws.request("Runtime.evaluate", {"expression": expr, "returnByValue": True,
                                                 "awaitPromise": True}, timeout=20)
        if "exceptionDetails" in r:
            raise RuntimeError(r["exceptionDetails"])
        return r.get("result", {}).get("value")

    def go(self, url):
        self.ws.request("Page.navigate", {"url": url})
        time.sleep(1.5)

    def shot(self) -> bytes:
        r = self.ws.request("Page.captureScreenshot", {"format": "jpeg", "quality": 92}, timeout=10)
        return base64.b64decode(r["data"])

    def start(self):
        self.recording = True

        def loop():
            while self.recording:
                t = time.monotonic()
                try:
                    self.frames.append((t - self.offset, self.shot()))
                except OSError:
                    pass
                time.sleep(max(0, 1 / FPS - (time.monotonic() - t)))
        self.rec = threading.Thread(target=loop, daemon=True)
        self.rec.start()

    def stop(self):
        self.recording = False
        self.rec.join()

    def pause(self):
        """Stop capturing (screenshots stall while a page reloads)."""
        if self.recording:
            self.stop()
            self.paused_at = time.monotonic()

    def resume(self, hold=0.4):
        """Capture again; the paused time is cut, except `hold` seconds on the last frame."""
        if getattr(self, "paused_at", None) is not None:
            self.offset += max(0.0, time.monotonic() - self.paused_at - hold)
            self.paused_at = None
            self.start()

    def close(self):
        try:
            os.killpg(self.proc.pid, signal.SIGTERM)
            self.proc.wait(timeout=5)
        except (ProcessLookupError, subprocess.TimeoutExpired):
            try:
                os.killpg(self.proc.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
        shutil.rmtree(self.profile, ignore_errors=True)


def login_url() -> str:
    info = json.loads((DEMO / "state/gamesync/service.json").read_text())
    return gs.open_dashboard(info, no_open=True)


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    b = Browser()
    step = 0

    def mark(name):
        nonlocal step
        if SHOT_MODE:
            step += 1
            (OUT / f"step{step:02d}-{name}.jpg").write_bytes(b.shot())

    def cursor():
        b.js(CURSOR_JS)

    def click(sel, text=None, pause=1.0):
        cursor()
        r = b.js(f"__demo.move({json.dumps(sel)}, {json.dumps(text)})")
        if r != "ok":
            raise SystemExit(r)
        time.sleep(0.9)
        b.js(f"__demo.click({json.dumps(sel)}, {json.dumps(text)})")
        time.sleep(pause)

    def hover(sel, text=None, pause=0.8):
        cursor()
        r = b.js(f"__demo.move({json.dumps(sel)}, {json.dumps(text)})")
        if r != "ok":
            raise SystemExit(r)
        time.sleep(pause)

    def scroll(y, pause=1.2):
        b.js(f"__demo.scroll({y})")
        time.sleep(pause)

    b.go(login_url())
    time.sleep(1.5)
    cursor()
    if not SHOT_MODE:
        b.start()
    import scenario
    scenario.run(b, click, hover, scroll, mark, time.sleep)
    if not SHOT_MODE:
        b.stop()
    b.close()
    if not SHOT_MODE:
        encode(b.frames)


def encode(frames):
    tmp = Path(tempfile.mkdtemp(prefix="gamesync-frames-"))
    lines = []
    for i, (t, data) in enumerate(frames):
        f = tmp / f"{i:05d}.jpg"
        f.write_bytes(data)
        dur = (frames[i + 1][0] - t) if i + 1 < len(frames) else 1.5
        lines += [f"file '{f}'", f"duration {dur:.3f}"]
    lines.append(f"file '{tmp / f'{len(frames) - 1:05d}.jpg'}'")
    (tmp / "list.txt").write_text("\n".join(lines) + "\n")
    mp4, gif = OUT / "demo.mp4", OUT / "demo.gif"
    run = lambda *a: subprocess.run(["ffmpeg", "-y", "-loglevel", "error", *a], check=True)
    run("-f", "concat", "-safe", "0", "-i", str(tmp / "list.txt"), "-vf", f"fps=30,format=yuv420p",
        "-c:v", "libx264", "-crf", "20", "-preset", "slow", "-movflags", "+faststart", str(mp4))
    run("-i", str(mp4), "-vf", "fps=12,scale=960:-1:flags=lanczos,split[a][b];"
        "[a]palettegen=max_colors=160:stats_mode=diff[p];[b][p]paletteuse=dither=bayer:bayer_scale=4:diff_mode=rectangle",
        str(gif))
    shutil.rmtree(tmp, ignore_errors=True)
    for f in (mp4, gif):
        print(f"{f}  {f.stat().st_size / 1e6:.1f} MB")


if __name__ == "__main__":
    main()
