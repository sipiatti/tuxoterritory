#!/bin/sh
# Build the Debian package of Tuxo Territory with plain dpkg-deb (no sudo needed).
#   packaging/build_deb.sh [OUTPUT_DIR]   (default: ./dist)
set -eu

MAINTAINER="Siposs Attila <sipiatti@users.noreply.github.com>"

HERE=$(cd "$(dirname "$0")" && pwd)
SRC=$(cd "$HERE/.." && pwd)
OUTDIR="$SRC/dist"
if [ $# -ge 1 ] && [ -n "$1" ]; then
    OUTDIR="$1"
fi
mkdir -p "$OUTDIR"
OUT=$(cd "$OUTDIR" && pwd)
VERSION=$(sed -n 's/^__version__ = "\(.*\)"/\1/p' "$SRC/tuxoterritory/__init__.py")
PKG=tuxoterritory
DEB="$OUT/$PKG"_"$VERSION"_all.deb

ROOT=$(mktemp -d)
trap 'rm -rf "$ROOT"' EXIT INT TERM
umask 022

# ---- program files ----
install -d "$ROOT/usr/share/$PKG/$PKG"
( cd "$SRC" && find "$PKG" -type f \
    ! -path '*/__pycache__/*' ! -name '*.pyc' ! -name '*.pyo' -print ) | sort |
while read -r f; do
    install -D -m 0644 "$SRC/$f" "$ROOT/usr/share/$PKG/$f"
done

# ---- launcher ----
install -d "$ROOT/usr/bin"
cat <<'LAUNCH' > "$ROOT/usr/bin/$PKG"
#!/bin/sh
PYTHONPATH=/usr/share/tuxoterritory exec python3 -m tuxoterritory "$@"
LAUNCH
chmod 0755 "$ROOT/usr/bin/$PKG"

# ---- desktop entry & icon ----
install -d "$ROOT/usr/share/applications" "$ROOT/usr/share/icons/hicolor/256x256/apps"
cat <<'DESK' > "$ROOT/usr/share/applications/$PKG.desktop"
[Desktop Entry]
Type=Application
Name=Tuxo Territory
Comment=Antarctic tactical roguelike (3 Episodes: Fueldump, Siwa Oasis, Goldrush) & Map Editor
Comment[hu]=Antarktiszi taktikai roguelike (3 epizód: Fueldump, Siwa Oázis, Aranyláz) és pályaszerkesztő
Exec=tuxoterritory
Icon=tuxoterritory
Terminal=false
Categories=Game;RolePlaying;StrategyGame;
Keywords=roguelike;tactical;penguin;tuxo;enemy-territory;
DESK
chmod 0644 "$ROOT/usr/share/applications/$PKG.desktop"
install -m 0644 "$HERE/tuxoterritory.png" "$ROOT/usr/share/icons/hicolor/256x256/apps/$PKG.png"

# ---- copyright & docs ----
DOC="$ROOT/usr/share/doc/$PKG"
install -d "$DOC"
{
    echo "Format: https://www.debian.org/doc/packaging-manuals/copyright-format/1.0/"
    echo "Upstream-Name: Tuxo Territory"
    echo "Source: https://github.com/sipiatti/tuxoterritory"
    echo ""
    echo "Files: *"
    echo "Copyright: 2026 Siposs Attila"
    echo "License: MIT"
    sed 's/^/ /; s/^ $/ ./' "$SRC/LICENSE"
    echo ""
    echo "Files: tuxoterritory/assets/fonts/*"
    echo "Copyright: The Baloo Project Authors"
    echo "License: OFL-1.1"
    sed 's/^/ /; s/^ $/ ./' "$SRC/tuxoterritory/assets/fonts/OFL.txt"
} > "$DOC/copyright"
install -m 0644 "$SRC/README.md" "$DOC/README.md"
chmod 0644 "$DOC/copyright" "$DOC/README.md"

# ---- DEBIAN control ----
install -d -m 0755 "$ROOT/DEBIAN"
SIZE=$(du -sk --exclude=DEBIAN "$ROOT" | cut -f1)
cat <<CTRL > "$ROOT/DEBIAN/control"
Package: $PKG
Version: $VERSION
Section: games
Priority: optional
Architecture: all
Depends: python3, python3-pygame, python3-numpy
Installed-Size: $SIZE
Maintainer: $MAINTAINER
Homepage: https://github.com/sipiatti/tuxoterritory
Description: Antarctic tactical roguelike with 3 episodes and map editor
 Tuxo Territory is a turn-based, tile-based tactical roguelike in the Tuxo
 universe featuring three complete 5-zone episodes (Fueldump, Siwa Oasis,
 Goldrush), six procedural mini-dungeons, RPG progression and perks,
 full campaign save/load, procedural audio, and a built-in JSON map editor.
CTRL
( cd "$ROOT" && find usr -type f -print0 | sort -z | xargs -0 md5sum ) > "$ROOT/DEBIAN/md5sums"
chmod 0644 "$ROOT/DEBIAN/control" "$ROOT/DEBIAN/md5sums"
find "$ROOT" -type d -exec chmod 0755 {} +

dpkg-deb --root-owner-group --build "$ROOT" "$DEB"
echo "$DEB"
