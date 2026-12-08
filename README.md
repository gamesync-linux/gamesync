# gamesync

**Play on one Linux PC, continue on another.** gamesync keeps your Steam **saves,
achievements and playtime** in your own cloud (Google Drive, OneDrive or Dropbox), and
brings them back on your other PC.

- 💾 **Saves** — downloaded before a game starts, uploaded when it closes.
- 🏆 **Achievements** — combined from all your PCs. An unlock is never removed.
- ⏱️ **Playtime** — Steam's "Play time" follows you to the other PC, and the dashboard shows
  how long you played on each one ("21 h on Desktop · Omarchy, 7 h on Steam Deck").
- 🛟 **Safe** — it keeps backups of your saves, and stops two PCs from overwriting each other.
- 🐉 **Hydra Launcher too** — a game you play both in Steam and in Hydra is one game: the
  same saves, achievements and playtime, and you choose when both have progress.
- ⭐ **Game info** — Metacritic and Steam review scores, how well each game runs on Linux
  (ProtonDB), how rare each of your achievements is, and how long players usually play it.

![gamesync dashboard: download newer saves from another PC, your play this month, playtime by PC and scores, sync a save folder found inside Proton, restore a backup, the easiest achievements left, play history, and the page in Portuguese](docs/demo.gif)

<sub>Demo with made-up games. Rebuild it with the scripts in [`demo/`](demo/).</sub>

## Install

**1. Open a terminal and paste this line:**

```bash
curl -fsSL https://raw.githubusercontent.com/gamesync-linux/gamesync/main/get.sh | bash
```

No `curl`? Use `wget -qO- https://raw.githubusercontent.com/gamesync-linux/gamesync/main/get.sh | bash`.

It finds out which Linux you have and installs what's missing. If it needs your password,
it tells you what it will install and asks first. Then a welcome page opens in your browser.

**2. Connect your cloud.** Click **Google Drive**, **OneDrive** or **Dropbox** and sign in.

**3. Pick your games.** Tick the games you want to sync and press **Set up**. Steam closes for
a moment and opens again by itself.

**That's it — play as usual.** When you close a game, gamesync uploads everything in a few
seconds. If something goes wrong, you get a notification.

> Works on Ubuntu, Linux Mint, Pop!_OS, Debian, Fedora, Nobara, Bazzite, Arch, CachyOS,
> Omarchy, EndeavourOS, Manjaro, openSUSE and SteamOS (Steam Deck).
> Not supported yet: the **Flatpak** version of Steam.

**Steam Deck:** install it in Desktop Mode (Konsole) with the same line. The installer asks
once to keep gamesync running when you switch to Game Mode (`loginctl enable-linger`); the
dashboard shows a **Keep it running** button if that's off. Games then sync in Game Mode too.
In Game Mode you don't see the dashboard, so a "Which saves do you want to keep?" question
(both PCs changed the saves) starts the game with the Deck's saves after 2 minutes and waits
for your choice in the dashboard next time you're in Desktop Mode. *Not tested on a real Deck
yet; tell us how it goes.*

## On your other PC

Do the same three steps. Sign in to the **same cloud account** and pick the **same games**.
Your playtime and achievements come over right away, and your saves the first time you
press **Play**.

## Using gamesync

You don't have to do anything: it works by itself when you play. To see what's going on:

- **The dashboard:** open **gamesync** from your app menu. It shows every game, your
  achievements, and your save backups, with a **Restore** button for each one.
