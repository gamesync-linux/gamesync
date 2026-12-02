#!/usr/bin/env bash
# gamesync installer. Paste this in a terminal:
#
#     curl -fsSL https://raw.githubusercontent.com/gamesync-linux/gamesync/main/get.sh | bash
#
# It works out which Linux you have (Debian/Ubuntu/Mint, Fedora, Arch/CachyOS/Omarchy,
# openSUSE, SteamOS/Bazzite…), installs what's missing (Python 3, rclone) with your
# package manager after asking once, downloads gamesync and opens a welcome page where
# you connect your cloud and pick your games. Run it again any time to update.
#
# It installs the newest release from github.com/gamesync-linux/gamesync/releases and checks
# it against the SHA256SUMS published with that release before using it.
#
# Options (environment variables):
#   GAMESYNC_REF=v0.19.0   install that release instead of the newest one
#   GAMESYNC_REF=main      install a branch (work in progress, for testing; not checked)
#   GAMESYNC_SRC=/path     install from a local copy of the repository (for testing)
#   GAMESYNC_YES=1         don't ask before installing packages
#   GAMESYNC_NO_OPEN=1     don't open the welcome page at the end
#   GAMESYNC_NO_PACKAGES=1 never use the package manager (download rclone instead)
#   GAMESYNC_NO_SERVICE=1  don't start the background service
set -euo pipefail

REPO="gamesync-linux/gamesync"
REF="${GAMESYNC_REF:-}"     # empty: the newest release
DATA="${XDG_DATA_HOME:-$HOME/.local/share}/gamesync"
APP_DIR="$DATA/app"
BIN_DIR="$DATA/bin"
MIN_RCLONE="1.60"

bold=$'\033[1m' dim=$'\033[2m' cyan=$'\033[36m' green=$'\033[32m' yellow=$'\033[33m' red=$'\033[31m' off=$'\033[0m'
[ -t 1 ] || { bold="" dim="" cyan="" green="" yellow="" red="" off=""; }
step() { printf '\n%s==>%s %s%s%s\n' "$cyan" "$off" "$bold" "$*" "$off"; }
ok()   { printf '    %s✓%s %s\n' "$green" "$off" "$*"; }
note() { printf '    %s!%s %s\n' "$yellow" "$off" "$*"; }
die()  { printf '\n%sgamesync can'\''t continue:%s %s\n' "$red" "$off" "$*" >&2; exit 1; }
have() { command -v "$1" >/dev/null 2>&1; }

# Questions are read from the terminal, so this works with "curl … | bash" too.
tty_ok() { { : </dev/tty; } 2>/dev/null; }   # /dev/tty can exist but not open (no terminal)
ask() {
    [ "${GAMESYNC_YES:-}" = 1 ] && return 0
    tty_ok || return 1
    local a
    printf '    %s [Y/n] ' "$1" >/dev/tty
    read -r a </dev/tty || return 1
    case "$a" in ""|y|Y|yes|s|S|sim) return 0 ;; *) return 1 ;; esac
}

version_ge() {   # version_ge 1.75.2 1.60  ->  true
    [ "$(printf '%s\n%s\n' "$2" "$1" | sort -V | head -n1)" = "$2" ]
}

fetch() {   # fetch URL FILE
    if have curl; then curl -fsSL --retry 2 -o "$2" "$1"
    elif have wget; then wget -qO "$2" "$1"
    else die "curl or wget is needed to download files"; fi
}

TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"' EXIT

printf '%sgamesync installer%s — keeps your game saves, achievements and playtime on every PC\n' "$bold" "$off"
[ "$(id -u)" != 0 ] || die "run this as your normal user, not with sudo (it asks for your password only if it needs to install something)"

# ---------------------------------------------------------------- 1. which system is this?
step "Checking your system"
ID="" ID_LIKE="" PRETTY_NAME="Linux" VARIANT_ID=""
# shellcheck disable=SC1091
OS_RELEASE="${GAMESYNC_OS_RELEASE:-/etc/os-release}"   # overridable for tests
# shellcheck disable=SC1090
[ -r "$OS_RELEASE" ] && . "$OS_RELEASE"
ids=" ${ID:-} ${ID_LIKE:-} "
family=""
case "$ids" in
    *" arch "*|*" archlinux "*|*" steamos "*|*" cachyos "*|*" manjaro "*|*" endeavouros "*) family=arch ;;
    *" debian "*|*" ubuntu "*) family=debian ;;
    *" fedora "*|*" rhel "*|*" centos "*|*" nobara "*) family=fedora ;;
    *" suse "*|*" opensuse "*|*opensuse*) family=suse ;;
