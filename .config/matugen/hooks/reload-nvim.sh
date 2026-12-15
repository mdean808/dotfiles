#!/bin/sh
# nvim keeps its server sockets in $XDG_RUNTIME_DIR, or in nvim.$USER under
# $TMPDIR (or /tmp) when that is unset, as on macOS.
runtime=${XDG_RUNTIME_DIR:-${TMPDIR:-/tmp}/nvim.$(id -un)}
find "$runtime" -type s -name 'nvim.*.0' 2>/dev/null | while read -r socket; do
	nvim --server "$socket" --remote-expr 'execute("colorscheme " . g:colors_name)' >/dev/null 2>&1 &
done
wait
[ "$1" = --no-push ] && exit 0
push="$HOME/.config/matugen/hooks/push-nvim-palette.sh"
if command -v setsid >/dev/null; then
	setsid -f "$push" >/dev/null 2>&1 </dev/null
else
	nohup "$push" >/dev/null 2>&1 </dev/null &
fi
