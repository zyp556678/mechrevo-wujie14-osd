#!/bin/bash
# One-click installer for mechrevo-wujie14-osd + acpi-call-dkms on Fedora.
#
# Can be run directly from a cloned repo, or remotely via:
#   curl -fsSL https://raw.githubusercontent.com/zyp556678/mechrevo-wujie14-osd/main/install-fedora.sh | bash
set -euo pipefail

REPO_SLUG="zyp556678/mechrevo-wujie14-osd"
EXT_UUID="mifs-osd@local"
DESKTOP_MODE="auto"
FORCE_REMOTE=0

while [ $# -gt 0 ]; do
    case "$1" in
        --gnome) DESKTOP_MODE="gnome"; shift ;;
        --kde) DESKTOP_MODE="kde"; shift ;;
        --both) DESKTOP_MODE="both"; shift ;;
        --remote) FORCE_REMOTE=1; shift ;;
        -h|--help)
            echo "Usage: $0 [--gnome | --kde | --both] [--remote]"
            exit 0
            ;;
        *) echo "Unknown option: $1" >&2; exit 1 ;;
    esac
done

run_root() {
    if [ "$(id -u)" -eq 0 ]; then
        "$@"
    elif [ -t 0 ] && command -v sudo >/dev/null 2>&1; then
        sudo "$@"
    elif command -v pkexec >/dev/null 2>&1 && { [ -n "${DISPLAY:-}" ] || [ -n "${WAYLAND_DISPLAY:-}" ]; }; then
        pkexec "$@"
    elif command -v sudo >/dev/null 2>&1; then
        sudo "$@"
    else
        echo "Error: need root privileges (sudo or pkexec)." >&2
        exit 1
    fi
}

detect_desktop() {
    if [ "$DESKTOP_MODE" != "auto" ]; then
        return
    fi
    local cur="${XDG_CURRENT_DESKTOP:-}"
    case "$cur" in
        *GNOME*) DESKTOP_MODE="gnome"; return ;;
        *KDE*|*Plasma*) DESKTOP_MODE="kde"; return ;;
    esac
    if pgrep -x gnome-shell >/dev/null 2>&1; then
        DESKTOP_MODE="gnome"
    elif pgrep -x plasmashell >/dev/null 2>&1; then
        DESKTOP_MODE="kde"
    else
        DESKTOP_MODE="both"
    fi
}

enable_gnome_extension() {
    if command -v gnome-extensions >/dev/null 2>&1; then
        if gnome-extensions enable "$EXT_UUID" >/dev/null 2>&1; then
            echo "==> Enabled GNOME extension: $EXT_UUID"
            return 0
        fi
    fi
    # Wayland GNOME Shell only discovers new system extensions on login;
    # pre-register it in GSettings so it activates automatically at next login.
    if command -v gsettings >/dev/null 2>&1; then
        python3 - "$EXT_UUID" <<'PY' || true
import ast, json, subprocess, sys
uuid = sys.argv[1]
cur = subprocess.check_output(
    ["gsettings", "get", "org.gnome.shell", "enabled-extensions"], text=True
).strip()
if cur.startswith("@as "):
    cur = "[]"
exts = list(ast.literal_eval(cur))
if uuid not in exts:
    exts.append(uuid)
    subprocess.check_call(
        ["gsettings", "set", "org.gnome.shell", "enabled-extensions", json.dumps(exts)]
    )
PY
        echo "==> Pre-enabled $EXT_UUID in GNOME settings (will activate after re-login/reboot)"
    fi
}

TMP_DIR=""
cleanup() {
    if [ -n "$TMP_DIR" ] && [ -d "$TMP_DIR" ]; then
        rm -rf "$TMP_DIR"
    fi
}
trap cleanup EXIT

detect_desktop
echo "==> Target desktop frontend: $DESKTOP_MODE"

BASE_RPM=""
GNOME_RPM=""
KDE_RPM=""
ACPI_RPM=""

SCRIPT_PATH="${BASH_SOURCE[0]:-}"
if [ "$FORCE_REMOTE" -eq 0 ] && [ -n "$SCRIPT_PATH" ] && [ -f "$SCRIPT_PATH" ]; then
    SCRIPT_DIR="$(cd "$(dirname "$SCRIPT_PATH")" && pwd)"
    for f in "$SCRIPT_DIR"/dist/mechrevo-wujie14-osd-[0-9]*.noarch.rpm; do
        [ -f "$f" ] && BASE_RPM="$f"
    done
    for f in "$SCRIPT_DIR"/dist/mechrevo-wujie14-osd-gnome-[0-9]*.noarch.rpm; do
        [ -f "$f" ] && GNOME_RPM="$f"
    done
    for f in "$SCRIPT_DIR"/dist/mechrevo-wujie14-osd-kde-[0-9]*.noarch.rpm; do
        [ -f "$f" ] && KDE_RPM="$f"
    done
    for f in "$SCRIPT_DIR"/dist/acpi-call-dkms-[0-9]*.noarch.rpm; do
        [ -f "$f" ] && ACPI_RPM="$f"
    done
fi

