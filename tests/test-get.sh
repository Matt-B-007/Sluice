#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-3.0-or-later
# get.sh, the one-command installer: picks the release, checks its checksum, unpacks it safely, runs its install.sh; no
# Python needed (0.15.0-beta.17; was test_get_and_channels.py).

load() { eval "$(sed -n '/^pick_release()/,/^}/p; /^unpack()/,/^}/p' "$ROOT/get.sh")"; }

releases() {  # a release list in GitHub's shape
    cat > "$HOME/releases.json" <<'JSON'
[{"tag_name": "v0.15.0-beta.17", "draft": false, "assets": [
   {"name": "sluice-v0.15.0-beta.17.zip", "browser_download_url": "https://github.com/M/S/releases/download/v0.15.0-beta.17/sluice-v0.15.0-beta.17.zip"},
   {"name": "sluice-v0.15.0-beta.17.zip.sha256", "browser_download_url": "https://github.com/M/S/releases/download/v0.15.0-beta.17/sluice-v0.15.0-beta.17.zip.sha256"}]},
 {"tag_name": "v0.14.10", "assets": [
   {"browser_download_url": "https://github.com/M/S/releases/download/v0.14.10/sluice-v0.14.10.zip"}]},
 {"tag_name": "v0.14.2", "assets": [
   {"browser_download_url": "https://github.com/M/S/releases/download/v0.14.2/sluice-v0.14.2.zip"},
   {"browser_download_url": "https://github.com/M/S/releases/download/v0.14.2/sluice-v0.14.2.zip.sha256"}]},
 {"tag_name": "v0.13.0", "assets": [
   {"browser_download_url": "https://github.com/M/S/releases/download/v0.13.0/sluice-v0.13.0.zip"},
   {"browser_download_url": "https://github.com/M/S/releases/download/v0.13.0/sluice-v0.13.0.zip.sha256"}]}]
JSON
    echo "$HOME/releases.json"
}

test_the_newest_release_the_channel_takes_is_picked() {
    load
    local list
    list="$(releases)"
    assert_contains "$(pick_release "$list" beta "")" "v0.15.0-beta.17 https://github.com/M/S/releases/download/v0.15.0-beta.17/sluice-v0.15.0-beta.17.zip "
    # stable: no test versions, and 0.14.10 has no checksum file, so it cannot be checked and is not offered
    assert_contains "$(pick_release "$list" stable "")" "v0.14.2 "
    assert_contains "$(pick_release "$list" stable "0.13.0")" "v0.13.0 "
    if pick_release "$list" stable "9.9" >/dev/null; then fail "a version that is not there must not be picked"; fi
}

test_an_unsafe_zip_is_refused_and_a_good_one_unpacked_with_its_scripts_runnable() {
    command -v zip >/dev/null 2>&1 || { echo "SKIPPED: no zip here"; return 0; }
    load
    mkdir -p "$HOME/z/sluice/bin" && cd "$HOME/z" || return 1
    printf '#!/bin/sh\n' > sluice/install.sh && printf '#!/bin/sh\n' > sluice/bin/sluice && chmod 644 sluice/install.sh sluice/bin/sluice
    zip -qr "$HOME/good.zip" sluice
    local tool
    for tool in unzip bsdtar python3; do
        command -v "$tool" >/dev/null 2>&1 || continue
        rm -rf "$HOME/out"
        unpack "$tool" "$HOME/good.zip" "$HOME/out" || fail "$tool could not unpack a good zip"
        [ -x "$HOME/out/sluice/install.sh" ] && [ -x "$HOME/out/sluice/bin/sluice" ] || fail "$tool: the scripts must be runnable"
    done
    if command -v python3 >/dev/null 2>&1; then  # (zip itself will not write such a path: made by hand)
        python3 -c 'import sys, zipfile; z = zipfile.ZipFile(sys.argv[1], "w"); z.writestr("sluice/../../escape.sh", "x"); z.close()' "$HOME/bad.zip"
        if unpack unzip "$HOME/bad.zip" "$HOME/bad" 2>/dev/null; then fail "a zip with .. in a path must be refused"; fi
        assert_no_file "$HOME/escape.sh"
    fi
}

test_a_release_is_downloaded_checked_and_installed_without_python() {
    command -v zip >/dev/null 2>&1 || { echo "SKIPPED: no zip here"; return 0; }
    fake_tree "$HOME/build/sluice"
    local rel="$HOME/download/v0.15.0-beta.17"  # (as GitHub's addresses: the tag is a folder)
    mkdir -p "$rel"
    (cd "$HOME/build" && zip -qr "$rel/sluice-v0.15.0-beta.17.zip" sluice)
    (cd "$rel" && sha256sum sluice-v0.15.0-beta.17.zip > sluice-v0.15.0-beta.17.zip.sha256)
    printf '[{"tag_name": "v0.15.0-beta.17", "assets": [{"browser_download_url": "file://%s/sluice-v0.15.0-beta.17.zip"}, {"browser_download_url": "file://%s/sluice-v0.15.0-beta.17.zip.sha256"}]}]' "$rel" "$rel" > "$HOME/list.json"
    local bin="$HOME/nopython" found
    mkdir -p "$bin"
    for tool in bash sh curl sha256sum unzip tar find mkdir mktemp rm cp mv cat sed awk grep tr cut head tail dirname basename \
        chmod id ln readlink sort env date wc printf touch uname pwd ls strip; do
        found="$(PATH=/usr/local/bin:/usr/bin:/bin command -v "$tool" || true)"  # (the system's own, not a wrapper)
        [ -z "$found" ] || ln -sf "$found" "$bin/$tool"
    done
    local out
    out="$(PATH="$bin" SLUICE_ALLOW_ROOT=1 SLUICE_RELEASES_URL="file://$HOME/list.json" bash "$ROOT/get.sh" --beta --no-system --no-launch --yes 2>&1)" \
        || fail "get.sh failed: $out"
    assert_contains "$out" "Checked: the download matches its checksum."
    assert_contains "$out" "Sluice v0.15.0-beta.17 is installed."
    assert_file "$HOME/.local/share/sluice/program/bin/sluice-cli"
}

test_a_damaged_download_is_not_installed() {
    command -v zip >/dev/null 2>&1 || { echo "SKIPPED: no zip here"; return 0; }
    fake_tree "$HOME/build/sluice"
    local rel="$HOME/download/v0.15.0-beta.17"
    mkdir -p "$rel"
    (cd "$HOME/build" && zip -qr "$rel/sluice-v0.15.0-beta.17.zip" sluice)
    echo "0000000000000000000000000000000000000000000000000000000000000000  sluice-v0.15.0-beta.17.zip" > "$rel/sluice-v0.15.0-beta.17.zip.sha256"
    printf '[{"tag_name": "v0.15.0-beta.17", "assets": [{"browser_download_url": "file://%s/sluice-v0.15.0-beta.17.zip"}, {"browser_download_url": "file://%s/sluice-v0.15.0-beta.17.zip.sha256"}]}]' "$rel" "$rel" > "$HOME/list.json"
    local out
    if out="$(SLUICE_ALLOW_ROOT=1 SLUICE_RELEASES_URL="file://$HOME/list.json" bash "$ROOT/get.sh" --beta --no-system --yes 2>&1)"; then
        fail "a damaged download must fail"
    fi
    assert_contains "$out" "does not match its checksum"
    assert_no_file "$HOME/.local/share/sluice/program"
}
