#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-3.0-or-later
# Sluice's script tests: every test_* function in tests/test-*.sh, each in its own shell with its own pretend home folder.
# The command-line program is built first (cargo); the window is used where it is built (scripts/check.sh builds it).
#   bash tests/run.sh                 all of them
#   bash tests/run.sh install         only tests/test-install.sh
# At the end each failed test is named again: "FAILED: <file>::<test> - <why>".
set -uo pipefail
cd "$(dirname "$0")/.." || exit 1
# shellcheck source=tests/lib.sh
. tests/lib.sh
(cd rust/sluice_cli && cargo build --quiet) || { echo "FAILED: the command-line program does not build"; exit 1; }

passed=0
failures=()
test_limit="${SLUICE_TEST_LIMIT:-300}"
files=(tests/test-*.sh)
if [ $# -gt 0 ]; then
    files=()
    for name in "$@"; do files+=("tests/test-$name.sh"); done
fi
for file in "${files[@]}"; do
    tests="$(bash -c ". tests/lib.sh; . '$file'; declare -F | awk '{print \$3}' | grep '^test_'")"
    for test in $tests; do
        out="$(mktemp)"
        # (0.16.0-beta.10) each test with a time limit, nothing to read and no way to a desktop (GitHub has neither), in a
        # session of its own that is ended with everything it started: a test that stalled held up the whole check with no
        # word of which, since a test shows only as a dot
        # shellcheck disable=SC2016  # (the test's script is in single quotes on purpose: $1, $2 and $HOME are its own)
        setsid env -u DISPLAY -u WAYLAND_DISPLAY -u DBUS_SESSION_BUS_ADDRESS BROWSER=true \
            timeout -s KILL "$test_limit" bash -uo pipefail -c '
            set -e
            . tests/lib.sh
            # shellcheck source=/dev/null  # (the test file is chosen at run time; each is checked on its own)
            . "$1"
            fresh_home
            trap "rm -rf \"\$HOME\"" EXIT
            cd "$HOME"
            "$2"' _ "$file" "$test" >"$out" 2>&1 </dev/null &
        pid=$!
        code=0
        wait "$pid" || code=$?
        kill -KILL -- "-$pid" 2>/dev/null || true
        [ "$code" = 137 ] && echo "(stopped: still running after $test_limit seconds)" >>"$out"
        if [ "$code" = 0 ]; then
            passed=$((passed + 1))
            printf '.'
        else
            printf 'F'
            failures+=("$file::$test - $(tail -n 3 "$out" | tr '\n' ' ' | cut -c1-300)")
        fi
        rm -f "$out"
    done
done
echo
if [ "${#failures[@]}" -gt 0 ]; then
    echo "${#failures[@]} failed, $passed passed"
    echo "Tests that failed:"
    printf 'FAILED: %s\n' "${failures[@]}"
    if [ "${GITHUB_ACTIONS:-}" = "true" ]; then
        printf '::error::Test failed: %s\n' "${failures[@]}"
    fi
    exit 1
fi
echo "$passed passed"
