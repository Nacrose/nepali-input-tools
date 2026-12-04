#!/bin/sh
set -eu

if [ "$#" -ne 2 ] || [ "$(id -u)" -ne 0 ]; then
    echo "Usage: sudo $0 PUBLIC_KEY.asc EXPECTED_FINGERPRINT" >&2
    exit 2
fi

keyfile="$1"
fingerprint="$2"
case "$fingerprint" in ''|*[!0-9A-F]*) echo "Use the published uppercase key fingerprint." >&2; exit 2 ;; esac
case "${#fingerprint}" in 40|64) ;; *) echo "Use the full key fingerprint." >&2; exit 2 ;; esac

if [ "$(dpkg-query -W -f='${Status}' unattended-upgrades 2>/dev/null || true)" != "install ok installed" ]; then
    echo "Install unattended-upgrades before enabling automatic Nepali Phonetic updates." >&2
    exit 1
fi

work="$(mktemp -d)"
trap 'rm -r -- "$work"' EXIT
export GNUPGHOME="$work"
gpg --batch --quiet --import < "$keyfile"
keys="$(gpg --batch --with-colons --list-keys | awk -F: '$1=="pub" { primary=1 } $1=="fpr" && primary { print $10; primary=0 }')"
if [ "$keys" != "$fingerprint" ]; then
    echo "The key file must contain exactly the expected repository signing key." >&2
    exit 1
fi
gpg --batch --export "$fingerprint" > "$work/nepali-input-tools.gpg"
install -Dm644 "$work/nepali-input-tools.gpg" /etc/apt/keyrings/nepali-input-tools.gpg
install -Dm644 /dev/stdin /etc/apt/sources.list.d/nepali-input-tools.sources <<'SOURCE'
Types: deb
URIs: https://nacrose.github.io/nepali-input-tools/
Suites: stable
Components: main
Architectures: amd64
Signed-By: /etc/apt/keyrings/nepali-input-tools.gpg
SOURCE
install -Dm644 /dev/stdin /etc/apt/preferences.d/nepali-input-tools <<'PREFERENCES'
Package: nepali-phonetic
Pin: release o=Nepali Input Tools,n=stable
Pin-Priority: 500

Package: *
Pin: origin nacrose.github.io
Pin-Priority: -1
PREFERENCES
install -Dm644 /dev/stdin /etc/apt/apt.conf.d/52nepali-input-tools <<'UNATTENDED'
Unattended-Upgrade::Origins-Pattern {
    "origin=Nepali Input Tools,codename=stable,site=nacrose.github.io";
};
UNATTENDED
echo "Configured the Nepali Phonetic source. Run apt update to check that the signed archive is reachable."
echo "Your existing system APT schedule controls the update frequency."
