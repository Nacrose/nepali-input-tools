#!/bin/sh
set -eu
cd "$(dirname "$0")/../.."
version="$(python3 -c 'import tomllib; print(tomllib.load(open("Cargo.toml", "rb"))["package"]["version"])')"
export MACOSX_DEPLOYMENT_TARGET=13.0
cargo build --release --locked --offline
arch="$(uname -m)"
bundle="target/native-macos/Nepali Phonetic.app"
contents="$bundle/Contents"
mkdir -p "$contents/MacOS" "$contents/Frameworks" "$contents/Resources"
cp native/macos/Info.plist "$contents/Info.plist"
cp assets/icons/nepali-phonetic.icns "$contents/Resources/"
plutil -replace CFBundleShortVersionString -string "$version" "$contents/Info.plist"
plutil -replace CFBundleVersion -string "$version" "$contents/Info.plist"
cp target/release/libnepali_input.dylib "$contents/Frameworks/"
install_name_tool -id '@rpath/libnepali_input.dylib' "$contents/Frameworks/libnepali_input.dylib"
clang -fobjc-arc -mmacosx-version-min=13.0 -framework Cocoa -framework Carbon -framework InputMethodKit     -Wl,-rpath,@executable_path/../Frameworks native/macos/InputController.m     "$contents/Frameworks/libnepali_input.dylib" -o "$contents/MacOS/NepaliPhonetic"
identity="${MACOS_SIGN_IDENTITY:--}"
for file in "$contents/Frameworks/libnepali_input.dylib" "$bundle"; do
    if [ "$identity" = "-" ]; then
        codesign --force --sign - "$file"
    else
        codesign --force --options runtime --timestamp --sign "$identity" "$file"
    fi
done
plutil -lint "$contents/Info.plist"
codesign --verify --deep --strict "$bundle"
ditto -c -k --keepParent "$bundle" "target/nepali-phonetic-${version}-macos-${arch}.zip"
