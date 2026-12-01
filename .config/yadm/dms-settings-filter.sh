#!/bin/sh
set -e

local_settings="$HOME/.config/dms/settings.local.json"

if [ ! -f "$local_settings" ]; then
  exec cat
fi

case "$1" in
  clean)
    out=$(jq --indent 2 --slurpfile local "$local_settings" \
      'with_entries(select(.key as $k | $local[0] | has($k) | not))')
    ;;
  smudge)
    out=$(jq --indent 2 --slurpfile local "$local_settings" '. * $local[0]')
    ;;
  *)
    echo "usage: $0 clean|smudge" >&2
    exit 2
    ;;
esac
printf '%s' "$out"
