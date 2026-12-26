#!/usr/bin/env bash
set -euo pipefail

input=$(cat)
out=$(printf '%s' "$input" | codegraph prompt-hook)
[[ -z $out ]] && exit 0

case $out in
  '<codegraph_context note="CodeGraph found indexed symbols'*)
    printf '%s\n' "$out"
    exit 0
    ;;
esac

names_indexed_code() {
  python3 -I -c '
import json, pathlib, re, sqlite3, sys

event = json.load(sys.stdin)
prompt = event.get("prompt", "")
cwd = pathlib.Path(event.get("cwd") or ".").resolve()

db = next((d / ".codegraph" / "codegraph.db" for d in (cwd, *cwd.parents)
           if (d / ".codegraph" / "codegraph.db").is_file()), None)
if db is None:
    sys.exit(3)

identifiers = set(re.findall(
    r"\b(?:[a-z]+[A-Z]\w*|[A-Za-z]+_\w+|[A-Z][a-z]+[A-Z]\w*)\b", prompt))
files = {m.group(0).rsplit("/", 1)[-1] for m in re.finditer(
    r"[\w/-]+\.(?:py|ts|tsx|js|vue|go|rs|sql)\b", prompt)}

conn = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
for name in identifiers:
    if conn.execute("select 1 from nodes where name = ? limit 1", (name,)).fetchone():
        sys.exit(0)
for name in files:
    if conn.execute("select 1 from files where path = ? or path like ? limit 1",
                    (name, f"%/{name}")).fetchone():
        sys.exit(0)
sys.exit(3)
'
}

status=0
printf '%s' "$input" | names_indexed_code || status=$?
[[ $status -eq 3 ]] || printf '%s\n' "$out"