esac
# Systems whose system folders can't be changed: SteamOS, Bazzite, Silverblue/Kinoite…
immutable=0
case " ${ID:-} ${VARIANT_ID:-} " in
    *" steamos "*|*" steamdeck "*|*" bazzite "*|*" bluefin "*|*" aurora "*|*" silverblue "*|*" kinoite "*) immutable=1 ;;
esac
if [ -e /run/ostree-booted ] || have rpm-ostree; then immutable=1; fi

case "$family" in
    arch)   fam_name="Arch family";   pm="pacman -S --needed --noconfirm"; py_pkg=python ;;
    debian) fam_name="Debian/Ubuntu family"; pm="apt-get install -y"; py_pkg=python3 ;;
    fedora) fam_name="Fedora family"; pm="dnf install -y"; py_pkg=python3 ;;
    suse)   fam_name="openSUSE family"; pm="zypper --non-interactive install"; py_pkg=python3 ;;
    *)      fam_name="unknown family"; pm=""; py_pkg=python3 ;;
esac
ok "$PRETTY_NAME ($fam_name$([ $immutable = 1 ] && printf ', read-only system'))"
case "$(uname -m)" in
    x86_64|amd64) arch=amd64 ;;
    aarch64|arm64) arch=arm64 ;;
    *) arch="" ;;
esac

# ---------------------------------------------------------------- 2. what's missing?
step "Looking for what gamesync needs"
need_py=0 need_rclone=0 rclone_old=0
if have python3 && python3 -c 'import sys; sys.exit(0 if sys.version_info >= (3, 9) else 1)' 2>/dev/null; then
    ok "Python $(python3 -c 'import platform; print(platform.python_version())')"
else
    need_py=1; note "Python 3.9 or newer: missing"
fi
if [ -x "$BIN_DIR/rclone" ]; then
    ok "rclone $("$BIN_DIR/rclone" version 2>/dev/null | head -n1 | awk '{print $2}' | tr -d v) (gamesync's own copy)"
elif have rclone; then
    rv="$(rclone version 2>/dev/null | head -n1 | awk '{print $2}' | tr -d v)"
    if version_ge "${rv:-0}" "$MIN_RCLONE"; then ok "rclone $rv"
    else rclone_old=1; note "rclone $rv is too old (need $MIN_RCLONE or newer); gamesync will use its own copy"; fi
else
    need_rclone=1; note "rclone (talks to your cloud): missing"
fi
have xdg-open || note "xdg-open is missing: open the welcome page yourself at the end"

steam_root=""
for d in "$HOME/.local/share/Steam" "$HOME/.steam/steam" "$HOME/.steam/root"; do
    [ -d "$d/steamapps" ] && { steam_root="$d"; break; }
done
if [ -n "$steam_root" ]; then ok "Steam found"
elif [ -d "$HOME/.var/app/com.valvesoftware.Steam" ]; then
    note "Only the Flatpak version of Steam was found. gamesync doesn't support it yet (it can't run programs outside the Flatpak)."
else
    note "Steam not found yet. Install Steam and log in once; gamesync will find it."
fi

# ---------------------------------------------------------------- 3. install what's missing
pkgs=()
[ $need_py = 1 ] && pkgs+=("$py_pkg")
[ $need_rclone = 1 ] && pkgs+=(rclone)
if [ ${#pkgs[@]} -gt 0 ] && [ -n "$pm" ] && [ $immutable = 0 ] && [ "${GAMESYNC_NO_PACKAGES:-}" != 1 ]; then
    step "Installing ${pkgs[*]}"
    cmd="sudo $pm ${pkgs[*]}"
    [ "$family" = debian ] && cmd="sudo apt-get update -qq && $cmd"
    printf '    This needs your password once. It will run:\n      %s%s%s\n' "$dim" "$cmd" "$off"
    if ask "Install now?"; then
        rc=0
        if tty_ok; then bash -c "$cmd" </dev/tty || rc=$?; else bash -c "$cmd" || rc=$?; fi
        if [ $rc = 0 ]; then
            ok "installed ${pkgs[*]}"
            [ $need_py = 1 ] && have python3 && need_py=0
            if [ $need_rclone = 1 ] && have rclone; then
                need_rclone=0
                rv="$(rclone version 2>/dev/null | head -n1 | awk '{print $2}' | tr -d v)"
                version_ge "${rv:-0}" "$MIN_RCLONE" || { rclone_old=1; note "your system's rclone ($rv) is old; gamesync will use its own copy"; }
            fi
        else
            note "installing didn't work"
        fi
    else
        note "skipped"
    fi
fi
if [ $need_py = 1 ]; then
    case "$family" in
        arch) hint="sudo pacman -S python" ;; debian) hint="sudo apt install python3" ;;
        fedora) hint="sudo dnf install python3" ;; suse) hint="sudo zypper install python3" ;;
        *) hint="install Python 3.9 or newer with your package manager" ;;
    esac
    die "Python 3.9 or newer is needed. Install it ($hint) and run this again."
