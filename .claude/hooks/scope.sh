#!/usr/bin/env bash
# scope.sh tests-only|no-tests: PreToolUse hook of an agent for Edit and
# Write; blocks (exit 2) the write of a file outside tests/ for the
# tester, inside it for the coder. Bash is not covered: the session
# checks it with scripts/fingerprint.
mode=${1:?usage: scope.sh tests-only|no-tests}
path=$(jq -r '.tool_input.file_path // empty')
[ -n "$path" ] || exit 0
case $path in
    */tests/*) in_tests=1 ;;
    *) in_tests= ;;
esac
case $mode in
    tests-only)
        [ -n "$in_tests" ] || {
            echo "blocked: the tester writes tests/ only, not $path" >&2
            exit 2
        } ;;
    no-tests)
        [ -z "$in_tests" ] || {
            echo "blocked: a test file is not the coder's: $path;" \
                "report the test you think wrong or missing" >&2
            exit 2
        } ;;
    *) echo "scope.sh: unknown mode $mode" >&2; exit 1 ;;
esac