if [ -z "$BASE_RPM" ] || [ -z "$ACPI_RPM" ]; then
    TMP_DIR="$(mktemp -d)"
    echo "==> Fetching latest release metadata from GitHub ($REPO_SLUG)"
    JSON_PATH="$TMP_DIR/release.json"
    curl -fsSL "https://api.github.com/repos/$REPO_SLUG/releases/latest" -o "$JSON_PATH"

    NEED_PATTERNS=(
        'mechrevo-wujie14-osd-[0-9].*\.noarch\.rpm'
        'acpi-call-dkms-[0-9].*\.noarch\.rpm'
    )
    if [ "$DESKTOP_MODE" = "gnome" ] || [ "$DESKTOP_MODE" = "both" ]; then
        NEED_PATTERNS+=('mechrevo-wujie14-osd-gnome-[0-9].*\.noarch\.rpm')
    fi
    if [ "$DESKTOP_MODE" = "kde" ] || [ "$DESKTOP_MODE" = "both" ]; then
        NEED_PATTERNS+=('mechrevo-wujie14-osd-kde-[0-9].*\.noarch\.rpm')
    fi

    URLS="$(python3 - "$JSON_PATH" "${NEED_PATTERNS[@]}" <<'PY'
import json, re, sys
with open(sys.argv[1], encoding="utf-8") as f:
    assets = json.load(f).get("assets", [])
for pat in sys.argv[2:]:
    rx = re.compile(f"^{pat}$")
    for a in assets:
        if rx.match(a.get("name", "")):
            print(f"{a['name']}\t{a['browser_download_url']}")
            break
PY
)"
    while IFS=$'\t' read -r name url; do
        [ -n "$name" ] || continue
        echo "==> Downloading $name"
        curl -fL --progress-bar "$url" -o "$TMP_DIR/$name"
        case "$name" in
            mechrevo-wujie14-osd-gnome-*) GNOME_RPM="$TMP_DIR/$name" ;;
            mechrevo-wujie14-osd-kde-*)   KDE_RPM="$TMP_DIR/$name" ;;
            mechrevo-wujie14-osd-[0-9]*)  BASE_RPM="$TMP_DIR/$name" ;;
            acpi-call-dkms-*)             ACPI_RPM="$TMP_DIR/$name" ;;
        esac
    done <<< "$URLS"
fi

RPMS=("$BASE_RPM")
if [ "$DESKTOP_MODE" = "gnome" ] || [ "$DESKTOP_MODE" = "both" ]; then
    [ -n "$GNOME_RPM" ] || { echo "Error: missing GNOME RPM package." >&2; exit 1; }
    RPMS+=("$GNOME_RPM")
fi
if [ "$DESKTOP_MODE" = "kde" ] || [ "$DESKTOP_MODE" = "both" ]; then
    [ -n "$KDE_RPM" ] || { echo "Error: missing KDE RPM package." >&2; exit 1; }
    RPMS+=("$KDE_RPM")
fi
[ -n "$ACPI_RPM" ] || { echo "Error: missing acpi-call-dkms RPM package." >&2; exit 1; }
RPMS+=("$ACPI_RPM")

# Ensure headers for the currently running kernel exist BEFORE acpi-call-dkms
# runs %post so DKMS builds for $(uname -r) immediately.
KVER="$(uname -r)"
if [ ! -d "/lib/modules/$KVER/build" ]; then
    echo "==> Installing kernel-devel-$KVER for running kernel"
    run_root dnf install -y "kernel-devel-$KVER" || true
fi

echo "==> Installing RPMs"
run_root dnf install -y "${RPMS[@]}"

if [ "$DESKTOP_MODE" = "gnome" ] || [ "$DESKTOP_MODE" = "both" ]; then
    enable_gnome_extension
fi

echo
if [ -e /proc/acpi/call ] || run_root modprobe acpi_call 2>/dev/null; then
    if ! systemctl is-active --quiet mifs-osdd.service; then
        run_root systemctl restart mifs-osdd.service || true
    fi
    echo "==> Done! acpi_call is loaded and mifs-osdd.service is running."
elif command -v mokutil >/dev/null 2>&1 && mokutil --sb-state 2>/dev/null | grep -qi "SecureBoot enabled"; then
    echo "==> Secure Boot is enabled: acpi_call was built and signed, waiting for MOK enrollment."
    if [ -f /var/lib/dkms/mok.pub ]; then
        if ! mokutil --test-key /var/lib/dkms/mok.pub >/dev/null 2>&1 \
            && ! mokutil --list-new 2>/dev/null | grep -q "DKMS"; then
            if [ -e /dev/tty ]; then
                echo "==> Importing /var/lib/dkms/mok.pub (set a temporary one-time password):"
                run_root mokutil --import /var/lib/dkms/mok.pub </dev/tty || true
            else
                echo "    Run: sudo mokutil --import /var/lib/dkms/mok.pub"
            fi
        fi
    fi
    echo "    Reboot once -> Enroll MOK -> Continue -> Yes -> enter the temporary password -> Reboot."
    echo "    After reboot, acpi_call and mifs-osdd.service will start automatically."
else
    echo "WARNING: acpi_call is not loaded yet; check 'dkms status'." >&2
fi
