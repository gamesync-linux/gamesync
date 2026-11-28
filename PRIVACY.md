# gamesync privacy policy

gamesync is a free, open-source program that runs on your own computer. It copies your
game saves, achievements and playtime between your PCs through a cloud storage account
that **you** own (Google Drive, OneDrive, Dropbox or a folder you choose).

## What gamesync accesses

- **Your cloud storage, only the files gamesync creates.** With Google Drive, gamesync asks
  for the `drive.file` permission: it can see and change only the files and folders it
  made itself (a folder called `GameSync`). It can't see the rest of your Drive.
- **Files on your computer:** your Steam game saves, Steam's achievement and playtime files,
  and its own settings and logs (in `~/.config/gamesync` and `~/.local/state/gamesync`).

## What gamesync sends, and to whom

- Your game saves, achievements and playtime go **only to your own cloud account**, directly
  from your computer.
- Achievement icons are downloaded from Steam's public image server.
- **Nothing is sent to the gamesync authors or to anyone else.** gamesync has no server, no
  analytics, no tracking and no ads. The sign-in token from your cloud provider stays on your
  computer (in rclone's settings file).

## Removing access

- Uninstall gamesync and delete `~/.config/gamesync`, `~/.local/state/gamesync` and
  `~/.local/share/gamesync`.
- Remove gamesync's access to your Google account at
  <https://myaccount.google.com/connections>.
- Delete the `GameSync` folder in your cloud storage if you don't want the saves anymore.

## Contact

Questions or problems: open an issue at <https://github.com/marcelosub1993/gamesync/issues>.