fi

# No rclone from the system (read-only system, unknown family, no password, or too old):
# download the official rclone into gamesync's own folder. It's checked against rclone's
# published SHA-256 list before it's used.
if [ $need_rclone = 1 ] || [ $rclone_old = 1 ]; then
    if [ ! -x "$BIN_DIR/rclone" ]; then
        step "Downloading rclone for gamesync (only gamesync uses this copy)"
        [ -n "$arch" ] || die "your processor ($(uname -m)) isn't supported by this installer; install rclone yourself and run this again"
        fetch https://downloads.rclone.org/version.txt "$TMP/version.txt"
        rv="$(awk '{print $2}' "$TMP/version.txt")"      # e.g. v1.76.0
        case "$rv" in v[0-9]*.[0-9]*.[0-9]*) ;; *) die "couldn't read rclone's latest version" ;; esac
        zip="rclone-$rv-linux-$arch.zip"
        fetch "https://downloads.rclone.org/$rv/$zip" "$TMP/$zip"
        fetch "https://downloads.rclone.org/$rv/SHA256SUMS" "$TMP/SHA256SUMS"
        want="$(grep -E "^[0-9a-f]{64}  $zip\$" "$TMP/SHA256SUMS" | awk '{print $1}')"
        got="$(python3 -c 'import hashlib,sys; print(hashlib.sha256(open(sys.argv[1],"rb").read()).hexdigest())' "$TMP/$zip")"
        [ -n "$want" ] && [ "$want" = "$got" ] || die "the rclone download didn't match its checksum; try again later"
        mkdir -p "$BIN_DIR"
        python3 - "$TMP/$zip" "$BIN_DIR/rclone" <<'EOF'
import sys, zipfile
with zipfile.ZipFile(sys.argv[1]) as z:
    name = next(n for n in z.namelist() if n.endswith("/rclone"))
    data = z.read(name)
with open(sys.argv[2] + ".new", "wb") as f:
    f.write(data)
EOF
        chmod 755 "$BIN_DIR/rclone.new" && mv "$BIN_DIR/rclone.new" "$BIN_DIR/rclone"
        ok "rclone ${rv#v} (checksum verified)"
    fi
fi

# ---------------------------------------------------------------- 4. get gamesync
step "Getting gamesync"
mkdir -p "$DATA"
rm -rf "$APP_DIR.new"
if [ -n "${GAMESYNC_SRC:-}" ]; then
    mkdir -p "$APP_DIR.new"
    (cd "$GAMESYNC_SRC" && tar --exclude=.git --exclude=__pycache__ -cf - .) | tar -xf - -C "$APP_DIR.new"
    ok "from $GAMESYNC_SRC"
elif [ -n "${GAMESYNC_TARBALL:-}" ]; then
    # "Update now" in the dashboard: gamesync already downloaded the release and checked it
    [ -f "$GAMESYNC_TARBALL" ] || die "the update download is missing; try again"
    mkdir -p "$APP_DIR.new"
    tar -xzf "$GAMESYNC_TARBALL" -C "$APP_DIR.new" --strip-components=1
    ok "update downloaded and checked by gamesync"
