#!/bin/sh
set -eu

if [ "$#" -lt 3 ]; then
    echo "Usage: $0 OUTPUT_DIRECTORY SIGNING_FINGERPRINT PACKAGE.deb [PACKAGE.deb ...]" >&2
    exit 2
fi

output="$1"
signer="$2"
shift 2
if [ -e "$output" ]; then
    echo "Choose a new output directory so stale packages cannot enter the index." >&2
    exit 2
fi
mkdir -p "$output/pool/main"
output="$(cd "$output" && pwd)"

architectures=""
for package in "$@"; do
    if [ "$(dpkg-deb -f "$package" Package)" != nepali-phonetic ]; then
        echo "Unexpected package: $package" >&2
        exit 1
    fi
    architecture="$(dpkg-deb -f "$package" Architecture)"
    case "$architecture" in amd64|arm64) ;; *) echo "Unsupported architecture: $architecture" >&2; exit 1 ;; esac
    version="$(dpkg-deb -f "$package" Version)"
    install -m644 "$package" "$output/pool/main/nepali-phonetic_${version}_${architecture}.deb"
    case " $architectures " in *" $architecture "*) ;; *) architectures="${architectures:+$architectures }$architecture" ;; esac
done

cd "$output"
for architecture in $architectures; do
    index="dists/stable/main/binary-$architecture"
    mkdir -p "$index"
    dpkg-scanpackages --arch "$architecture" pool /dev/null > "$index/Packages"
    gzip -n -k "$index/Packages"
done

cd dists/stable
{
    printf 'Origin: Nepali Input Tools\nLabel: Nepali Input Tools\nSuite: stable\nCodename: stable\n'
    printf 'Date: %s\n' "$(date -Ru)"
    printf 'Architectures: %s\nComponents: main\nSHA256:\n' "$architectures"
    find main -type f | LC_ALL=C sort | while IFS= read -r path; do
        digest="$(sha256sum "$path")"
        printf ' %s %16s %s\n' "${digest%% *}" "$(wc -c < "$path")" "$path"
    done
} > Release

gpg --batch --armor --local-user "$signer" --clearsign -o InRelease Release
gpg --batch --armor --local-user "$signer" --detach-sign -o Release.gpg Release
gpg --batch --armor --export "$signer" > "$output/nepali-input-tools.asc"
