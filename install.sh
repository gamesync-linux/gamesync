#!/usr/bin/env bash
# Install gamesync for the current user.
#   ./install.sh            link ~/.local/bin/gamesync to this folder (git pull = update)
#   ./install.sh --copy     copy the script instead of linking
#   ./install.sh --remote gdrive:GameSync   set the cloud folder without asking
set -euo pipefail

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
BIN_DIR="$HOME/.local/bin"
CONFIG_DIR="${XDG_CONFIG_HOME:-$HOME/.config}/gamesync"
APPS_DIR="${XDG_DATA_HOME:-$HOME/.local/share}/applications"
MODE=link
REMOTE=""

while [ $# -gt 0 ]; do
    case "$1" in
        --copy) MODE=copy ;;
        --remote) REMOTE="${2:?--remote needs a value, e.g. gdrive:GameSync}"; shift ;;
        -h|--help) sed -n '2,5p' "$0"; exit 0 ;;
        *) echo "unknown option: $1" >&2; exit 1 ;;
    esac
    shift
done

need() { command -v "$1" >/dev/null 2>&1 || { echo "Missing: $1 — $2" >&2; exit 1; }; }
need python3 "install Python 3.9 or newer"
need rclone  "install rclone and run 'rclone config' to add your cloud (see README)"

python3 - <<'EOF' || { echo "Python 3.9 or newer is required" >&2; exit 1; }
import sys; sys.exit(0 if sys.version_info >= (3, 9) else 1)
EOF

# 1. the command
mkdir -p "$BIN_DIR"
chmod +x "$HERE/gamesync"
if [ "$MODE" = copy ]; then
    install -m 755 "$HERE/gamesync" "$BIN_DIR/gamesync"
else
    ln -sfn "$HERE/gamesync" "$BIN_DIR/gamesync"
fi
echo "Installed: $BIN_DIR/gamesync ($MODE)"
case ":$PATH:" in
    *":$BIN_DIR:"*) ;;
    *) echo "Note: $BIN_DIR is not in your PATH. Add it, or use the full path in Steam." ;;
esac

# 2. config
mkdir -p "$CONFIG_DIR"
if [ ! -f "$CONFIG_DIR/config.json" ]; then
    if [ -z "$REMOTE" ]; then
        echo
        echo "Your rclone remotes: $(rclone listremotes | tr '\n' ' ')"
        read -r -p "Cloud folder for gamesync [gdrive:GameSync]: " REMOTE || true
        REMOTE="${REMOTE:-gdrive:GameSync}"
    fi
    python3 - "$CONFIG_DIR/config.json" "$REMOTE" <<'EOF'
import json, sys
cfg = {"remote": sys.argv[2], "steam_command": ["steam"], "keep_backups": 5, "cloudredirect": "auto"}
open(sys.argv[1], "w").write(json.dumps(cfg, indent=2) + "\n")
EOF
    echo "Created: $CONFIG_DIR/config.json"
else
    echo "Kept existing: $CONFIG_DIR/config.json"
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
echo "Created: $APPS_DIR/gamesync-steam.desktop"

echo
"$BIN_DIR/gamesync" doctor || true
cat <<'EOF'

Next steps:
  1. In Steam: right-click a game > Properties > Launch Options, put:
         gamesync run %command%
     (keep anything you already had, e.g.  MANGOHUD=1 gamesync run %command% --flag)
  2. Start Steam from "Steam (gamesync)" in your app launcher.
  3. First time for a game on your main PC:  gamesync push <APPID>
EOF
