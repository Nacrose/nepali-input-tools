#!/usr/bin/env bash
set -euo pipefail

IFS=, read -r -a releases <<< "$1"
package_version="$(python3 -c 'import tomllib; print(tomllib.load(open("Cargo.toml", "rb"))["package"]["version"])')"
scratch="$(mktemp -d)"
trap 'rm -rf -- "$scratch"' EXIT

for release in "${releases[@]}"; do
    if [[ "$release" =~ ^([0-9]+\.[0-9]+\.[0-9]+)=([a-f0-9]{7,40})$ ]]; then
        version="${BASH_REMATCH[1]}"
        commit="$(git rev-parse --verify "${BASH_REMATCH[2]}^{commit}")"
    else
        echo "Expected a version=commit pair, got: $release" >&2
        exit 1
    fi
    tag="v$version"
    if git show-ref --verify --quiet "refs/tags/$tag"; then
        test "$(git rev-parse "refs/tags/$tag^{commit}")" = "$commit"
    fi
    if gh release view "$tag" --json tagName >/dev/null 2>&1; then
        echo "$tag is already published."
        continue
    fi

    checkout="$scratch/$version"
    mkdir "$checkout"
    package="nepali-phonetic_${version}_amd64.deb"
    if [[ "$version" = 0.1.0 || "$version" = 0.1.1 ]]; then
        test "$commit" = "$(git rev-parse refs/remotes/origin/archive/linux-prototypes)"
        git show "$commit:binaries/$package" > "$checkout/$package"
        notes=(--notes "Archived Linux prototype $version. The Debian package was restored from the original extracted payload. A matching source snapshot is unavailable.")
    else
        git merge-base --is-ancestor "$commit" HEAD
        git archive "$commit" | tar -x -C "$checkout"
        (cd "$checkout" && cargo test --locked --offline && sh linux/build-deb.sh)
        checkout="$checkout/target"
        notes=(--generate-notes)
    fi
    (
        cd "$checkout"
        test "$(dpkg-deb -f "$package" Version)" = "$version"
        sha256sum "$package" > SHA256SUMS
    )
    latest=false
    if [[ "$version" = "$package_version" ]]; then latest=true; fi
    gh release create "$tag" "$checkout/$package" \
        "$checkout/SHA256SUMS" --target "$commit" --latest="$latest" "${notes[@]}"
done
