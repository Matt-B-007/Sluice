#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-3.0-or-later
# The checks themselves (was test_check_script.py): CI runs only scripts/check.sh, every shell script is checked, the
# tool versions are pinned once, and the version files and the README follow the release rules.

test_the_check_script_rejects_an_unknown_section() {
    local code=0
    bash "$ROOT/scripts/check.sh" frobnicate >/dev/null 2>&1 || code=$?
    assert_eq "$code" 1
}

test_every_shell_script_is_checked() {
    local script listed
    listed="$(sed -n '/^check_shell()/,/^}/p' "$ROOT/scripts/check.sh")"
    for script in install.sh uninstall.sh get.sh bin/sluice bin/sluice-distro; do
        assert_contains "$listed" "$script"
    done
    assert_contains "$listed" "tools/*.sh"
    assert_contains "$listed" "tests/*.sh"
}

test_workflows_run_their_checks_only_through_the_check_script() {
    local ci="$ROOT/.github/workflows/ci.yml"
    [ -f "$ci" ] || { echo "SKIPPED: no workflows in this copy"; return 0; }
    if grep -nE '^\s+run: .*(pytest|cargo clippy|cargo test|shellcheck|ruff)' "$ci"; then
        fail "ci.yml runs a check itself instead of scripts/check.sh"
    fi
    [ "$(grep -c 'bash scripts/check.sh' "$ci")" -ge 2 ] || fail "every CI job runs scripts/check.sh"
}

test_tool_versions_are_pinned_once() {
    . "$ROOT/scripts/tool-versions"
    [ -n "$SHELLCHECK_VERSION" ] && [ -n "$RUFF_VERSION" ] || fail "the pinned versions are missing"
    local rust
    for crate in sluice_dsp sluice_app sluice_cli; do
        rust="$(sed -n 's/^channel = "\(.*\)"/\1/p' "$ROOT/rust/$crate/rust-toolchain.toml")"
        assert_eq "$rust" "$(sed -n 's/^channel = "\(.*\)"/\1/p' "$ROOT/rust/sluice_dsp/rust-toolchain.toml")"
    done
}

test_the_readme_has_one_whats_new_and_at_most_one_beta_section() {
    local version
    version="$(sed -n 's/^__version__ = "\(.*\)"/\1/p' "$ROOT/sluice/__init__.py")"
    assert_eq "$(grep -c "^## What's new in " "$ROOT/README.md")" 1
    grep -q "^## What's new in $version$" "$ROOT/README.md" || fail "the README's What's new is not for $version"
    [ "$(grep -c '^### In beta\.' "$ROOT/README.md")" -le 1 ] || fail "more than one ### In beta section"
}

test_the_version_is_the_same_everywhere() {
    local version
    version="$(sed -n 's/^__version__ = "\(.*\)"/\1/p' "$ROOT/sluice/__init__.py")"
    # (0.15.0-beta.29: pyproject.toml went; sluice/__init__.py is the one place the version is written)
    grep -q "^## $version$" "$ROOT/CHANGELOG.md" || fail "CHANGELOG.md has no section for $version"
    # (0.15.0-beta.24: Sluice carries the newest sections only; tools/check-version.py says which)
    python3 "$ROOT/tools/check-version.py" >/dev/null 2>&1 || fail "sluice/data/CHANGELOG.md is not the newest sections of CHANGELOG.md"
    head -1 "$ROOT/sluice/data/CHANGELOG.md" | grep -q "^# Changelog" || fail "sluice/data/CHANGELOG.md has no heading"
}

test_every_source_file_says_its_licence() {
    local file
    for file in "$ROOT"/rust/*/src/*.rs "$ROOT"/rust/sluice_app/qml/*.qml "$ROOT"/bin/sluice "$ROOT"/bin/sluice-distro \
        "$ROOT"/*.sh "$ROOT"/tests/*.sh "$ROOT"/tools/*.sh "$ROOT"/sluice/*.py; do
        head -n 3 "$file" | grep -q "SPDX-License-Identifier: GPL-3.0-or-later" || fail "no licence line in $file"
    done
}

# The fonts Sluice ships are cut down (tools: fontTools), so they must not share a name with the full fonts a computer may
# have installed: Qt mixed the two up and drew the channel menu's words as symbols (0.15.0-beta.28, on a computer with
# Inter installed). Each one's family name starts with "Sluice ".
test_the_shipped_fonts_have_names_of_their_own() {
    command -v fc-scan >/dev/null 2>&1 || { echo "SKIPPED: no fc-scan (fontconfig)"; return 0; }
    local font family
    # (0.16.0-beta.1: the fonts are WOFF files now, so both kinds are checked; a kind with no file is skipped)
    for font in "$ROOT"/sluice/data/fonts/*.ttf "$ROOT"/sluice/data/fonts/*.woff; do
        [ -e "$font" ] || continue
        family="$(fc-scan --format '%{family}' "$font")"
        case "$family" in
            Sluice\ *) ;;
            *) fail "$(basename "$font") is called \"$family\": it needs a name starting with \"Sluice \"" ;;
        esac
    done
}
