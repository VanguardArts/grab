#!/usr/bin/env bash
# Build an RPM (noarch) with rpmbuild.
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."

NAME=grab
VERSION=1.0.0

TOPDIR="$(mktemp -d)"
trap 'rm -rf "$TOPDIR"' EXIT
for d in BUILD RPMS SOURCES SPECS SRPMS; do mkdir -p "$TOPDIR/$d"; done

SRC="$TOPDIR/SOURCES/${NAME}-${VERSION}"
mkdir -p "$SRC"
install -m 644 app.py "$SRC/app.py"
install -m 644 packaging/grab.desktop "$SRC/grab.desktop"
cp -r packaging/hicolor "$SRC/hicolor"
tar -czf "$TOPDIR/SOURCES/${NAME}-${VERSION}.tar.gz" \
    -C "$TOPDIR/SOURCES" "${NAME}-${VERSION}"

install -m 644 packaging/rpm/grab.spec "$TOPDIR/SPECS/grab.spec"

rpmbuild --define "_topdir $TOPDIR" -bb "$TOPDIR/SPECS/grab.spec"

mkdir -p build/rpm
find "$TOPDIR/RPMS" -name '*.rpm' -exec cp {} build/rpm/ \;
echo "Built RPM(s) in build/rpm/"
