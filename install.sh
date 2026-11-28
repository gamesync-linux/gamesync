#!/usr/bin/env bash
# Install gamesync for the current user.
#   ./install.sh            link ~/.local/bin/gamesync to this folder (git pull = update)
#   ./install.sh --copy     copy the script instead of linking
#   ./install.sh --remote gdrive:GameSync   set the cloud folder without asking
#   ./install.sh --no-service    don't start the background service (dashboard + fast sync)
#   ./install.sh --quiet         less output (used by get.sh)
# New here? Use get.sh instead: it also installs Python/rclone and opens the welcome page.
set -euo pipefail

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
BIN_DIR="$HOME/.local/bin"
CONFIG_DIR="${XDG_CONFIG_HOME:-$HOME/.config}/gamesync"
DATA_DIR="${XDG_DATA_HOME:-$HOME/.local/share}"
APPS_DIR="$DATA_DIR/applications"
UNIT_DIR="${XDG_CONFIG_HOME:-$HOME/.config}/systemd/user"
MODE=link
REMOTE=""
SERVICE=1
QUIET=0

while [ $# -gt 0 ]; do
    case "$1" in
        --copy) MODE=copy ;;
        --no-service) SERVICE=0 ;;
        --quiet) QUIET=1 ;;
        --remote) REMOTE="${2:?--remote needs a value, e.g. gdrive:GameSync}"; shift ;;
        -h|--help) sed -n '2,8p' "$0"; exit 0 ;;
        *) echo "unknown option: $1" >&2; exit 1 ;;
    esac
    shift
done

need() { command -v "$1" >/dev/null 2>&1 || { echo "Missing: $1 — $2" >&2; exit 1; }; }
need python3 "install Python 3.9 or newer (or use get.sh, which installs it for you)"
if ! command -v rclone >/dev/null 2>&1 && [ ! -x "$DATA_DIR/gamesync/bin/rclone" ]; then
    echo "Missing: rclone — install it, or use get.sh, which installs it for you" >&2
    exit 1
fi
say() { [ "$QUIET" = 1 ] || echo "$@"; }

python3 - <<'EOF' || { echo "Python 3.9 or newer is required" >&2; exit 1; }
import sys; sys.exit(0 if sys.version_info >= (3, 9) else 1)
EOF

# 1. the command
mkdir -p "$BIN_DIR"
chmod +x "$HERE/gamesync"
if [ "$MODE" = copy ]; then
    install -m 755 "$HERE/gamesync" "$BIN_DIR/gamesync"
    mkdir -p "$DATA_DIR/gamesync"
    rm -rf "$DATA_DIR/gamesync/ui" && cp -r "$HERE/ui" "$DATA_DIR/gamesync/ui"
else
    ln -sfn "$HERE/gamesync" "$BIN_DIR/gamesync"
fi
say "Installed: $BIN_DIR/gamesync ($MODE)"
case ":$PATH:" in
    *":$BIN_DIR:"*) ;;
    *) say "Note: $BIN_DIR is not in your PATH (Launch Options use the full path, so Steam still finds it)." ;;
esac

# 2. config
mkdir -p "$CONFIG_DIR"
if [ ! -f "$CONFIG_DIR/config.json" ]; then
    # no cloud yet: the welcome page in the dashboard connects one (or use --remote)
    python3 - "$CONFIG_DIR/config.json" "$REMOTE" <<'EOF'
import json, sys
cfg = {"remote": sys.argv[2], "steam_command": ["steam"], "keep_backups": 5, "cloudredirect": "auto",
       "setup_done": False}
open(sys.argv[1], "w").write(json.dumps(cfg, indent=2) + "\n")
EOF
    say "Created: $CONFIG_DIR/config.json"
else
    say "Kept existing: $CONFIG_DIR/config.json"
fi

# 3. "Steam (gamesync)" launcher entry
mkdir -p "$APPS_DIR"
cat > "$APPS_DIR/gamesync-steam.desktop" <<EOF
[Desktop Entry]
Name=Steam (gamesync)
Comment=Start Steam and sync playtime and achievements
Exec=$BIN_DIR/gamesync steam %U
Icon=steam
Terminal=false
Type=Application
Categories=Game;
EOF
say "Created: $APPS_DIR/gamesync-steam.desktop"

# 4. dashboard launcher + icon
mkdir -p "$DATA_DIR/icons/hicolor/scalable/apps"
cp "$HERE/ui/icon.svg" "$DATA_DIR/icons/hicolor/scalable/apps/gamesync.svg"
cat > "$APPS_DIR/gamesync.desktop" <<DESKTOP
[Desktop Entry]
Name=gamesync
Comment=See and manage your synced game saves, achievements and playtime
Exec=$BIN_DIR/gamesync ui
Icon=gamesync
Terminal=false
Type=Application
Categories=Game;Utility;
DESKTOP
say "Created: $APPS_DIR/gamesync.desktop"

# 5. background service: the dashboard, and fast sync (rclone stays connected)
if [ "$SERVICE" = 1 ] && command -v systemctl >/dev/null 2>&1 && systemctl --user show-environment >/dev/null 2>&1; then
    mkdir -p "$UNIT_DIR"
    cat > "$UNIT_DIR/gamesync.service" <<UNIT
[Unit]
Description=gamesync dashboard and fast cloud sync
After=network-online.target

[Service]
ExecStart=$BIN_DIR/gamesync serve
Restart=on-failure
RestartSec=5

[Install]
WantedBy=default.target
UNIT
    systemctl --user daemon-reload
    systemctl --user enable gamesync.service >/dev/null 2>&1
    systemctl --user restart gamesync.service   # also picks up a new version after 'git pull'
    say "Service: gamesync.service started (runs at login)"
elif [ "$SERVICE" = 1 ]; then
    say "Note: no systemd user session; 'gamesync ui' starts the service when needed."
fi

[ "$QUIET" = 1 ] && exit 0
echo
"$BIN_DIR/gamesync" doctor || true
cat <<'EOF'

Next steps:
  1. In Steam: right-click a game > Properties > Launch Options, put:
         gamesync run %command%
     (keep anything you already had, e.g.  MANGOHUD=1 gamesync run %command% --flag)
  2. Start Steam from "Steam (gamesync)" in your app launcher.
  3. First time for a game on your main PC:  gamesync push <APPID>
  Dashboard: open "gamesync" from your app launcher, or run:  gamesync ui
EOF
