# Changelog

What changed in each version of gamesync. Each version is also a
[release on GitHub](https://github.com/gamesync-linux/gamesync/releases), and the
dashboard's update notice shows the first lines of its section.

## 0.28.1 — 2026-12-31

- **New game cards and a new game page.** Every game has its own **Play** button, on its card and when
  you open it, and the open game comes first, outlined in green. Cards show the game's art with its
  logo, playtime, last session and achievements. The open game has a wide picture with Play, Upload
  and Download, and its numbers and scores in one strip. **P** plays the selected game.
- **The dashboard knows right away that a game is open.** It shows **Playing now** with the time
  instead of the Play button, "Starting…" after you press Play, and "Syncing…" while the saves go up
  or down. Before, it took up to 5 minutes to notice, and Play stayed there.
- **Start games through Hydra** (off by default, a checkbox under "Hydra Launcher" on the System
  page). Play then asks Hydra Launcher 5, which starts the game in Steam, and opens if it was closed,
  so it counts the playtime. Only for games whose copy in Hydra is the Steam one, without extra
  launch arguments in Hydra; the others start in Steam as before.
- A game that crashed together with gamesync no longer stays as "Playing on this PC".

## 0.28.0 — 2026-12-31

- **A new dashboard, with a Hub.** It opens on your last game, with its art and a **Play** button
  (starts it through Steam), next to the state of your cloud saves, your week, your latest
  achievement and the easiest one left, recent Steam screenshots, and games to go back to. The game's
  art, blurred, is the background (the OLED theme stays pure black).
- **Pages instead of one long page:** Hub, Games, Your play, Activity and System. Language, theme and
  updates are at the bottom of System.
- **Keyboard:** arrows move between tiles and games, Enter plays or opens, M shows the details,
  Page Up and Page Down change pages.
- Your Steam name and avatar are shown at the top. They are read from Steam's files on this PC and
  not sent anywhere.
- **Several Steam accounts on one PC:** gamesync now uses the one that signed in last. Before, it
  stopped and asked for `account_id` in the settings, which still wins if you set it.

## 0.27.0 — 2026-12-28

- **Your Hydra profile can show Steam's playtime too** (off by default, a checkbox under "Hydra
  Launcher"). "Send to Hydra" only changes Hydra's library on this PC; the online profile has its
  own count, of what Hydra saw itself. When this is on, the service sets it to Steam's after each
  game, with Hydra open or closed, using your Hydra sign-in on this PC. Games Hydra imports from
  Steam by itself are left alone, and so are games with many more hours in the profile than in
  Steam. Hydra marks the corrected ones as updated by hand.

## 0.26.2 — 2026-12-26

- **Google Drive no longer refuses to delete some old backups.** The real cause of the 403 error:
  Drive refuses to delete a folder with many levels of folders inside, as in Football Manager's
  backups. gamesync now moves the deep folders up first, then deletes the backup.
- The 0.26.1 notes blamed a file made by another app. That was wrong.

## 0.26.1 — 2026-12-26

- **Old cloud backups are cleaned up again.** When Google Drive refused to delete one old backup
  (error 403: a file in it was made by another app), gamesync stopped there, so newer old backups
  piled up in the cloud. It now skips that one and deletes the rest.

## 0.26.0 — 2026-12-26

- **New "Send to Hydra" button** (shown when Hydra Launcher 5 is installed, also `gamesync hydra`).
  Hydra opens your Steam games through Steam, but doesn't know their Steam playtime and older
  achievements unless the connected account bought them. This gives it Steam's numbers, one way:
  nothing comes back from Hydra. Steam's playtime always wins; games never played in Steam keep
  Hydra's. It shows what will change first, needs Hydra closed, and backs its library up.
- **Achievements from the Goldberg Steam emulator now reach Steam** (seen with Onimusha: Way of
  the Sword). Such a game never reports to the real Steam; the emulator keeps the unlocks in
  `GSE Saves/<appid>`. gamesync reads them after each game, uploads them and gives them to
  Steam. The emulator only records unlocks when `steam_settings/achievements.json` lists the
  game's achievements.
- **Losing a game's only save no longer reaches the cloud.** Uploads that would delete most of the
  cloud saves were held only when at least 2 files were missing. A game with one real save and a
  tiny extra file slipped through. Now one missing file is enough when 5% of the size or less
  is left.
- **Reopening a game right after a session without gamesync is safe.** If it was opened again
  with gamesync while the service was still finishing the last session, the service uploaded
  saves the game was using, removed the new session's lock, and both uploads got the same
  version number. Now the new session uploads the saves of both, or waits for an upload that
  already started.

## 0.25.3 — 2026-12-23

- **Steam opens again with your Steam setup after gamesync closes it** (Fix in Steam, Set up,
  Restart Steam). gamesync reopened Steam through `xdg-open`, which skips a Steam shortcut whose
  program path is in quotes (as stm writes it) and opens the plain system Steam instead,
  without SLSsteam or CloudRedirect. gamesync now reads the shortcut itself and runs the same
  program your app launcher does.

## 0.25.2 — 2026-12-23

- **"Longest session" now means one sitting.** If a game is opened again within 15 minutes (it
  crashed or you restarted it), the runs count as one session, in the tile and in Recent
  sessions. Hover a session to see how many runs it had.
- **New "Best day" tile** next to it: the day you played the most, all sessions together, so a
  long day split into an afternoon and an evening session shows up too.

## 0.25.1 — 2026-12-19

- **No more false "started without gamesync" after a game update.** On the first launch after an
  install or update, Steam runs the game's install script before the game, without its Launch
  Options. gamesync took that for the game started without it: it showed the warning and then
  "game closed after 0 min" while the game was still starting. It now leaves the install script
  alone.
- **The gamesync badge on a game's page shows again for games whose art Steam now serves from a
  new address** (seen with Assassin's Creed Black Flag Resynced). The button at the top of Steam
  wasn't affected.

## 0.25.0 — 2026-12-08

- **Hydra Launcher support is removed.** gamesync is for Steam games again: no Hydra box, tag or
  "Games in Hydra" list in the dashboard, no `--hydra` on the command line, no Hydra play time
  transfer. Everything else from 0.24.x stays. Games you synced from Hydra keep their cloud
  copy; to play them, use Steam.
- **Achievements of Ubisoft games now reach Steam** (seen with Assassin's Creed Black Flag
  Resynced). These games unlock through Ubisoft's system, never Steam's. When the game's Ubisoft
  emulator (Goldberg UplayEmu) keeps a list of unlocks that uses Steam's achievement names,
  gamesync counts them as this PC's achievements: it uploads them, and puts them into Steam's
  file and CloudRedirect's copy.

## 0.24.2 — 2026-12-08

- **Achievements could be wiped when CloudRedirect's copy of a game had none listed yet** (seen
  with Assassin's Creed Black Flag Resynced). gamesync now builds the missing entries from
  Steam's achievement list, so CloudRedirect can't write an empty copy over Steam's at the next
  Steam start.
- **An upload was reported as failed when the cloud lock was already gone.** The saves had gone
  up fine; releasing a lock that no longer exists is no longer an error.

## 0.24.1 — 2026-12-08

- **Adding a save folder that holds files gamesync already syncs one by one** (for example save
  files found through Ludusavi's list) now works: the folder takes their place, so new save
  files in it are synced too. Before, it was refused with "is inside another folder you chose".
- Messages of games with ": " in their name (like "Mafia: The Old Country") showed only the
  part after it.
- Games that are in Hydra but not installed in Steam showed as "App <number>" in some messages
  (like after "Remove from gamesync"); they use Hydra's name now.

## 0.24.0 — 2026-12-08

- **Games played in Hydra Launcher are synced too.** The same game in Steam and in Hydra is one
  game in gamesync: the same cloud copy, with two places on your PC. When you play it in Hydra,
  gamesync notices (Hydra can't run `gamesync run`, so the service watches for it), locks it in
  the cloud like a normal launch, and uploads the saves, achievements and play time when you
  close it. Hydra's copy gets the newest saves and achievements while the game is closed, so
  progress made in Steam (or on another PC) is there the next time you start it in Hydra, and
  progress made in Hydra reaches Steam the same way.
- **When both have progress, you choose.** If Steam's copy and Hydra's copy both changed since
  they last had the same saves, nothing is overwritten: the dashboard (and the panel inside
  Steam) asks "Steam or Hydra?", and the one you don't pick is kept as a backup in the cloud.
  This also covers saves Hydra already had before you turned this on.
- **Saves:** what Steam keeps in its cloud folder, the Steam emulator of Hydra's games keeps in
  `GSE Saves/<appid>/remote` inside Hydra's Wine prefix; gamesync maps one to the other. Other
  save folders (Documents, AppData…) work in both prefixes.
- **Achievements:** the emulator's list (by achievement name) and Steam's file are merged both
  ways; nothing is ever taken away. Unlocks from Hydra also go into CloudRedirect's copy, so
  Steam shows them after its next start. They are kept by name in the cloud too
  (`unlocks.json`), for games Steam doesn't have the achievement list of on that PC.
- **Play time:** Hydra sessions count in the cloud's play time, the play history and "Playtime
  by PC". When Steam's number is behind, **Fix in Steam** brings it up.
- **Hydra's own play time counter can be moved both ways**, even for a game that is only in
  Hydra's library and not installed there: the Hydra box shows both numbers, and **Send to
  Hydra** writes Steam's / the cloud's play time into Hydra's library, while **Bring to
  gamesync** puts Hydra's into the cloud (then **Fix in Steam** puts it in Steam). The number
  only ever goes up. Hydra must be closed for this (it keeps its library locked), and its
  library is backed up first. Needs Node.js (it uses the LevelDB module Hydra ships).
- In the dashboard: a **Hydra** box in the game's details (status, Upload/Download, stop
  syncing), a Hydra tag on the card, and **Games in Hydra** to start syncing games that are
  only in Hydra. On the command line: `gamesync push|pull|resolve … --hydra`.

## 0.23.0 — 2026-12-04

- **gamesync finds saves the list doesn't know.** After you play, it looks at which folders the
  game wrote to while it was running (in its Proton folder and its game folder; logs, caches
  and crash reports ignored) and lists them under **Other save folders**, the ones that look
  like saves first. Football Manager 27 is the example: its saves are in
  `Documents/Sports Interactive/Football Manager 27/games`, which Ludusavi's list doesn't have.
  Your play sessions from before this version count too. Nothing leaves your PC for this.
- **The bell asks when saves aren't synced.** "Saves not synced?" when a game saved to a folder
  gamesync doesn't sync yet, and "No saves synced" when a game you played has none at all.
- **Add a folder yourself.** Paste a folder under **Other save folders** and press **Add folder**:
  a Linux path, or the path as the game sees it (`C:\Users\steamuser\Documents\…`).
- **Big saves.** Folders can be up to 2 GB (was 500 MB). Games with over 200 MB of saves keep 2
  cloud backups instead of 5 (`keep_backups_big`) and 3 local copies instead of 10; local copies
  are instant on btrfs. Big save files are no longer read again for every dashboard refresh.
- **Fixed: Football Manager 27's achievements showed 0.** Its achievement list file is an older
  kind, without the number fields gamesync read, so every achievement looked like the same
  one. The Achievements tab now shows the right ones (9 / 52 here) with their times and rarity.
- Fixed: the word "null" showed on some game pages (no saves yet, or no rare achievements).

## 0.22.1 — 2026-12-03

- **Achievement pictures show again for new games.** Steam moved achievement icons to a new
  address. Older games are at both the old and the new address, but newer games (Football
  Manager 27, for example) are only at the new one, so their achievements had no picture.
  gamesync now tries the new address first and the old one after it.

## 0.22.0 — 2026-12-02

- **Fix Steam's playtime from the dashboard.** Steam sometimes misses a session (it happened
  here: a 2-hour session never reached Steam's counter, while gamesync had it in the cloud).
  When Steam's playtime on this PC is 5 or more minutes behind the cloud's, the bell and the
  game's page say so, with a **Fix in Steam** button: Steam closes for a moment, gamesync writes
  the cloud's playtime into it, and Steam opens again. Not shown while the game is open, or right
  after it closes (Steam adds the session a few seconds later). Inside Steam, the panel shows the
  same item and points to the dashboard, since fixing it closes Steam.

## 0.21.0 — 2026-12-02

- **Activity page.** Everything gamesync did, for all your games and on all your PCs, newest
  first: uploads, downloads, play sessions, new achievements, backups, conflicts and problems.
  Filter by game or by kind (syncs, play, backups, problems). Open it with **Activity** at the
  top of the dashboard. Each PC also keeps its events in the game's `activity.json` in the
  cloud, so you see what your other PCs did too.
- **The bell: what needs you.** A bell at the top of the dashboard counts what's waiting for
  you: a "which saves?" choice, a held upload, a game started without gamesync, a sync that
  failed, a lock left by a PC that may have crashed, a cloud you can't reach. Each item has an
  **Open** or **Set up** button, goes away by itself once it's dealt with, and can be dismissed
  (except choices only you can make). The same list is at the top of the panel inside Steam.

## 0.20.0 — 2026-12-02

- **Named backups.** **Back up now** in a game's details (or `gamesync backup APPID NAME`)
  keeps a backup under your own name, like "before the final boss". gamesync never deletes
  named backups; you can, with the trash button. Kept copies (from choosing between two
  versions) can be deleted the same way. It backs up the saves on this PC, or the cloud's
  when this PC has none.
- **Steam Deck: gamesync keeps running in Game Mode.** Switching between Desktop and Game
  Mode can stop background programs. On SteamOS and handhelds the installer asks once to keep
  gamesync running (`loginctl enable-linger`), and the dashboard shows a **Keep it running**
  button when that's off.

## 0.19.0 — 2026-12-02

- **Games started without gamesync are caught.** If a game's Launch Options lost
  `gamesync run` (Steam reset them, a reinstall, a new PC), the game used to run with no sync
  at all. Now the gamesync service notices it, tells you (in Steam and on the desktop), locks
  the game like `gamesync run` does, and uploads the saves, achievements and playtime when
  you close it. Press **Set up** in the dashboard to fix the Launch Options for next time.
- **Updates come only from releases, and are checked.** The update notice and **Update now**
  use the published releases on GitHub, never unfinished work. The download is checked
  against the release's SHA256SUMS before anything is installed, and only the installer from
  inside that checked download runs. The installer command does the same.
- **What's new is shown.** The update notice lists the main changes of the new version.
- This changelog.

## 0.18.0 — 2026-12-02

- **This PC's progress is never overwritten.** gamesync remembers the saves this PC and the
  cloud last had in common. If both changed since then (for example you played here
  offline), it asks which to keep instead of downloading over this PC's saves: in Steam
  (gamesync button), in the dashboard, or with `gamesync resolve APPID cloud|local`. The
  game's start waits up to 2 minutes for the answer. The side you don't pick is kept as a
  backup in the cloud ("kept"), which is never removed with the other backups.
- **Uploads that would delete most of your cloud saves are held.** If this PC has half the
  save files (and half the size) or less compared to the cloud, nothing is uploaded and the
  dashboard offers **Download the cloud saves** or **Upload anyway**.

## 0.17.0 — 2026-12-01

- Launch option tips that are in use can be unchecked to take them out again.

## 0.16.2 — 2026-12-01

- Fixed "0 achievements" in the Steam library after a Steam restart (with Lumen).

## 0.16.1 — 2026-12-01

- Changing Launch Options no longer gets stuck when Steam leaves a helper process behind.

## 0.16.0 — 2026-12-01

- Launch option tips match your graphics card's generation (NVIDIA RTX/GTX, AMD RDNA 1-4).

## 0.15.0 — 2026-12-01

- Launch option tips from ProtonDB reports, for your kind of graphics card.

## 0.14.0 — 2026-12-01

- **Remove from gamesync** in a game's details.
- Steam and the browser are started outside the gamesync service, so restarting or updating
  the service never closes them.

## 0.13.0 — 2026-11-30

- Themes: Auto, Dark, Light, Steam, Catppuccin Mocha and Latte, OLED.

## 0.12.0 — 2026-11-30

- The dashboard and the Steam panel in Brazilian Portuguese.

## 0.11.0 — 2026-11-30

- Other save folders: saves a game keeps outside Steam's cloud folder (found with the
  Ludusavi list) can be synced too.

## 0.10.0 — 2026-11-30

- Play history: sessions, a 30-day chart, streaks.

## 0.9.0 — 2026-11-30

- Easiest achievements left, more details in the Steam panel, and an update notice.

## 0.8.0 — 2026-11-30

- How long players usually play a game (SteamSpy).

## 0.7.1 — 2026-11-30

- Steam's own playtime number is uploaded after a game, once Steam saves it.

## 0.7.0 — 2026-11-30

- Playtime per PC.

## 0.1.0 – 0.6.0 — 2026-11-27 to 2026-11-30

- The first versions: `gamesync run` (download saves before a game, upload after),
  achievements and playtime, the dashboard and background service, the gamesync button and
  game badge inside Steam, the one-line installer with a welcome page, and game info
  (Metacritic, Steam reviews, ProtonDB, achievement rarity).
