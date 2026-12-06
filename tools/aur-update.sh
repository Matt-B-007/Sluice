#!/usr/bin/env bash
# Point Sluice's Arch package (packaging/aur) at a published release, and write its .SRCINFO.
#
#   bash tools/aur-update.sh v0.15.0-beta.12
#
# It downloads the release's checksum file and its signature, checks the signature against Sluice's two public keys (the
# same check the updater makes), and puts that checksum in the PKGBUILD. It needs curl, Python with the cryptography
# package, and makepkg (so run it on Arch, or an Arch-based system such as CachyOS). It changes nothing outside
# packaging/aur. Publishing is then: copy PKGBUILD and .SRCINFO into your clone of the AUR repository, commit and push
# (docs/PUBLISHING.md says how).
set -euo pipefail

here="$(cd "$(dirname "$0")/.." && pwd)"
tag="${1:-}"
case "$tag" in
    v[0-9]*) ;;
    *) echo "Usage: bash tools/aur-update.sh v<version>   (the release's tag, for example v0.15.0-beta.12)" >&2; exit 2 ;;
esac
for tool in curl python3 makepkg; do
    if ! command -v "$tool" >/dev/null 2>&1; then
        echo "$tool is needed and was not found. (makepkg is Arch's: run this on Arch or an Arch-based system.)" >&2
        exit 1
    fi
done

repo="$(sed -n 's/^url="\(.*\)"$/\1/p' "$here/packaging/aur/PKGBUILD")"
base="$repo/releases/download/$tag"
work="$(mktemp -d)"
trap 'rm -rf "$work"' EXIT
zip="sluice-$tag.zip"
echo "Downloading $zip.sha256 and its signature from $base"
curl -fsSL -o "$work/$zip.sha256" "$base/$zip.sha256"
curl -fsSL -o "$work/$zip.sha256.minisig" "$base/$zip.sha256.minisig"

# the signature, with Sluice's own checker (either key: primary or backup)
PYTHONPATH="$here" python3 - "$work/$zip.sha256" "$work/$zip.sha256.minisig" <<'EOF'
import sys
from sluice import signing
data = open(sys.argv[1], "rb").read()
which = signing.verify(data, open(sys.argv[2], encoding="utf-8").read())
print(f"Good signature ({which} key)")
EOF

sum="$(awk -v name="$zip" '$2 == name || $2 == "*" name { print $1 }' "$work/$zip.sha256")"
if ! [[ "$sum" =~ ^[0-9a-f]{64}$ ]]; then
    echo "The checksum file does not name $zip with a SHA-256 checksum." >&2
    exit 1
fi

# pacman's version: no dashes, and a test version sorts before the release it leads to (0.15.0beta12 < 0.15.0)
version="${tag#v}"
pkgver="$(printf '%s' "$version" | sed -e 's/-//g' -e 's/\.\([a-z]\)/\1/g' -e 's/\([a-z]\)\./\1/g')"
pkgbuild="$here/packaging/aur/PKGBUILD"
sed -i \
    -e "s/^_tag=.*/_tag=$tag/" \
    -e "s/^pkgver=.*/pkgver=$pkgver/" \
    -e "s/^pkgrel=.*/pkgrel=1/" \
    -e "s/^sha256sums=.*/sha256sums=('$sum')/" \
    "$pkgbuild"
(cd "$here/packaging/aur" && makepkg --printsrcinfo > .SRCINFO)
echo "packaging/aur: $tag as pkgver $pkgver, checksum $sum"
echo "Next: copy PKGBUILD and .SRCINFO into your AUR clone, then: git commit -am 'Update to $pkgver' && git push"
