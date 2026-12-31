"""Build a fake gamesync world for the README demo video: invented games, generated art,
achievements, saves with past backups, a local folder as "the cloud".

    python3 demo/build.py /tmp/gamesync-demo      # wipes and rebuilds that folder

Nothing here touches your real Steam, config or cloud: every path points into the folder.
"""

import hashlib
import json
import os
import random
import shutil
import sys
from pathlib import Path

DEMO = Path(sys.argv[1] if len(sys.argv) > 1 else "/tmp/gamesync-demo").resolve()
REPO = Path(__file__).resolve().parent.parent
ACCT = "123456789"
HOST = "gaming-pc"


def demo_env(demo: Path) -> dict:
    return {"XDG_CONFIG_HOME": str(demo / "config"), "XDG_STATE_HOME": str(demo / "state"),
            "XDG_DATA_HOME": str(demo / "data"), "XDG_CACHE_HOME": str(demo / "cache"),
            "GAMESYNC_STEAM_ROOT": str(demo / "Steam"), "GAMESYNC_ACCOUNT_ID": ACCT,
            "GAMESYNC_CR_DIR": str(demo / "no-cloudredirect"),
            "RCLONE_CONFIG": str(demo / "rclone.conf")}


def load_gamesync(demo: Path):
    """Import gamesync pointed at the demo folder, with Steam control and hostname faked."""
    os.environ.update(demo_env(demo))
    import importlib.machinery
    import importlib.util
    import socket
    loader = importlib.machinery.SourceFileLoader("gamesync", str(REPO / "gamesync"))
    spec = importlib.util.spec_from_loader("gamesync", loader)
    gs = importlib.util.module_from_spec(spec)
    loader.exec_module(gs)
    gs.steam_running = lambda: False               # never look at (or close) the real Steam
    gs.open_steam_link = lambda link: None
    gs.notify = lambda *a, **k: None
    gs.LUMEN_CEF_PORT = demo / "no-lumen"
    socket.gethostname = lambda: gs.__dict__.get("_DEMO_HOST", HOST)
    gs.this_pc = lambda: dict(DEMO_PCS[gs.__dict__.get("_DEMO_HOST", HOST)])
    return gs


# the demo's two PCs, for "Playtime by PC"
DEMO_PCS = {HOST: {"id": "demo0000gamingpc", "name": HOST, "os": "CachyOS Linux", "device": "Desktop"},
            "laptop": {"id": "demo00000laptop0", "name": "laptop", "os": "Fedora Linux", "device": "Laptop"}}

GAMES = [
    {"app": "900110", "name": "Starfall Outpost", "c1": (14, 22, 58), "c2": (255, 128, 64),
     "minutes": 2490, "story": "synced",
     "ach": ["First Light", "Signal Found", "Ore Rush", "Night Shift", "Deep Core", "Hull Patched",
             "Solar Farmer", "Lost Probe", "Sky Harvest", "Long Haul", "Quiet Orbit", "Outpost Mayor",
             "Comet Chaser", "No Lights Out", "Clockwork", "Iron Garden", "Red Giant", "Homeward",
             "Starlit", "Full Grid", "Void Walker", "Ten Moons", "Last Beacon", "Starfall"],
     "unlocked": 18},
    {"app": "900220", "name": "Lantern Keep", "c1": (34, 18, 44), "c2": (255, 196, 84),
     "minutes": 725, "story": "cloud-newer",
     "ach": ["Wick Lit", "Moth Friend", "Old Stairs", "Bell Ringer", "Ember Path", "Cellar Map",
             "Night Watch", "Glass Key", "Tower Top", "Silent Halls", "Ash Garden", "Warden",
             "All Lanterns", "Dawn", "Keeper"],
     "unlocked": 7},
    {"app": "900330", "name": "Tidewalker", "c1": (6, 48, 60), "c2": (110, 230, 210),
     "minutes": 318, "story": "elsewhere",
     "ach": ["Low Tide", "Shell Hoard", "Reef Runner", "Kelp Maze", "Lighthouse", "Storm Rider",
             "Pearl Diver", "Sunken Bell", "Coral Crown", "High Tide", "Moon Pull", "Tidewalker"],
     "unlocked": 4},
    {"app": "900440", "name": "Neon Courier", "c1": (30, 8, 52), "c2": (255, 64, 176),
     "minutes": 95, "story": "not-setup",
     "ach": ["First Drop", "Rain Run", "Rooftops", "Night Market", "Express", "Ghost Route",
             "Full Battery", "Courier of the Year"],
     "unlocked": 2},
]


# --------------------------------------------------------------------------- generated art

