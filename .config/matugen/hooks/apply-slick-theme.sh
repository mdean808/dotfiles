#!/bin/sh
theme="$HOME/.cache/matugen/slick-theme.json"
settings="${XDG_CONFIG_HOME:-$HOME/.config}/slick/slick/settings.json"

[ -f "$theme" ] || exit 0
mkdir -p "$(dirname "$settings")"
[ -s "$settings" ] || echo '{}' >"$settings"

tmp="$settings.matugen.tmp"
jq --slurpfile theme "$theme" \
  '.importedThemes["imported:matugen"] = $theme[0] | .theme = "imported:matugen"' \
  "$settings" >"$tmp" && mv "$tmp" "$settings"
rm -f "$tmp"