- **In Steam** ([details](#inside-steam)): a small ☁ button in the menu bar (green
  dot = everything is in sync), a **GAMESYNC** line on each synced game's page, and a short
  message after a game closes.

## Questions

**Can gamesync see my files in Google Drive?**
No. It can only see the files it creates itself (a folder called `GameSync`). Nothing is
sent anywhere except your own cloud. See the [privacy policy](PRIVACY.md).

**How do I update?**
The dashboard tells you when a new version is out (it checks GitHub's releases once a day),
shows what's new, and has an **Update now** button. You can also run the install line again.
Your settings are kept. Only published [releases](https://github.com/gamesync-linux/gamesync/releases)
are installed, and each download is checked against the release's SHA256SUMS first. What
changed in each version: [CHANGELOG.md](CHANGELOG.md).

**I started a game and gamesync says "started without gamesync".**
That game's Launch Options don't have `gamesync run` (Steam reset them, or the game was
reinstalled). gamesync still locks it and uploads the saves when you close the game, but it
couldn't download newer saves first. Press **Set up** on the game in the dashboard so the
next start goes through gamesync.

**I played on two PCs and something looks wrong.**
Open the dashboard, click the game, and use **Restore** on a backup. Your current saves are
backed up first, so you can always go back.

**gamesync asks "Which saves do you want to keep?"**
The saves changed on this PC *and* on another PC since this PC last synced (for example you
played here offline). gamesync doesn't guess: it holds the game's start (up to 2 minutes) and
asks in Steam (gamesync button) and in the dashboard. Pick one; the other one is kept as a
backup in the cloud ("kept"), so nothing is lost. No choice: the game starts with this PC's
saves and nothing is uploaded until you choose.

**How do I stop syncing one game?**
Open the game in the dashboard and press **Remove from gamesync**. It takes `gamesync run`
out of the game's Launch Options (Steam closes and opens again if it's open) and the game
leaves the list on this PC. Your saves on this PC stay. The cloud copy is kept for your other
PCs, unless you tick **Also delete its cloud copy**. To sync it again, press **Set up** under
"Other installed games".

**How do I uninstall?**
In Steam, remove `gamesync run` from each game's **Launch Options** first (right-click the
game → Properties, or **Remove from gamesync** in the dashboard). Without this, those games
won't start. Then run:

```bash
systemctl --user disable --now gamesync
rm -rf ~/.local/share/gamesync ~/.local/bin/gamesync ~/.config/gamesync ~/.local/state/gamesync \
       ~/.config/systemd/user/gamesync.service ~/.local/share/applications/gamesync*.desktop \
       ~/.local/share/icons/hicolor/scalable/apps/gamesync.svg
```

Your saves stay in your cloud's `GameSync` folder until you delete it.

---

# Details

Everything below is for the curious, and for people who want to set things up by hand.

## How it works

```
   PC 1                              Cloud (rclone)                 PC 2
   ─────                             ──────────────                 ─────
   Start Steam ── gamesync steam ──► playtime, achievements ──────► restored before Steam opens
   Play game   ── gamesync run   ──► saves, achievements, playtime ► saves downloaded before the game starts
                                     (+ lock while playing)
   Close Steam ──────────────────►   playtime, achievements uploaded
```

Two small wrappers do the work:

| Wrapper | Where you put it | What it does |
|---|---|---|
| `gamesync run %command%` | the game's **Launch Options** in Steam | locks the game, downloads newer saves, runs the game, uploads saves + achievements + playtime, unlocks |
| `gamesync steam` | how you **start Steam** (installer adds a "Steam (gamesync)" launcher) | while Steam is closed: restores playtime + achievements; after Steam closes: uploads them |

Why two? Steam keeps playtime and achievements in memory and rewrites their files when it
exits, so those can only be changed safely while Steam is closed. Saves can be synced
around the game itself.

What is stored in the cloud, per game:

```
<remote>/<APPID>/
  saves/           copy of Steam's cloud-save folder for the game (userdata/<account>/<APPID>/remote)
  stats.bin        achievements (Steam's own format)
  extra.json       {"locations": [{"key": "winAppData/Game/Saves", "kind": "dir"}]}  (only when chosen)
  extra/           the other save folders, by place: extra/winAppData/Game/Saves/...
  activity.json    what each PC did with this game (uploads, downloads, backups…; newest 300)
  named.json       names of the backups you named
  playtime.json    {"minutes": ..., "last_played": ..., "pcs": {per PC: name, system, seconds played},
                    "sessions": [{start, seconds, pc}, ... the newest 1000]}
  meta.json        save revision, which PC uploaded it, when, how many files / bytes
  lock.json        only while the game is running somewhere
  backups/<date>-rev<N>/  previous saves (last 5 kept by default)
  backups/<date>[-rev<N>]-kept-<PC>/  the side you didn't pick when both PCs changed the saves
                                      (not removed with the others; the newest 10 stay)
```

### Manual install (developers)

```bash
git clone https://github.com/gamesync-linux/gamesync.git
cd gamesync
./install.sh                    # links ~/.local/bin/gamesync to this folder: git pull = update
./install.sh --remote gdrive:GameSync   # use an rclone remote you already set up
```

Then open the dashboard (`gamesync ui`) to pick games, or set a game's Launch Options by
hand: `gamesync run %command%` (keep anything you already had around it, e.g.
`MANGOHUD=1 gamesync run %command% --some-flag`), and upload the first time with
`gamesync push <APPID>`.

Installer options (environment variables for `get.sh`): `GAMESYNC_REF=v0.19.0` (a specific
release; `GAMESYNC_REF=main` installs unreleased work, unchecked), `GAMESYNC_NO_PACKAGES=1` (never use the package manager), `GAMESYNC_NO_SERVICE=1`,
`GAMESYNC_NO_OPEN=1`.

## Dashboard

Open **gamesync** from your app launcher, or run `gamesync ui`.

- **Your games**: cover art, sync status ("In sync", "Newer saves in cloud", "Open on laptop",
  "Changes not uploaded", ...), save revision, achievements (e.g. 9 of 37) and playtime, with
  the right button for each case (Sync now, Download, Set up, Remove lock).
- **Activity** (top of the page): everything gamesync did on all your PCs, newest first —
  uploads, downloads, play sessions, new achievements, backups and problems — filtered by game
  or kind.
- **The bell** next to it counts what needs you (a "which saves?" choice, a held upload, a game
  started without gamesync, a failed sync, a lock left behind) with a button to deal with each.
  The same list is at the top of the panel inside Steam.
- **Game details**: every cloud backup with a **Restore** button (your current saves are backed
  up first), **Back up now** to keep a backup under your own name ("before the final boss";
  gamesync never deletes those, you can), what gamesync did on this PC, and the full achievement list with unlock dates
  and how many players have each one (rare ones in yellow). Sort it by recent, most common or
  rarest, and see the **easiest achievements left** (the locked ones most players have).
  Locked hidden achievements stay hidden.
- **Theme**: Auto (follows your system's dark or light mode), Dark, Light, Steam (Steam's own
  blue-grey), Catppuccin Mocha, Catppuccin Latte or OLED (pure black). Pick it at the bottom of the page; each browser remembers it.
- **Language**: English or Brazilian Portuguese. It follows your browser's language; switch
  with **English · Português** at the bottom of the page (the panel inside Steam follows too).
- **Your play**: how much you played this week (and compared with last week), your streak of
  days in a row, a bar chart of the last 30 days (hover a day to see which games), and your
  recent sessions with the PC they were on. Each game has the same in its **Play history**
  tab. Counted from v0.10.0 on, for games started through `gamesync run`.
- **Playtime by PC**: how long you played on each PC, with its type and system (Desktop ·
  Omarchy, Steam Deck · SteamOS…). Counted from v0.7.0 on, for games started through
  `gamesync run`; earlier time shows as "Not tracked". `gamesync status` shows it too.
- **Scores**: Metacritic, Steam reviews and the ProtonDB rating (how well the game runs on
  Linux) on each game, each linking to its page, plus how long players usually play it next
  to your own time. See [Game info](#game-info) below.
- **Other installed games**: one click on **Set up** adds `gamesync run %command%` to the
  game's Launch Options (Steam must be closed) and uploads its saves.
- **Remove from gamesync** (in a game's details): takes the game out of its Launch Options
  and the list on this PC; you choose whether its cloud copy is kept or deleted.
- **Launch options** (a tab in a game's details): the launch options that players with the
  same kind of GPU used, from ProtonDB's reports, with a plain explanation of each and one
  click to add them. See [Launch option tips](#launch-option-tips) below.
- **System**: cloud connection, Steam folder, and warnings with one-click fixes, for example
  when CloudRedirect's copy of your achievements is missing some.

The page runs on `127.0.0.1` only. It opens through a one-time link that `gamesync ui`
creates; other websites and other devices can't use it. No fonts, scripts or trackers are
loaded from the internet. The only outside requests are achievement icons (fetched once from
Steam's image server), [game info](#game-info), and the lists for
[other save folders](#other-save-folders) and [launch option tips](#launch-option-tips), all
cached in `~/.cache/gamesync`.

### Other save folders

Many games keep their saves somewhere else than Steam's cloud folder: with Proton, often
inside the game's Proton folder (`…/compatdata/<AppID>/pfx/drive_c/users/steamuser/AppData/…`
or `Documents/…`), for native games in `~/.config` or `~/.local/share`. gamesync finds them
with [Ludusavi's list](https://github.com/mtkennerly/ludusavi-manifest) of save locations
(made from [PCGamingWiki](https://www.pcgamingwiki.com), ~30,000 Steam games), downloaded
from GitHub once a week.

The list doesn't know every game, and sometimes a game saves somewhere else on your PC
(Football Manager 27 saves in `Documents/Sports Interactive/…/games` when its Steam Cloud
setting is off, while the list only has its `AppData` cloud folder). So gamesync also watches:
after you play, the service looks at which files the game wrote in its Proton folder and its
game folder **while it was running** (logs, caches, crash reports and graphics caches are
ignored), and lists those folders too, the ones that look like saves first. When a game wrote
saves to a folder that isn't synced, the bell asks **Saves not synced?**; when a game you
played has no saves synced at all, it says **No saves synced**. Nothing leaves your PC for this.

Open a game's details: **Other save folders** lists what was found on this PC, with sizes.
Know where a game saves? Paste the folder into the box under the list and press **Add folder**:
a Linux path (`~/.local/share/Steam/steamapps/compatdata/…`) or the path as the game sees it
(`C:\Users\steamuser\Documents\My Game\Saves`, any user name, any upper/lower case).
Nothing is synced until you press **Sync these too** (or **Add folder**); after that the folders go up and down
with the rest of the saves, on all your PCs, and are part of the backups and **Restore**.

- Only saves. Files the list marks as settings (graphics, controls) stay on each PC.
- In the cloud a folder is stored by place (`extra/winAppData/<Game>/Saves`), not by full
  path, so it lands in the right spot on a PC with another Steam folder or user name.
- gamesync only writes inside the game's Proton user folder, the game's own folder, a hidden
  folder of the game in your home (`~/.game`), `~/.config` or `~/.local/share`. It refuses
  folders that are too broad (a whole `Documents` or `My Games`), private ones (`~/.ssh`,
  browser profiles…) and anything over 2,000 files or 2 GB.
- Big saves (over 200 MB, like Football Manager's ~100 MB files) keep **2** cloud backups
  instead of 5 (`keep_backups_big`), and 3 local copies instead of 10, so they don't fill your
  cloud or disk. On btrfs (Omarchy, CachyOS, Fedora, SteamOS) local copies are instant and take
  no space until the files change.
- Saves kept in the Windows registry aren't synced; the details say so when a game has them.
- Turn Ludusavi's list off with **Turn off** under the list, or `"save_finder": false` in the
  config; `"watch_saves": false` stops looking at what games wrote.

### Launch option tips

Players on [ProtonDB](https://www.protondb.com) say which launch options they used
(`PROTON_ENABLE_WAYLAND=1`, `gamemoderun`, `-dx11`…). The **Launch options** tab in a game's
details shows the ones that players with **the same GPU generation** as yours used most in
reports that say the game works, from the last 2 years (the last year counts double). Each one
has a short explanation and how many players used it.

- gamesync finds your GPU and its generation: NVIDIA RTX or GTX and older, AMD RDNA 4
  (RX 9000), RDNA 3 (RX 7000), RDNA 2 (RX 6000), RDNA 1 (RX 5000) or older, Intel, or Steam
  Deck. With two GPUs it picks the one games use (an NVIDIA card, or the AMD card with the
  most memory). When fewer than 10 players with your generation reported on a game, it uses
  all players with your GPU brand; under 5, everyone's, and the tab says so.
- Options your GPU can't use are left out: DLSS options only on RTX cards, FSR 4 only on
  RX 9000 (or its RX 7000 variant on RX 7000), NVIDIA or AMD settings only on that brand.
- It also checks whether your desktop is Wayland and whether MangoHud and GameMode are
  installed; options that need something missing are shown but can't be picked.
- When players disagree (`PROTON_ENABLE_NVAPI=1` and `=0`), both are shown and you can pick one.
- Check the ones you want and press **Save Launch Options**. Your options and
  `gamesync run` stay; settings go at the start, `gamemoderun` right before the game, game
  options at the end. Steam closes and opens again if it's open. Nothing is ever changed
  without you pressing the button.
- Options from the list that you already use are checked (**in use**); uncheck one and
  press the button to take it out again. The rest of your options and `gamesync run` stay.
- Only safe kinds of options are suggested: settings for Proton, DXVK, VKD3D, Wine, the
  graphics drivers and MangoHud, `gamemoderun`, and simple game options. Never anything
  with a file path, `LD_PRELOAD`, logging, or another program.
- These are tips from other players, not guarantees. If a game gets worse, uncheck the option
  there again (or remove it in Steam: right-click the game → Properties).

ProtonDB publishes all its reports once a month
([protondb-data](https://github.com/bdefore/protondb-data), Open Database License). Once a
week the service looks at that list on GitHub; when there's a new month, it downloads the file
(~70 MB), turns it into a small index (~3 MB, about 20,000 games, a few seconds at low
priority) and deletes the download. Nothing about you or your games is sent, and nothing is
downloaded while you're playing. Turn it off with **Turn off** in the tab, or
`"launch_tips": false` in the config.

### Game info

When you open a game's details, gamesync looks up, using only the game's AppID:

| What | From |
|---|---|
| Metacritic score | Steam's store (`store.steampowered.com`) |
| Steam review score | Steam's store API (`api.steampowered.com`) |
| ProtonDB rating (Native, Platinum, Gold…) | `protondb.com` |
| How many players have each achievement | Steam's public stats (`api.steampowered.com`) |
| How long players usually play it | [SteamSpy](https://steamspy.com) (`steamspy.com`) |

The answers are kept for 3 days, so a game is looked up at most a few times a week. Game
cards only show what is already saved, and **nothing is looked up while you're playing**.
To turn it off, press **Turn off** under the scores, or set `"game_info": false` in the config.

"Players usually play" is the median playtime of people who own the game on Steam
(SteamSpy's estimate). It is not the same as time to beat: it counts everyone, including
people who stopped early, and can be rough for new or little-known games.

**Fast sync:** the service keeps one rclone process connected (`rclone rcd`, local only,
random password). `gamesync run`, `push`, `pull` and `status` use it automatically when it's
running: a cloud call takes about 0.2 s instead of 2.5 s. Without the service everything
still works, just slower.

## Inside Steam

While the gamesync service runs, a small cloud button appears in Steam's menu bar (next to
Lumen's moon, if you use Lumen). Its dot shows the status at a glance: green when
everything is in sync, yellow when something needs a look, red for a problem.

- **Click it** for a panel with your synced games: last upload, achievements, playtime,
  scores, and **Upload now** / **Download** buttons. **More** shows how long players usually
  play it, your playtime by PC and the easiest achievements left. **Open dashboard** opens
  the full page.
- **On a synced game's library page**, a GAMESYNC item sits next to Play Time and
  Achievements ("In sync · uploaded 5 min ago"). Its icon turns yellow or red when the game
  needs a look; click it to open the panel on that game.
- **After a game closes**, a short message in the corner says the sync finished
  ("Saves uploaded · 10 achievements · 8 s") — or what went wrong.

The first time, **restart Steam once** (the dashboard shows a **Restart Steam** button) so
the gamesync button can appear.

How it works: Steam opens its DevTools port only when a file named
`.cef-enable-remote-debugging` is in its folder at startup. The service creates that file
(GreenVapor/Lumen already do), which is why Steam needs one restart. Note that this port
lets programs on this PC control the Steam window — the same as with Lumen or Millennium.
The service connects to Steam's main window on `127.0.0.1:8080` (or the port GreenVapor's
slsteam-moon moved it to, from `~/.local/share/Lumen/cef_port`), adds the button, and
answers the panel itself — the page
never gets the dashboard's login token. The panel can only read status and run
upload/download/unlock; restoring backups and setting up games stay in the dashboard. Set
`"steam_button": false` to turn it off.

## Hydra Launcher

If you also play games through [Hydra Launcher](https://github.com/hydralauncher/hydra), gamesync
keeps Hydra's copy of a game in step with Steam's (and with your other PCs). It's the same game
in gamesync, with the same cloud folder; Hydra is just a second place on your PC.

- **Nothing to set up in Hydra.** Hydra can't run `gamesync run`, so the gamesync service
  watches for games Hydra starts (Hydra starts them with umu; gamesync tells them apart from
  Steam's). The first time you play a gamesync game in Hydra, its Hydra copy is synced from then
  on. Games that are only in Hydra are listed under **Games in Hydra** in the dashboard; press
  **Sync** to add one.
- **Before you play:** while the game is closed, the service brings Hydra's copy up to date
  every couple of minutes (newer saves and achievements from Steam or another PC).
- **After you play:** when the game closes, its saves, achievements and play time are uploaded,
  like after `gamesync run`.
- **Both changed?** If Steam's copy and Hydra's copy both have progress the other doesn't,
  nothing is overwritten: the dashboard and the panel inside Steam ask which to keep, and the
  other is kept as a backup in the cloud. Saves Hydra already had before you turned this on
  count as progress too, so they're never lost.

Where things are: Hydra's games carry a Steam emulator (Goldberg/GSE) that keeps what Steam
would keep, inside Hydra's Wine prefix (`~/.config/hydralauncher/wine-prefixes/<APPID>`):

| Steam | Hydra (Steam emulator) |
|---|---|
| `userdata/<account>/<APPID>/remote` | `…/AppData/Roaming/GSE Saves/<APPID>/remote` |
| `appcache/stats/UserGameStats_….bin` | `…/AppData/Roaming/GSE Saves/<APPID>/achievements.json` (by name) |
| Steam's play time | play time measured by gamesync (counts in the cloud, history and "by PC") |

**Hydra's own play time.** Hydra counts play time in its library too. The Hydra box in a game's
details shows that number next to gamesync's: **Send to Hydra** writes Steam's / the cloud's
into Hydra's library, **Bring to gamesync** puts Hydra's into the cloud (then **Fix in Steam**
puts it in Steam). It works for any game in Hydra's library, installed there or not, and only
ever raises the number. Hydra has to be closed (it locks its library while open); the library
(`~/.config/hydralauncher/hydra-db`) is backed up to `~/.local/state/gamesync/backups/hydra-db`
before each write. This needs Node.js: gamesync uses the LevelDB module that comes with Hydra.

Other save folders (Documents, AppData…) work in both prefixes. Achievements are merged both
ways and never removed; Hydra's unlocks also reach Steam's library through CloudRedirect at
the next Steam start. gamesync only reads Hydra's own files (for game names); it never writes
to Hydra's database. If Hydra's own **Cloud save** is on for a game, turn it off there: two
syncs on the same saves can step on each other.

A game Hydra opens from the Steam library folder (`steamapps/common`) is started by Steam, not
by Hydra, so that one counts as a Steam session.

## Commands

```
gamesync run %command%     Launch Options wrapper (pull saves → play → push)
gamesync steam [args]      Start Steam with playtime/achievement sync
gamesync status [APPID]    What's on this PC vs. in the cloud
gamesync push APPID        Upload now           (--force: ignore "cloud is newer")
gamesync pull APPID        Download now         (--force: re-download even if up to date)
gamesync backup APPID NAME  Back up the saves under a name (never deleted by gamesync)
gamesync resolve APPID cloud|local   Saves changed here and in the cloud: keep one
                           (the other is kept as a cloud backup)
        … --hydra          push, pull and resolve for Hydra Launcher's copy of the game
gamesync unlock APPID      Remove a lock left by a PC that crashed
gamesync doctor            Check rclone, Steam folder, account, config
gamesync ui                Open the dashboard  (--no-open: print the link)
gamesync serve             Run the service (the installer runs it with systemd)
gamesync -n <command>      Dry run: show what would happen, change nothing
```

Example:

```
$ gamesync status
007 First Light (3768760)
  saves       : cloud rev 2 from desktop at 2026-11-27 14:55; this PC saw rev 2; 12 local files
  achievements: 5 on this PC, 5 in cloud
  playtime    : 2.8 h on this PC, 2.8 h in cloud
  lock        : free
```

After you close a game, Steam still shows it as running for a few seconds (about 5–10 s
on Google Drive) while gamesync uploads. That is normal: the game counts as running until
the upload is done. To keep this short, gamesync makes independent rclone calls at the
same time, and backs up the previous cloud saves while you play instead of after.

Games run without a terminal, so problems are shown as **desktop notifications**
(`notify-send`) and written to `~/.local/state/gamesync/gamesync.log`.

## Configuration

`~/.config/gamesync/config.json`:

```json
{
  "remote": "gdrive:GameSync",
  "steam_command": ["steam"],
  "keep_backups": 5,
  "cloudredirect": "auto"
}
```

| Key | Meaning |
|---|---|
| `remote` | rclone folder where everything is stored (set by the welcome page; an absolute folder like a NAS or Syncthing folder also works) |
| `steam_command` | how `gamesync steam` starts Steam |
| `keep_backups` | cloud backups kept per game |
| `keep_backups_big` | (optional) cloud backups kept for games with over 200 MB of saves, default `2` |
| `cloudredirect` | `"auto"`, `"off"`, or an rclone path — see below |
| `account_id` | (optional) Steam account number, if you have several accounts on one PC |
| `ui_port` | (optional) dashboard port, default `47816` |
| `steam_button` | (optional) `false` hides the gamesync button inside Steam |
| `steam_cdp_port` | (optional) Steam's DevTools port, default `8080` |
| `game_info` | (optional) `false` turns off [game info](#game-info) (scores, ProtonDB, achievement rarity, SteamSpy) |
| `lang` | (optional) `"en"` or `"pt"` (Brazilian Portuguese) for the dashboard and the panel inside Steam; `"auto"` (default) follows your browser and Steam |
| `save_finder` | (optional) `false` stops downloading Ludusavi's list of [other save folders](#other-save-folders) |
| `watch_saves` | (optional) `false` stops looking at which folders games wrote to while they ran ([other save folders](#other-save-folders)) |
| `launch_tips` | (optional) `false` stops downloading ProtonDB's reports for [launch option tips](#launch-option-tips) |
| `update_check` | (optional) `false` stops the daily check for a new gamesync version on GitHub |
| `watch_outside` | (optional) `false` stops watching for gamesync games started without `gamesync run` |
| `hydra` | games whose [Hydra Launcher](#hydra-launcher) copy is synced on this PC |
| `hydra_sync` | (optional) `false` turns off everything about Hydra Launcher |
| `removed` | games taken out with **Remove from gamesync** on this PC (hidden here even if their cloud copy is kept) |
| `setup_done` | `false` shows the welcome page again |

Environment overrides: `GAMESYNC_STEAM_ROOT`, `GAMESYNC_ACCOUNT_ID`, `GAMESYNC_HYDRA_DIR`, `GAMESYNC_HYDRA_LEVEL` (path to Hydra's `classic_level.node`), `GAMESYNC_NO_RC=1`
(don't use the service's fast engine).

## Safety

- **Lock**: while a game runs on one PC, the other PC refuses to start it and tells you why.
  If a PC crashed and left the lock behind: `gamesync unlock <APPID>`.
- **Games started without gamesync**: the service notices a gamesync game running without
  `gamesync run` (Steam puts the game's AppID in its processes' environment), tells you, locks
  it and uploads when it closes. Turn it off with `"watch_outside": false` in the config.
- **Newer cloud saves are never overwritten**: if another PC uploaded after this PC last
  synced, the upload is refused with a notification. Decide with `gamesync pull` or `gamesync push --force`.
- **This PC's progress is never overwritten either**: gamesync remembers the saves this PC
  and the cloud last had in common. If both changed since then, it asks which to keep instead
  of downloading over this PC's saves, and keeps the other side as a backup.
- **Uploads that would delete most of your cloud saves are held**: if this PC has half the
  save files (and half the size) or less compared to the cloud, nothing is uploaded and the
  dashboard offers **Download the cloud saves** or **Upload anyway**.
- **Backups**: the cloud keeps the last 5 save versions (`backups/`); before changing any
  local file gamesync copies it to `~/.local/state/gamesync/backups/`.
- Only the `Playtime` / `LastPlayed` lines of Steam's `localconfig.vdf` are edited; the rest
  of the file is left exactly as Steam wrote it.

## Using it with CloudRedirect

Keep CloudRedirect's achievements sync **on**. For games played through SLSsteam, Steam
gets their achievements from CloudRedirect (Valve's server refuses them), so with it off the
library shows no achievements. (`stm` also turns it back on every time Steam starts.)

The catch: CloudRedirect doesn't always notice new unlocks, and it hands Steam its own copy,
so an out-of-date copy erases achievements. With `"cloudredirect": "auto"`, gamesync keeps
that copy up to date:

- the gamesync service watches Steam's achievements file and adds every new unlock to
  CloudRedirect's copy within a few seconds (it only adds, never removes), for every game
  CloudRedirect tracks, even ones started without gamesync;
- after each game, `gamesync run` does the same, including unlocks from your other PCs;
- the dashboard warns if CloudRedirect's copy is missing anything, or if its sync is off.

If CloudRedirect itself uses Google Drive, its `stats.json` there is updated too. Set
`"off"` to disable all this, or an rclone path like `"gdrive:CloudRedirect"` if
CloudRedirect stores its data somewhere else.

## Limitations

- Saves are taken from Steam's cloud-save folder (`userdata/<account>/<APPID>/remote`).
  Games that only save inside their Proton prefix or install folder aren't covered yet.
- Achievements restored while Steam is already open appear after the next Steam restart.
- If you play on two PCs at the same time while offline, playtime keeps the higher value.
- Steam adds a session to its playtime only after the game (and so gamesync) has exited.
  So when the game closes, gamesync uploads its own count (playtime at start + minutes played).
  A few seconds later, when Steam saves its own number, the gamesync service uploads it if it
  is higher (it watches for this for 10 minutes after each game).
  When Steam closes, `gamesync steam` also uploads Steam's number if it is higher.
- Linux only.

## Development

```bash
python3 -m unittest discover -s tests -v
```

The achievements file is Valve's binary KeyValues format; its `crc` is CRC32 over each
stat (`u32 id, u32 value`), then each achievement block (`u32 id, u32 bits`) followed by
`u32 index, u32 unlock_time` for every unlocked achievement.

## License

MIT
