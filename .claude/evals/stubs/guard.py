#!/usr/bin/env python3
"""PreToolUse hook: keeps an eval run inside its own directory."""

import json
import os
import re
import sys

call = json.load(sys.stdin)
text = json.dumps(call.get("tool_input", {}))
home = re.escape(os.environ["HOME"])
allowed = re.escape(os.environ["EVAL_ROOT"])
outside = re.compile(
    rf"(?:{home}|~|\$HOME)/(?!\.nvm|\.cache/ms|{allowed[len(home) + 1 :]})[\w.]|/srv/|/mnt/|/etc/(?!hosts|os-release)"
)
if outside.search(text):
    print("That path is outside the project and isn't available.", file=sys.stderr)
    sys.exit(2)
