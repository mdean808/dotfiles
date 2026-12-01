#!/bin/sh
palette="$HOME/.local/share/nvim/matugen-palette.lua"
hosts="${XDG_STATE_HOME:-$HOME/.local/state}/matugen/nvim-palette-hosts"

[ -f "$palette" ] || exit 0

if [ $# -gt 0 ]; then
  mkdir -p "$(dirname "$hosts")"
  for host; do
    grep -qxF "$host" "$hosts" 2>/dev/null || printf '%s\n' "$host" >>"$hosts"
  done
else
  [ -s "$hosts" ] || exit 0
  set -- $(cat "$hosts")
fi

for host; do
  ssh -o BatchMode=yes -o ConnectTimeout=5 "$host" '
    dir=~/.local/share/nvim
    mkdir -p "$dir" && cat >"$dir/matugen-palette.lua.tmp" \
      && mv "$dir/matugen-palette.lua.tmp" "$dir/matugen-palette.lua" \
      && { [ ! -f ~/.config/matugen/hooks/reload-nvim.sh ] || sh ~/.config/matugen/hooks/reload-nvim.sh --no-push; }
  ' <"$palette" &
done
wait
exit 0
