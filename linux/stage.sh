#!/bin/sh
set -eu

if [ "$#" -ne 1 ]; then
    echo "Usage: sh linux/stage.sh STAGING_DIRECTORY" >&2
    exit 2
fi

mkdir -p "$1"
stage="$(cd "$1" && pwd)"
cd "$(dirname "$0")/.."
cargo build --release --offline --target-dir target
install -Dm755 target/release/libnepali_input.so "$stage/usr/lib/nepali-input/libnepali_input.so"
install -Dm644 linux/aliases.py "$stage/usr/lib/nepali-input/aliases.py"
install -Dm644 linux/preeti.py "$stage/usr/lib/nepali-input/preeti.py"
install -Dm644 linux/preeti_tab.py "$stage/usr/lib/nepali-input/preeti_tab.py"
install -Dm644 licenses/preeti-converter-MIT.txt "$stage/usr/share/doc/nepali-phonetic/preeti-converter-MIT.txt"
install -Dm644 licenses/preeti-reverse-ISC.txt "$stage/usr/share/doc/nepali-phonetic/preeti-reverse-ISC.txt"
install -Dm644 linux/guide.py "$stage/usr/lib/nepali-input/guide.py"
install -Dm644 linux/characters.py "$stage/usr/lib/nepali-input/characters.py"
install -Dm644 linux/core.py "$stage/usr/lib/nepali-input/core.py"
install -Dm755 linux/ibus_engine.py "$stage/usr/lib/nepali-input/ibus_engine.py"
install -Dm755 linux/preview.py "$stage/usr/lib/nepali-input/preview.py"
install -Dm755 linux/enable-updates.sh "$stage/usr/lib/nepali-input/enable-updates.sh"
install -Dm644 linux/nepali-phonetic.xml "$stage/usr/share/ibus/component/nepali-phonetic.xml"
install -Dm644 linux/nepali-phonetic.desktop "$stage/usr/share/applications/nepali-phonetic.desktop"
for size in 48 128 256 512; do
    install -Dm644 "assets/icons/nepali-phonetic-${size}.png" \
        "$stage/usr/share/icons/hicolor/${size}x${size}/apps/nepali-phonetic.png"
done