def font(size, bold=True):
    from PIL import ImageFont
    return ImageFont.truetype(f"/usr/share/fonts/noto/NotoSans-{'Black' if bold else 'Bold'}.ttf", size)


def scene(w, h, g, seed, title=True):
    """A simple poster: sky gradient, stars, a glowing sun and layered hills, plus the title."""
    from PIL import Image, ImageDraw, ImageFilter
    rnd = random.Random(seed)
    c1, c2 = g["c1"], g["c2"]
    img = Image.new("RGB", (w, h))
    d = ImageDraw.Draw(img)
    for y in range(h):
        t = y / h
        d.line([(0, y), (w, y)], fill=tuple(int(c1[i] + (c2[i] - c1[i]) * t * 0.55) for i in range(3)))
    for _ in range(int(w * h / 3000)):
        x, y = rnd.randrange(w), rnd.randrange(int(h * 0.6))
        r = rnd.choice((1, 1, 1, 2))
        d.ellipse([x, y, x + r, y + r], fill=(255, 255, 255))
    glow = Image.new("RGB", (w, h))
    gd = ImageDraw.Draw(glow)
    sx, sy, sr = int(w * rnd.uniform(0.55, 0.8)), int(h * 0.52), int(min(w, h) * 0.22)
    gd.ellipse([sx - sr * 2, sy - sr * 2, sx + sr * 2, sy + sr * 2], fill=tuple(int(v * 0.5) for v in c2))
    glow = glow.filter(ImageFilter.GaussianBlur(sr))
    img = Image.blend(img, Image.composite(glow, img, glow.convert("L")), 0.6)
    d = ImageDraw.Draw(img)
    d.ellipse([sx - sr, sy - sr, sx + sr, sy + sr], fill=c2)
    for layer in range(4):
        base = h * (0.62 + layer * 0.1)
        shade = tuple(int(c1[i] * (1.1 - layer * 0.25)) for i in range(3))
        pts, x = [(0, h)], 0
        while x <= w + 40:
            pts.append((x, base - rnd.uniform(0, h * 0.12)))
            x += rnd.randint(int(w / 14), int(w / 6))
        pts.append((w, h))
        d.polygon(pts, fill=shade)
    if title:
        f = font(max(18, int(min(w / len(g["name"]) * 1.45, h * 0.16))))
        tw = d.textlength(g["name"].upper(), font=f)
        x, y = (w - tw) / 2, h * 0.14
        d.text((x + 3, y + 3), g["name"].upper(), font=f, fill=(0, 0, 0))
        d.text((x, y), g["name"].upper(), font=f, fill=(255, 255, 255))
    return img


