#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-3.0-or-later
# Installs Sluice with one command, on any distribution:
#
#   curl -fsSL https://raw.githubusercontent.com/Matt-B-007/Sluice/main/get.sh | bash
#
# It downloads the latest release from GitHub, checks it against its .sha256 file, runs its install.sh (which offers
# the system packages Sluice needs and asks before running that command), and deletes everything it downloaded.
# Run it again at any time to update or repair Sluice; your settings are kept.
#
#   ... | bash -s -- --beta           the latest test version instead of the latest stable one
#   ... | bash -s -- --version 0.12.2 a particular version
#   ... | bash -s -- --yes            do not ask before the package command
#   ... | bash -s -- --no-system      skip the system packages (installed already)
#   ... | bash -s -- --no-launch      do not start Sluice at the end
#   ... | bash -s -- --from-source    the newest code on the main branch instead of a release (no checksum to check)
#   ... | bash -s -- --uninstall      remove Sluice (runs its own uninstaller)
#
# Rather read it first? Download it, look, then run it:
#   curl -fsSLO https://raw.githubusercontent.com/Matt-B-007/Sluice/main/get.sh && less get.sh && bash get.sh
#
# Everything is inside main(), called on the last line, so a download cut short runs nothing.

# pick_release FILE CHANNEL WANT: "tag zip-url checksum-url" of the newest release the channel takes (or the one wanted),
# from GitHub's release list, with Sluice's version order (0.13.0-beta.1 < 0.13.0-rc.1 < 0.13.0 < 0.13.1). Plain shell and
# awk: the list is read for its tag names and download addresses only.
pick_release() {
    local file="$1" channel="$2" want="${3#[vV]}" tag best="" best_key="" key zip sum
    while IFS= read -r tag; do
        [ -n "$tag" ] || continue
        if [ -n "$want" ]; then
            [ "${tag#[vV]}" = "$want" ] || continue
        elif [ "$channel" != beta ] && printf '%s' "$tag" | grep -Eiq '[0-9][-.]?(alpha|beta|pre|rc|a|b)'; then
            continue
        fi
        zip="$(grep -o '"browser_download_url": *"[^"]*"' "$file" | sed 's/.*"\(https*:[^"]*\|file:[^"]*\)"$/\1/' \
            | grep -E "/$tag/sluice-[A-Za-z0-9._-]+\.zip$" | head -n 1 || true)"
        sum="$(grep -o '"browser_download_url": *"[^"]*"' "$file" | sed 's/.*"\(https*:[^"]*\|file:[^"]*\)"$/\1/' \
            | grep -Fx "$zip.sha256" | head -n 1 || true)"
        [ -n "$zip" ] && [ -n "$sum" ] || continue
        key="$(printf '%s\n' "$tag" | awk '{
            t = tolower($0); sub(/^ *v/, "", t)
            match(t, /^[0-9]+(\.[0-9]+)*/); nums = substr(t, 1, RLENGTH); rest = substr(t, RLENGTH + 1)
            n = split(nums, part, "."); key = ""
            for (i = 1; i <= 4; i++) key = key sprintf("%09d", (i <= n ? part[i] : 0))
            sub(/^[-. ]*/, "", rest); pre = 9; num = 0
            if (match(rest, /^(alpha|beta|pre|rc|a|b)/)) {
                word = substr(rest, 1, RLENGTH); rest = substr(rest, RLENGTH + 1); sub(/^[-. ]*/, "", rest)
                pre = (word == "alpha" || word == "a") ? 0 : (word == "rc") ? 2 : 1
                if (match(rest, /^[0-9]+/)) num = substr(rest, 1, RLENGTH)
            }
            printf "%s%d%09d\n", key, pre, num }')"
        if [ -z "$best" ] || [[ "$key" > "$best_key" ]]; then
            best="$tag $zip $sum"; best_key="$key"
        fi
    done < <(grep -o '"tag_name": *"[^"]*"' "$file" | sed 's/.*"\([^"]*\)"$/\1/')
    [ -n "$best" ] || return 3
    printf '%s\n' "$best"
}

# unpack TOOL ZIP DEST: unpack safely (no absolute paths, no "..") and make the scripts runnable
unpack() {
    local tool="$1" zip="$2" dest="$3" names
    mkdir -p "$dest"
    case "$tool" in
        unzip) names="$(unzip -Z1 "$zip")" ;;
        bsdtar) names="$(bsdtar -tf "$zip")" ;;
        *) names="$(python3 -c 'import sys, zipfile; print("\n".join(zipfile.ZipFile(sys.argv[1]).namelist()))' "$zip")" ;;
    esac
    if printf '%s\n' "$names" | grep -Eq '(^/|(^|/)\.\.(/|$))'; then
        echo "unsafe path in the zip" >&2
        return 1
    fi
    case "$tool" in
        unzip) unzip -q "$zip" -d "$dest" ;;
        bsdtar) bsdtar -xf "$zip" -C "$dest" ;;
        *) python3 -m zipfile -e "$zip" "$dest" ;;
    esac || return 1
    find "$dest" -maxdepth 3 -type f \( -name install.sh -o -name uninstall.sh -o -name get.sh \) -exec chmod 755 {} +
    find "$dest" -maxdepth 4 -type f -path '*/bin/*' -exec chmod 755 {} +
}

