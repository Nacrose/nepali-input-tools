#!/bin/sh
set -eu
cd "$(dirname "$0")/.."

stage="$(mktemp -d)"
trap 'rm -r -- "$stage"' EXIT
chmod 755 "$stage"
sh linux/stage.sh "$stage"
architecture="$(dpkg --print-architecture)"
version="$(/usr/bin/python3 -c 'import tomllib; print(tomllib.load(open("Cargo.toml", "rb"))["package"]["version"])')"
libc_version="$(readelf --version-info "$stage/usr/lib/nepali-input/libnepali_input.so" |
    awk '{ for (i = 1; i < NF; i++) if ($i == "Name:" && $(i+1) ~ /^GLIBC_[0-9.]+$/) print substr($(i+1), 7) }' |
    sort -V | tail -n 1)"
if [ -z "$libc_version" ]; then
    echo "Unable to find the glibc requirement in the native library." >&2
    exit 1
fi
mkdir -p "$stage/DEBIAN"
cat > "$stage/DEBIAN/control" <<CONTROL
Package: nepali-phonetic
Version: $version
Section: utils
Priority: optional
Architecture: $architecture
Maintainer: Nepali Phonetic project
Depends: libc6 (>= $libc_version), libgcc-s1, ibus, python3, python3-gi, gir1.2-ibus-1.0
Recommends: gir1.2-gtk-3.0
Description: Offline Roman-to-Nepali Unicode input method for IBus
 Type phonetically in standard desktop text fields and choose from ranked
 Nepali word suggestions. Includes a GTK typing preview.
CONTROL
dpkg-deb --root-owner-group --build "$stage" "target/nepali-phonetic_${version}_${architecture}.deb"
