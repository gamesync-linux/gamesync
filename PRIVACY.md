# gamesync privacy policy

gamesync is a free, open-source program that runs on your own computer. It copies your
game saves, achievements and playtime between your PCs through a cloud storage account
that **you** own (Google Drive, OneDrive, Dropbox or a folder you choose).

## What gamesync accesses

- **Your cloud storage, only the files gamesync creates.** With Google Drive, gamesync asks
  for the `drive.file` permission: it can see and change only the files and folders it
  made itself (a folder called `GameSync`). It can't see the rest of your Drive.
- **Files on your computer:** your Steam game saves, Steam's achievement and playtime files,
  your Steam display name and avatar (only shown in the dashboard, never sent), your Steam screenshots (same),
  and its own settings and logs (in `~/.config/gamesync` and `~/.local/state/gamesync`).

## What gamesync sends, and to whom

- Your game saves, achievements and playtime go **only to your own cloud account**, directly
  from your computer. To show playtime per PC, that includes each PC's name, its type
  (Desktop, Laptop, Steam Deck…), its system name (e.g. "Fedora Linux") and an ID made from
  a one-way hash of the PC's machine ID (the machine ID itself is never sent). For your play history it also
  keeps, for each game session, when it started, how long it lasted and which PC it was on. For the Activity page it keeps a short list of what each PC did with each game
  (for example "Uploaded saves (rev 7)", with the time and the PC's name), the newest 300 per
  game, and the names you give to backups.
- Achievement icons are downloaded from Steam's public image server.
- **Game info** (optional, on by default): to show scores and ratings, the dashboard asks
  Steam (Metacritic and review scores, how many players have each achievement),
  [ProtonDB](https://www.protondb.com) (how well the game runs on Linux) and
  [SteamSpy](https://steamspy.com) (how long players usually play it) about a game when you
  open its details. Only the game's public AppID is sent: no account, name or save data.
  Like any website, those services see your IP address. Answers are kept on your computer
  for 3 days, and nothing is asked while a game is running. Turn it off with **Turn off**
  under the scores in the dashboard, or `"game_info": false` in `~/.config/gamesync/config.json`.
- **Save finder** (optional, on by default): once a week the background service downloads
  [Ludusavi's list](https://github.com/mtkennerly/ludusavi-manifest) of where games keep
  their saves, from GitHub (`raw.githubusercontent.com`). It is the same file for everyone;
  nothing about you or your games is sent, and GitHub sees your IP address. Folders it finds
  are synced only after you choose them. Turn it off with **Turn off** under the list in a
  game's details, or `"save_finder": false` in `~/.config/gamesync/config.json`.
  After you play, gamesync also looks at which folders the game wrote to in its own Proton and
  game folders, to suggest save folders. That happens only on your computer; nothing is sent.
  Turn it off with `"watch_saves": false`.
- **Launch option tips** (optional, on by default): once a week the background service looks
  at the list of [ProtonDB's monthly report files](https://github.com/bdefore/protondb-data)
  on GitHub (`api.github.com`), and when there is a new one it downloads it
  (`raw.githubusercontent.com`, about 70 MB). It is the same file for everyone; nothing about
  you or your games is sent, and GitHub sees your IP address. To pick tips that fit your PC,
  gamesync reads your GPU's model and generation, whether your desktop uses Wayland, and whether MangoHud and
  GameMode are installed, on your computer only. Nothing is downloaded while a game is
  running. Turn it off with **Turn off** in a game's Launch options tab, or
  `"launch_tips": false` in `~/.config/gamesync/config.json`.
- **Update check** (optional, on by default): once a day the background service asks GitHub
  (`api.github.com`) for the newest gamesync release and its notes (a few kilobytes). **Update
  now** downloads that release from GitHub (`github.com`) and checks it against the release's
  SHA256SUMS before installing it. Nothing about you or your games is sent; GitHub sees your
  IP address.
  Nothing is checked while a game is running. Turn it off with **Turn off** on the update
  notice, or `"update_check": false` in `~/.config/gamesync/config.json`.
- **Nothing is sent to the gamesync authors or to anyone else** besides the services above. gamesync has no server, no
  analytics, no tracking and no ads. The sign-in token from your cloud provider stays on your
  computer (in rclone's settings file).

## Removing access

- Uninstall gamesync and delete `~/.config/gamesync`, `~/.local/state/gamesync` and
  `~/.local/share/gamesync`.
- Remove gamesync's access to your Google account at
  <https://myaccount.google.com/connections>.
- Delete the `GameSync` folder in your cloud storage if you don't want the saves anymore.

## Contact

Questions or problems: open an issue at <https://github.com/gamesync-linux/gamesync/issues>.