def logo(g):
    from PIL import Image, ImageDraw
    f = font(96)
    tw = int(ImageDraw.Draw(Image.new("RGB", (1, 1))).textlength(g["name"].upper(), font=f))
    img = Image.new("RGBA", (tw + 20, 140), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.text((14, 14), g["name"].upper(), font=f, fill=(0, 0, 0, 160))
    d.text((10, 10), g["name"].upper(), font=f, fill=(255, 255, 255, 255))
    return img


def icon(g, i, gray=False):
    from PIL import Image, ImageDraw
    rnd = random.Random(f"{g['app']}-{i}")
    img = scene(64, 64, g, f"{g['app']}-icon-{i}", title=False)
    d = ImageDraw.Draw(img)
    shape = i % 4
    c = (255, 255, 255)
    if shape == 0:
        d.ellipse([18, 14, 46, 42], outline=c, width=4)
    elif shape == 1:
        d.polygon([(32, 10), (40, 28), (58, 30), (44, 42), (48, 58), (32, 48), (16, 58), (20, 42),
                   (6, 30), (24, 28)], fill=c)
    elif shape == 2:
        d.polygon([(32, 8), (54, 32), (32, 56), (10, 32)], outline=c, width=4)
    else:
        d.rectangle([16 + rnd.randint(0, 4), 18, 48, 46], outline=c, width=4)
    if gray:
        img = img.convert("L").point(lambda v: v * 0.55).convert("RGB")
    return img


# --------------------------------------------------------------------------- the world

LOCALCONFIG_HEAD = '"UserLocalConfigStore"\n{\n\t"Software"\n\t{\n\t\t"Valve"\n\t\t{\n\t\t\t"Steam"\n\t\t\t{\n\t\t\t\t"apps"\n\t\t\t\t{\n'
LOCALCONFIG_TAIL = '\t\t\t\t}\n\t\t\t}\n\t\t}\n\t}\n}\n'


# made-up scores, saved where gamesync keeps the real ones, so the demo never asks
# Steam/ProtonDB about games that don't exist
INFO = {"900110": (88, "Overwhelmingly Positive", 96, 9, 48210, "platinum"),
        "900220": (79, "Very Positive", 89, 8, 12650, "gold"),
        "900330": (71, "Mostly Positive", 76, 6, 3120, "silver"),
        "900440": (None, "Mixed", 64, 5, 845, "platinum")}


USUAL = {"900110": 1980, "900220": 840, "900330": 1260, "900440": 2400}   # minutes


def demo_info(app, g, count, t):
    mc, label, pct, score, reviews, tier = INFO[app]
    rarity = {f"ACH_{i:02d}": round(max(0.4, 92 * (0.8 ** i)), 1) for i in range(count)}
    entry = lambda data: {"time": t + 10 * 86400, "data": data}   # stays fresh for the recording
    info = {"steam": entry({"metacritic": {"score": mc, "url": ""}} if mc else {}),
            "reviews": entry({"label": label, "percent": pct, "count": reviews, "score": score}),
            "protondb": entry({"tier": tier, "trending": tier, "reports": reviews // 40, "confidence": "strong"}),
            "rarity": entry(rarity),
            "steamspy": entry({"median": USUAL[app], "average": USUAL[app] + 70, "owners": "1,000,000 .. 2,000,000"})}
    path = DEMO / "cache/gamesync/info" / f"{app}.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(info))


def demo_extra_saves(steam, app, folder):
    """Starfall Outpost also keeps saves in its Proton folder (found through Ludusavi's list)."""
    index = DEMO / "cache/gamesync/ludusavi/index.json"
    index.parent.mkdir(parents=True, exist_ok=True)
    data = json.loads(index.read_text()) if index.exists() else {}
    if app == "900110":
        user = steam / "steamapps/compatdata" / app / "pfx/drive_c/users/steamuser"
        saves = user / "AppData/Roaming" / folder / "Saves"
        saves.mkdir(parents=True)
        for i in range(3):
            (saves / f"profile{i}.sav").write_bytes(os.urandom(4096 + 1500 * i))
        (user / "Documents/My Games").mkdir(parents=True)
        (user / "Documents/My Games/notes.txt").write_text("demo")
        data[app] = {"name": "Starfall Outpost", "registry": False, "files": {
            f"<winAppData>/{folder}/Saves": ["windows"], "<winDocuments>/My Games": ["windows"]}}
    index.write_text(json.dumps(data))
    (index.parent / "meta.json").write_text(json.dumps({"checked": 4102444800, "games": len(data)}))


# made-up player reports for launch option tips (same shape as ProtonDB's monthly file)
TIPS = {"900110": [("PROTON_ENABLE_WAYLAND=1 PROTON_ENABLE_HDR=1 %command%", 14),
                   ("gamemoderun %command%", 9), ("PROTON_DLSS_UPGRADE=1 %command%", 6),
                   ("mangohud %command% -skipintro", 5), ("PROTON_ENABLE_NVAPI=0 %command%", 3),
                   ("PROTON_ENABLE_NVAPI=1 %command%", 4), ("", 38)],
        "900220": [("PROTON_USE_NTSYNC=1 %command%", 5), ("", 30)],
        "900330": [("", 20)], "900440": [("%command% -dx11", 7), ("", 12)]}


def demo_launch_tips(gs, real_now):
    reports = [{"app": {"steam": {"appId": app}}, "timestamp": real_now - 86400 * (i % 200),
                "responses": {"verdict": "yes", "launchOptions": lo, "isImpactedByAntiCheat": "no"},
                "systemInfo": {"gpu": ("NVIDIA GeForce RTX 4070", "AMD Radeon RX 7800 XT")[i % 3 == 0]}}
               for app, rows in TIPS.items() for lo, n in rows for i in range(n * 2)]
    d = DEMO / "cache/gamesync/protondb"
    d.mkdir(parents=True, exist_ok=True)
    (d / "index.json").write_text(json.dumps(gs.pdb_index(reports)))
    (d / "meta.json").write_text(json.dumps({"checked": 4102444800, "source": "demo", "games": len(TIPS)}))


def demo_history(gs, game, real_now):
    """A believable play history: evening sessions over the last 4 weeks on both PCs."""
    rng = random.Random(f"history-{game.app}")
    pcs = [DEMO_PCS[HOST]["id"], DEMO_PCS["laptop"]["id"]]
    day0 = gs._dt.datetime.fromtimestamp(real_now).replace(hour=0, minute=0, second=0, microsecond=0)
    sessions = []
    for back in range(27, -1, -1):
        if rng.random() > (0.55 if back < 8 else 0.3):
            continue
        start = day0 - gs._dt.timedelta(days=back, hours=-rng.choice([12, 17, 19, 20, 21]),
                                        minutes=-rng.randrange(0, 50, 5))
        ts = int(start.timestamp())
        if ts >= real_now - 3 * 3600:
            continue
        secs = rng.randrange(25, 170, 5) * 60
        sessions.append({"start": ts, "seconds": secs, "pc": pcs[0] if rng.random() < 0.7 else pcs[1]})
    cld = game.remote.read_json(*game.r("playtime.json")) or {}
    cld["sessions"] = sessions
    game.remote.write_json(cld, *game.r("playtime.json"))


def build():
    if DEMO.exists():
        shutil.rmtree(DEMO)
    gs = load_gamesync(DEMO)
    real_now = gs.now()
    steam = DEMO / "Steam"
    user = steam / "userdata" / ACCT
    (user / "config").mkdir(parents=True)
    (steam / "steamapps").mkdir(parents=True)
    (steam / "config").mkdir(parents=True)
    (steam / "config/loginusers.vdf").write_text(
        f'"users"\n{{\n\t"{int(ACCT) + gs.STEAMID64_BASE}"\n\t{{\n\t\t"PersonaName"\t\t"Robin"\n\t\t"MostRecent"\t\t"1"\n\t}}\n}}\n')
    (steam / "config/avatarcache").mkdir()
    scene(184, 184, GAMES[0], "avatar", title=False).save(
        steam / "config/avatarcache" / f"{int(ACCT) + gs.STEAMID64_BASE}.png")
    # "gdrive:" is an rclone alias for a local folder, so the dashboard shows a normal cloud name
    (DEMO / "drive").mkdir()
    (DEMO / "rclone.conf").write_text(f"[gdrive]\ntype = alias\nremote = {DEMO / 'drive'}\n")
    desktop = DEMO / "data/applications/gamesync-steam.desktop"
    desktop.parent.mkdir(parents=True)
    desktop.write_text("[Desktop Entry]\nName=Steam (gamesync)\n")

    apps = ""
    for g in GAMES:
        apps += (f'\t\t\t\t\t"{g["app"]}"\n\t\t\t\t\t{{\n'
                 f'\t\t\t\t\t\t"LastPlayed"\t\t"{real_now - 86400}"\n'
                 f'\t\t\t\t\t\t"Playtime"\t\t"{g["minutes"] - 60}"\n\t\t\t\t\t}}\n')
    (user / "config/localconfig.vdf").write_text(LOCALCONFIG_HEAD + apps + LOCALCONFIG_TAIL)
    (steam / "steamapps/appmanifest_1493710.acf").write_text(
        '"AppState"\n{\n\t"appid"\t\t"1493710"\n\t"name"\t\t"Proton Experimental"\n}\n')

    K = gs
    demo_launch_tips(gs, real_now)
    for g in GAMES:
        app = g["app"]
        folder = g["name"].replace(" ", "")
        (steam / f"steamapps/appmanifest_{app}.acf").write_text(
            f'"AppState"\n{{\n\t"appid"\t\t"{app}"\n\t"name"\t\t"{g["name"]}"\n'
            f'\t"installdir"\t\t"{folder}"\n}}\n')
        demo_extra_saves(steam, app, folder)
        art = steam / "appcache/librarycache" / app / hashlib.sha1(app.encode()).hexdigest()
        art.mkdir(parents=True)
        scene(600, 900, g, app).save(art / "library_600x900.jpg", quality=88)
        scene(460, 215, g, app).save(art / "library_header.jpg", quality=88)
        scene(1920, 620, g, app, title=False).save(art / "library_hero.jpg", quality=85)
        logo(g).save(art / "logo.png")

        bits, names = [], []
        for i, name in enumerate(g["ach"]):
            ic = hashlib.sha1(f"{app}-{i}".encode()).hexdigest() + ".jpg"
            icg = hashlib.sha1(f"{app}-{i}-gray".encode()).hexdigest() + ".jpg"
            cache = DEMO / "cache/gamesync/icons" / app
            cache.mkdir(parents=True, exist_ok=True)
            icon(g, i).save(cache / ic, quality=90)
            icon(g, i, gray=True).save(cache / icg, quality=90)
            bits.append((str(i), K.KV_NONE, [("bit", K.KV_INT, i), ("name", K.KV_STRING, f"ACH_{i:02d}"),
                                             ("display", K.KV_NONE, [
                ("name", K.KV_NONE, [("english", K.KV_STRING, name)]),
                ("desc", K.KV_NONE, [("english", K.KV_STRING, f"Earned in {g['name']}")]),
                ("hidden", K.KV_STRING, "0"), ("icon", K.KV_STRING, ic), ("icon_gray", K.KV_STRING, icg)])]))
            names.append(name)
        schema = [(app, K.KV_NONE, [("stats", K.KV_NONE, [("1", K.KV_NONE, [
            ("id", K.KV_INT, 1), ("bits", K.KV_NONE, bits)])])])]
        (steam / "appcache/stats").mkdir(parents=True, exist_ok=True)
        (steam / f"appcache/stats/UserGameStatsSchema_{app}.bin").write_bytes(K.kv_dump(schema))
        demo_info(app, g, len(names), real_now)

        if g["story"] == "not-setup":   # played a little before gamesync
            t = real_now - 86400
            (steam / f"appcache/stats/UserGameStats_{ACCT}_{app}.bin").write_bytes(K.stats_to_bin(
                {1: {"type": K.KV_INT, "data": (1 << g["unlocked"]) - 1,
                     "times": {i: t + i * 900 for i in range(g["unlocked"])}}}))
        saves = user / app / "remote"
        saves.mkdir(parents=True)
        (saves / "slot1.sav").write_bytes(os.urandom(2048))
        (saves / "profile.sav").write_bytes(os.urandom(512))
        (saves / "settings.ini").write_text("[video]\nfullscreen=1\n")

    cfg = gs.load_config()
    cfg.update({"remote": "gdrive:GameSync", "cloudredirect": "off", "steam_button": False,
                "ui_port": 47900, "account_id": ACCT, "setup_done": True})
    gs.save_config({k: cfg[k] for k in ("remote", "cloudredirect", "steam_button", "ui_port",
                                        "account_id", "setup_done")})
    cfg = gs.load_config()

    day = 86400
    for g in GAMES:
        if g["story"] == "not-setup":
            continue
        app = g["app"]
        game = gs.Game(app, cfg)
        shots = user / "760/remote" / app / "screenshots"
        shots.mkdir(parents=True)
        # sessions over the last week, alternating between this PC and the laptop
        sessions = [(-6 * day - 5000, "laptop"), (-5 * day, HOST), (-3 * day - 9000, "laptop"),
                    (-2 * day + 3000, HOST), (-1 * day + 600, HOST), (-3 * 3600, HOST)]
        per = max(1, g["unlocked"] // len(sessions))
        unlocked, minutes = {}, 60
        for n, (offset, host) in enumerate(sessions):
            t = real_now + offset
            gs.now = lambda t=t: t
            gs._DEMO_HOST = host
            for i in range(len(unlocked), min(g["unlocked"], len(unlocked) + per + (n == len(sessions) - 1) * 99)):
                unlocked[i] = t - 600 + i
            before, minutes = minutes, g["minutes"] * (n + 1) // len(sessions)
            data = sum(1 << i for i in unlocked)
            (steam / f"appcache/stats/UserGameStats_{ACCT}_{app}.bin").write_bytes(
                gs.stats_to_bin({1: {"type": K.KV_INT, "data": data, "times": dict(unlocked)}}))
            gs.write_playtime(game.localconfig, app, minutes, t)
            (game.saves / "slot1.sav").write_bytes(os.urandom(2048))
            shot = shots / f"{gs.stamp(t - 120)}_1.jpg"
            scene(1280, 720, g, f"{app}-shot-{n}", title=False).save(shot, quality=82)
            os.utime(shot, (t - 120, t - 120))
            if n == 0:
                gs.do_action(app, "setup", {}, cfg)
            else:
                gs.do_action(app, "push", {}, cfg)
            if n >= 2:   # the first sessions were "before gamesync counted per PC"
                gs.push_session_playtime(game, before, t - (minutes - before) * 60, t, {})

        demo_history(gs, game, real_now)

        if g["story"] == "cloud-newer":   # the laptop played after this PC's last sync
            before_state, older = game.state(), (game.saves / "slot1.sav").read_bytes()
            t = real_now - 40 * 60
            gs.now, gs._DEMO_HOST = (lambda: t), "laptop"
            (game.saves / "slot1.sav").write_bytes(os.urandom(2048))
            gs.push_saves(game)
            game.save_state(**before_state)                    # this PC still saw the older revision…
            (game.saves / "slot1.sav").write_bytes(older)      # …and still has that save
        if g["story"] == "elsewhere":
            game.remote.write_json({"host": "living-room-pc", "pid": 4242, "time": real_now - 25 * 60},
                                   *game.r("lock.json"))

    print(f"demo world ready in {DEMO}")


if __name__ == "__main__":
    build()
