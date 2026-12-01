#!/bin/bash
# Build RPM packages for mechrevo-wujie14-osd (daemon + -gnome + -kde).
set -euo pipefail

REPO="$(dirname "$(dirname "$(readlink -f "$0")")")"
NAME=mechrevo-wujie14-osd

VERSION="${1:-$(git -C "$REPO" describe --tags --abbrev=0 2>/dev/null || echo 1.2.0)}"
VERSION="${VERSION#v}"

if ! git -C "$REPO" describe --tags --exact-match >/dev/null 2>&1; then
    echo "warning: HEAD is not exactly $VERSION; building RPM from working tree." >&2
fi

command -v rpmbuild >/dev/null || { echo "rpmbuild not installed" >&2; exit 1; }

TOPDIR="$(mktemp -d)"
trap 'rm -rf "$TOPDIR"' EXIT
mkdir -p "$TOPDIR"/{BUILD,BUILDROOT,RPMS,SOURCES,SPECS,SRPMS}

SRC_DIR="$TOPDIR/${NAME}-${VERSION}"
mkdir -p "$SRC_DIR"
cp -a "$REPO/README.md" "$REPO/LICENSE" "$REPO/src" "$REPO/systemd" \
      "$REPO/dbus" "$REPO/desktop" "$SRC_DIR/"
find "$SRC_DIR" -name '__pycache__' -type d -exec rm -rf {} + 2>/dev/null || true
find "$SRC_DIR" -name '*.pyc' -delete 2>/dev/null || true
find "$SRC_DIR" -name 'gschemas.compiled' -delete 2>/dev/null || true

tar -C "$TOPDIR" -czf "$TOPDIR/SOURCES/${NAME}-${VERSION}.tar.gz" "${NAME}-${VERSION}"
cp "$REPO/rpm/${NAME}.spec" "$TOPDIR/SPECS/${NAME}.spec"

rpmbuild --define "_topdir $TOPDIR" --define "_version $VERSION" -ba "$TOPDIR/SPECS/${NAME}.spec"

OUT="$REPO/dist"
mkdir -p "$OUT"
rm -f "$OUT/${NAME}"-*.rpm "$OUT"/acpi-call-dkms-*.rpm
cp -a "$TOPDIR"/RPMS/noarch/*.rpm "$TOPDIR"/SRPMS/*.rpm "$OUT/"

# --- acpi-call-dkms companion RPM ------------------------------------------
ACPI_VER="1.2.2"
ACPI_SRC="$TOPDIR/acpi_call-${ACPI_VER}"
echo "==> Fetching nix-community/acpi_call (${ACPI_VER}) for acpi-call-dkms"
git clone --depth 1 \
    https://github.com/nix-community/acpi_call.git "$ACPI_SRC"
rm -rf "$ACPI_SRC/.git"
tar -C "$TOPDIR" -czf "$TOPDIR/SOURCES/acpi_call-${ACPI_VER}.tar.gz" "acpi_call-${ACPI_VER}"
cp "$REPO/rpm/acpi-call-dkms.spec" "$TOPDIR/SPECS/acpi-call-dkms.spec"
rpmbuild --define "_topdir $TOPDIR" -ba "$TOPDIR/SPECS/acpi-call-dkms.spec"
cp -a "$TOPDIR"/RPMS/noarch/acpi-call-dkms-*.rpm "$TOPDIR"/SRPMS/acpi-call-dkms-*.rpm "$OUT/"

echo
echo "==> built RPMs in $OUT:"
ls -lh "$OUT"/*.rpm
