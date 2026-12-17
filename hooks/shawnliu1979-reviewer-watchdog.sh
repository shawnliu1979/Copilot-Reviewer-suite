# shellcheck shell=bash
script=$1
if [ ! -f "$script" ]; then
  printf 'WARNING: reviewer watchdog unavailable: script missing.\n' >&2
  printf '{}\n'
else
  for python in python3 python py; do
    if command -v "$python" >/dev/null 2>&1; then
      if [ "$python" = "py" ]; then
        if "$python" -3 -c 'import sqlite3, sys; sys.exit(sys.version_info < (3, 6))' >/dev/null 2>&1; then
          "$python" -3 "$script"
          return $?
        fi
      elif "$python" -c 'import sqlite3, sys; sys.exit(sys.version_info < (3, 6))' >/dev/null 2>&1; then
        "$python" "$script"
        return $?
      fi
    fi
  done
  printf 'WARNING: reviewer watchdog unavailable: Python 3 with sqlite3 not found.\n' >&2
  printf '{}\n'
fi