elif [ -z "$REF" ] || printf '%s' "$REF" | grep -Eq '^v[0-9]+\.[0-9]+\.[0-9]+$'; then
    # a release: download it and its checksum list, and only use it if they match
    if [ -z "$REF" ]; then base="https://github.com/$REPO/releases/latest/download"
    else base="https://github.com/$REPO/releases/download/$REF"; fi
    fetch "$base/gamesync.tar.gz" "$TMP/gamesync.tar.gz" || die "couldn't download gamesync${REF:+ $REF}; check your internet connection and try again"
    fetch "$base/SHA256SUMS" "$TMP/SHA256SUMS" || die "couldn't download gamesync's checksum list; try again"
    want="$(grep -E '^[0-9a-f]{64}  \*?gamesync\.tar\.gz$' "$TMP/SHA256SUMS" | awk '{print $1}')"
    got="$(python3 -c 'import hashlib,sys; print(hashlib.sha256(open(sys.argv[1],"rb").read()).hexdigest())' "$TMP/gamesync.tar.gz")"
    [ -n "$want" ] && [ "$want" = "$got" ] || die "the gamesync download didn't match its checksum, so it wasn't installed; try again later"
    mkdir -p "$APP_DIR.new"
    tar -xzf "$TMP/gamesync.tar.gz" -C "$APP_DIR.new" --strip-components=1
    ok "downloaded the ${REF:-newest} release from github.com/$REPO (checksum verified)"
else
    fetch "https://codeload.github.com/$REPO/tar.gz/$REF" "$TMP/gamesync.tar.gz"
    mkdir -p "$APP_DIR.new"
    tar -xzf "$TMP/gamesync.tar.gz" -C "$APP_DIR.new" --strip-components=1
    note "installed $REF from github.com/$REPO: work in progress, not a release"
fi
[ -f "$APP_DIR.new/gamesync" ] && [ -f "$APP_DIR.new/install.sh" ] || die "the download looks broken; try again"
rm -rf "$APP_DIR.old"
[ -d "$APP_DIR" ] && mv "$APP_DIR" "$APP_DIR.old"
mv "$APP_DIR.new" "$APP_DIR"
rm -rf "$APP_DIR.old"
ok "version $("$APP_DIR/gamesync" --version | awk '{print $2}') in $APP_DIR"

# ---------------------------------------------------------------- 5. set it up
step "Setting up"
bash "$APP_DIR/install.sh" --quiet ${GAMESYNC_NO_SERVICE:+--no-service}

# Steam Deck and other Game Mode systems: switching between Desktop and Game Mode can stop
# background services. "Linger" keeps gamesync running (asked once; the page can do it later).
gamemode=0
case " ${ID:-} ${ID_LIKE:-} " in *" steamos "*|*" chimeraos "*|*" holoiso "*) gamemode=1 ;; esac
case "${VARIANT_ID:-}" in *deck*) gamemode=1 ;; esac
board="${GAMESYNC_DMI_BOARD-$(cat /sys/class/dmi/id/board_name 2>/dev/null || true)}"   # overridable for tests
case "$board" in Jupiter|Galileo) gamemode=1 ;; esac
if [ $gamemode = 1 ] && [ "${GAMESYNC_NO_SERVICE:-}" != 1 ] && have loginctl \
        && [ "$(loginctl show-user "$(id -u)" -p Linger --value 2>/dev/null)" != yes ]; then
    step "Keeping gamesync running in Game Mode"
    printf '    Switching between Desktop and Game Mode can stop background programs.\n'
    printf '    This keeps gamesync running. It will run:\n      %sloginctl enable-linger%s\n' "$dim" "$off"
    if ask "Keep gamesync running?"; then
        if loginctl enable-linger 2>/dev/null; then ok "gamesync keeps running in Game Mode"
        else note "couldn't turn it on; run this yourself: sudo loginctl enable-linger $(id -un)"; fi
    else
        note "skipped (the gamesync page can turn it on later)"
    fi
fi

# ---------------------------------------------------------------- 6. welcome page
step "Almost done"
if [ "${GAMESYNC_NO_OPEN:-}" != 1 ] && { [ -n "${WAYLAND_DISPLAY:-}" ] || [ -n "${DISPLAY:-}" ]; } && have xdg-open; then
    if "$HOME/.local/bin/gamesync" ui >/dev/null 2>&1; then
        ok "The gamesync page opened in your browser: connect your cloud and pick your games there."
    else
        note "Open the gamesync page with:  gamesync ui"
    fi
else
    printf '    Open the gamesync page to connect your cloud and pick your games:\n      %sgamesync ui%s\n' "$bold" "$off"
fi
printf '    Later you can open it from your app menu ("gamesync"). To update, run this installer again.\n'