main() {
    set -euo pipefail
    local repo="${SLUICE_REPO:-Matt-B-007/Sluice}"
    local api="${SLUICE_RELEASES_URL:-https://api.github.com/repos/$repo/releases?per_page=20}"
    local channel="stable" want="" pass=() from_source=0 uninstall=0
    while [ $# -gt 0 ]; do
        case "$1" in
            --from-source) from_source=1 ;;
            --uninstall) uninstall=1 ;;
            --beta) channel="beta" ;;
            --stable) channel="stable" ;;
            --version) shift; want="${1:-}" ;;
            --version=*) want="${1#--version=}" ;;
            -h|--help) sed -n '3,21p' "${BASH_SOURCE[0]:-get.sh}" 2>/dev/null | sed 's/^# \{0,1\}//'; return 0 ;;
            *) pass+=("$1") ;;
        esac
        shift
    done

    say() { printf '%s\n' "$*"; }
    fail() { printf 'Sluice could not be installed: %s\n' "$*" >&2; exit 1; }

    if [ "$uninstall" = 1 ]; then  # 0.13.1: the installed Sluice removes itself (it lists what it removes and asks first)
        local installed
        installed="$(command -v sluice || true)"
        [ -n "$installed" ] || [ ! -x "$HOME/.local/bin/sluice" ] || installed="$HOME/.local/bin/sluice"
        if [ -z "$installed" ]; then
            printf 'Sluice is not installed for this user, so there is nothing to remove.\n' >&2
            exit 1
        fi
        if [ -r /dev/tty ]; then
            exec "$installed" --uninstall "${pass[@]}" < /dev/tty
        fi
        exec "$installed" --uninstall --yes "${pass[@]}" < /dev/null
    fi

    [ "$(id -u)" != 0 ] || [ -n "${SLUICE_ALLOW_ROOT:-}" ] || fail "run this as your normal user, not with sudo (Sluice installs for you, in your home folder; it asks for sudo only for the one package command)."
    # 0.15.0-beta.17: no Python needed. The checksum: sha256sum (or shasum); the zip: unzip, bsdtar or python3.
    sha256() { if command -v sha256sum >/dev/null 2>&1; then sha256sum "$1"; else shasum -a 256 "$1"; fi | cut -d' ' -f1; }
    command -v sha256sum >/dev/null 2>&1 || command -v shasum >/dev/null 2>&1 || fail "sha256sum is needed (coreutils)."
    local unpacker=""
    for tool in unzip bsdtar python3; do command -v "$tool" >/dev/null 2>&1 && { unpacker="$tool"; break; }; done
    [ -n "$unpacker" ] || fail "unzip is needed to unpack Sluice. Install it with your package manager (it is called unzip), then run this again."
    if command -v curl >/dev/null 2>&1; then
        fetch() { curl -fsSL --retry 3 --connect-timeout 15 -o "$2" "$1"; }
    elif command -v wget >/dev/null 2>&1; then
        fetch() { wget -q --tries=3 --timeout=15 -O "$2" "$1"; }
    else
        fail "curl or wget is needed to download Sluice."
    fi

    SLUICE_GET_TMP="$(mktemp -d "${TMPDIR:-/tmp}/sluice-get.XXXXXX")"  # (global: the clean-up runs after main has returned)
    trap 'rm -rf "${SLUICE_GET_TMP:-/nonexistent}"' EXIT
    local tmp="$SLUICE_GET_TMP"

    local tag zip_url sum_url
    if [ "$from_source" = 1 ]; then  # 0.13.1: the main branch, as it is now; there is no published checksum for it
        tag="main (from source)"
        zip_url="https://codeload.github.com/$repo/zip/refs/heads/main"
        say "==> Downloading the newest code from the main branch (not a release: there is no checksum to check it against)"
        fetch "$zip_url" "$tmp/sluice.zip" || fail "the download failed."
    else
    say "==> Finding the ${want:+requested}${want:-latest $channel} Sluice release"
    fetch "$api" "$tmp/releases.json" || fail "could not reach GitHub ($api). Check your internet connection."
    local picked
    picked="$(pick_release "$tmp/releases.json" "$channel" "$want")" \
        || fail "no ${want:+release $want}${want:-$channel release} with a downloadable zip and checksum was found on GitHub."
    read -r tag zip_url sum_url <<<"$picked"
    case "$zip_url$sum_url" in *[!A-Za-z0-9._~:/?#@%+=\&-]*) fail "the release's download address looks wrong." ;; esac
    case "$zip_url" in https://*) ;; file://*) [ -n "${SLUICE_RELEASES_URL:-}" ] || fail "the release's download address is not https." ;;
        *) fail "the release's download address is not https." ;; esac

    say "==> Downloading Sluice $tag"
    fetch "$zip_url" "$tmp/sluice.zip" || fail "the download failed."
    fetch "$sum_url" "$tmp/sluice.zip.sha256" || fail "the checksum file could not be downloaded."
    local expected actual
    expected="$(tr -s ' \t' ' ' < "$tmp/sluice.zip.sha256" | cut -d' ' -f1 | tr 'A-F' 'a-f')"
    actual="$(sha256 "$tmp/sluice.zip")"
    [ -n "$expected" ] && [ "$expected" = "$actual" ] || fail "the download does not match its checksum (it may be damaged). Nothing was installed; try again."
    say "Checked: the download matches its checksum."
    fi

    unpack "$unpacker" "$tmp/sluice.zip" "$tmp/src" || fail "the zip could not be unpacked."
    local here
    here="$(dirname "$(find "$tmp/src" -maxdepth 3 -name install.sh -type f | head -n 1)")"
    [ -f "$here/install.sh" ] || fail "the release has no install.sh."

    say "==> Installing (this copies Sluice to ~/.local/share/sluice; the download is deleted afterwards)"
    # The script came in through a pipe, so questions are asked on the terminal itself; with no terminal, nothing is asked.
    if [ -r /dev/tty ] && [ -w /dev/tty ] && { : < /dev/tty; } 2>/dev/null; then
        SLUICE_FROM_GET=1 bash "$here/install.sh" "${pass[@]}" < /dev/tty
    else
        SLUICE_FROM_GET=1 bash "$here/install.sh" --yes "${pass[@]}" < /dev/null
    fi
    say ""
    say "Sluice $tag is installed. Run this same command again at any time to update or repair it."
}

main "$@"
