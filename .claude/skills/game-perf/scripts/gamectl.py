#!/usr/bin/env python3
import argparse
import glob
import json
import os
import re
import shlex
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

HOME = Path.home()
STEAM = Path(os.environ.get("GAME_PERF_STEAM", HOME / ".local/share/Steam"))
HEROIC = Path(os.environ.get("GAME_PERF_HEROIC", HOME / ".config/heroic"))
STATE = Path(os.environ.get("GAME_PERF_STATE", HOME / ".local/state/game-perf"))
CACHE_PREFIX = "__GL_SHADER_DISK_CACHE_"
ASSIGN = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*=")
TOKEN = re.compile(r'"((?:[^"\\]|\\.)*)"|([{}])|//[^\n]*')


def die(message, code=1):
    print(f"error: {message}", file=sys.stderr)
    sys.exit(code)


def unescape(text):
    return re.sub(r"\\(.)", lambda m: {"n": "\n", "t": "\t"}.get(m[1], m[1]), text)


def escape(text):
    return text.replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n")


class Vdf:
    def __init__(self, text):
        self.text = text
        self.values = {}
        self.blocks = {}
        path, key = [], None
        for m in TOKEN.finditer(text):
            if m[2] == "{":
                if key is None:
                    die("unexpected { in VDF")
                path.append(key[0])
                self.blocks[self.norm(path)] = {"open": m.end(), "depth": len(path)}
                key = None
            elif m[2] == "}":
                if not path:
                    die("unbalanced } in VDF")
                self.blocks[self.norm(path)]["close"] = m.start()
                path.pop()
            elif m[1] is not None:
                if key is None:
                    key = (unescape(m[1]), m)
                else:
                    self.values[self.norm(path + [key[0]])] = (unescape(m[1]), m.start(1), m.end(1))
                    key = None
        if path or key:
            die("truncated VDF")

    @staticmethod
    def norm(path):
        return tuple(p.lower() for p in path)

    def get(self, path):
        hit = self.values.get(self.norm(path))
        return hit[0] if hit else None

    def set(self, path, value):
        hit = self.values.get(self.norm(path))
        if hit:
            return Vdf(self.text[: hit[1]] + escape(value) + self.text[hit[2]:])
        for depth in range(len(path) - 1, 0, -1):
            block = self.blocks.get(self.norm(path[:depth]))
            if block:
                break
        else:
            die(f"no block for {'/'.join(path)}")
        rest, indent, out = path[depth:-1], "\t" * depth, ""
        for i, name in enumerate(rest):
            pad = indent + "\t" * i
            out += f'{pad}"{escape(name)}"\n{pad}{{\n'
        pad = indent + "\t" * len(rest)
        out += f'{pad}"{escape(path[-1])}"\t\t"{escape(value)}"\n'
        for i in range(len(rest) - 1, -1, -1):
            out += indent + "\t" * i + "}\n"
        line = self.text.rfind("\n", 0, block["close"]) + 1
        return Vdf(self.text[:line] + out + self.text[line:])

    def delete(self, path):
        hit = self.values.get(self.norm(path))
        if not hit:
            return self
        start = self.text.rfind("\n", 0, hit[1]) + 1
        return Vdf(self.text[:start] + self.text[self.text.find("\n", hit[2]) + 1:])


def localconfig():
    found = sorted(STEAM.glob("userdata/*/config/localconfig.vdf"), key=lambda p: p.stat().st_mtime)
    found = [p for p in found if p.parts[-3] != "0"]
    if not found:
        die(f"no localconfig.vdf under {STEAM}")
    return found[-1]


def opts_path(appid):
    return ["UserLocalConfigStore", "Software", "Valve", "Steam", "apps", str(appid), "LaunchOptions"]


PRECACHE = ["InstallConfigStore", "Software", "Valve", "Steam", "ShaderCacheManager", "DisableShaderCache"]


def read_vdf(path):
    return Vdf(path.read_text(encoding="utf-8"))


def write_atomic(path, text):
    path = Path(os.path.realpath(path))
    fd, tmp = tempfile.mkstemp(dir=path.parent, prefix=f".{path.name}.")
    with os.fdopen(fd, "w", encoding="utf-8", newline="") as f:
        f.write(text)
        f.flush()
        os.fsync(f.fileno())
    shutil.copymode(path, tmp)
    os.replace(tmp, path)


def edit_vdf(file, path, value):
    before = read_vdf(file)
    after = before.delete(path) if value is None else before.set(path, value)
    key = Vdf.norm(path)
    a = {k: v[0] for k, v in before.values.items() if k != key}
    b = {k: v[0] for k, v in after.values.items() if k != key}
    if a != b or after.get(path) != value:
        die("edit would change other settings; nothing written")
    write_atomic(file, after.text)


def record(kind, target, old, new, note):
    STATE.mkdir(parents=True, exist_ok=True)
    entry = dict(time=time.strftime("%F %T"), kind=kind, target=str(target), old=old, new=new, note=note)
    with open(STATE / "changes.jsonl", "a") as f:
        f.write(json.dumps(entry) + "\n")


def changes():
    f = STATE / "changes.jsonl"
    return [json.loads(line) for line in f.read_text().splitlines()] if f.exists() else []


def procs():
    for d in glob.glob("/proc/[0-9]*"):
        try:
            if os.stat(d).st_uid != os.getuid():
                continue
            comm = Path(d, "comm").read_text().strip()
            args = Path(d, "cmdline").read_bytes().split(b"\0")
            yield int(d[6:]), comm, [a.decode(errors="replace") for a in args if a]
        except OSError:
            continue


def running_games():
    games = []
    for pid, comm, args in procs():
        if comm == "reaper" and "SteamLaunch" in args:
            games.append(next((a for a in args if a.startswith("AppId=")), "AppId=?"))
        elif comm.startswith("wine") or comm.lower().endswith(".exe"):
            games.append(f"{comm} ({pid})")
    return games


def steam_pids():
    if "GAME_PERF_STEAM" in os.environ:
        return []
    return [pid for pid, comm, _ in procs() if comm == "steam"]


def heroic_pids():
    if "GAME_PERF_HEROIC" in os.environ:
        return []
    return [pid for pid, comm, args in procs() if comm.lower() == "heroic" or (args and args[0].endswith("/heroic"))]


def launch(cmd):
    if shutil.which("uwsm"):
        full = ["uwsm", "app", "-t", "service", "--", *cmd]
    else:
        full = ["systemd-run", "--user", "--collect", "--slice=app.slice", "--", *cmd]
    env = {k: v for k, v in os.environ.items() if k != "ELECTRON_RUN_AS_NODE"}
    subprocess.Popen(full, env=env, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                     stderr=subprocess.DEVNULL, start_new_session=True)


class Closed:
    def __init__(self, app):
        self.app = app
        self.pids = steam_pids if app == "steam" else heroic_pids

    def __enter__(self):
        if "GAME_PERF_STATE" not in os.environ:
            games = running_games()
            if games:
                die(f"a game or Wine program is running: {', '.join(sorted(set(games)))}. Wait for it to quit.", 3)
        self.was_open = bool(self.pids())
        if not self.was_open:
            return
        if self.app == "heroic":
            for pid in self.pids():
                try:
                    os.kill(pid, 15)
                except ProcessLookupError:
                    pass
        else:
            subprocess.run(["steam", "-shutdown"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=60)
        end = time.time() + 120
        while self.pids():
            if time.time() > end:
                die(f"{self.app} did not exit; nothing changed", 4)
            time.sleep(1)
        time.sleep(2)

    def __exit__(self, *exc):
        if self.was_open:
            launch(["steam", "-silent"] if self.app == "steam" else ["heroic"])
            print(f"{self.app} was restarted")


def quote(value):
    return value if re.fullmatch(r"[A-Za-z0-9_./:%+,@=-]+", value) else '"' + re.sub(r'(["\\$`])', r"\\\1", value) + '"'


def parse_opts(raw):
    raw = raw or "%command%"
    bare = re.sub(r"'[^']*'", "", raw)
    bare_unquoted = re.sub(r'"(?:[^"\\]|\\.)*"', "", bare)
    if re.search(r"[;&|<>`]", bare_unquoted) or re.search(r"[$`]", bare):
        die("launch options use shell syntax; edit them with set-raw")
    tokens = shlex.split(raw)
    if "%command%" not in tokens:
        tokens = ["%command%", *tokens]
    i = tokens.index("%command%")
    env, pre = {}, list(tokens[:i])
    while pre and ASSIGN.match(pre[0]):
        k, v = pre.pop(0).split("=", 1)
        env[k] = v
    return env, pre, tokens[i + 1:]


def build_opts(env, pre, post):
    parts = [f"{k}={quote(v)}" for k, v in env.items()]
    parts += [quote(p) for p in pre] + ["%command%"] + [quote(p) for p in post]
    return " ".join(parts)


def check_opts(raw):
    problems = []
    if raw.count("%command%") != 1:
        problems.append("must contain %command% exactly once")
    try:
        tokens = shlex.split(raw)
    except ValueError as e:
        return [f"quoting: {e}"]
    env = dict(t.split("=", 1) for t in tokens if ASSIGN.match(t))
    path = env.get(CACHE_PREFIX + "PATH")
    if path and not (os.path.isabs(path) and os.path.isdir(path) and os.access(path, os.W_OK)):
        problems.append(f"cache folder missing or not writable: {path}")
    ro = env.get(CACHE_PREFIX + "READ_ONLY_APP_NAME", "")
    if "," in ro:
        problems.append("read-only list must use ; not ,")
    for k, v in env.items():
        if k in ("LD_PRELOAD", "VK_INSTANCE_LAYERS"):
            problems.append(f"{k} injects code into the game")
    return problems


def libraries():
    f = STEAM / "steamapps/libraryfolders.vdf"
    dirs = [unescape(p) for p in re.findall(r'"path"\s+"((?:[^"\\]|\\.)*)"', f.read_text())] if f.exists() else []
    return [Path(d) for d in dirs if Path(d, "steamapps").is_dir()]


def installed():
    for lib in libraries():
        for acf in sorted(lib.glob("steamapps/appmanifest_*.acf")):
            t = acf.read_text(errors="replace")
            name = re.search(r'"name"\s+"([^"]*)"', t)[1]
            appid = acf.stem.split("_")[1]
            if re.match(r"(Proton|Steam Linux Runtime|Steamworks)", name):
                continue
            yield appid, name, lib


def cmd_list(_):
    cfg = read_vdf(localconfig())
    for appid, name, lib in installed():
        proton = "proton" if (lib / f"steamapps/compatdata/{appid}/pfx").exists() else "native"
        print(f"steam {appid}  {name}  [{proton}]\n    {cfg.get(opts_path(appid)) or '(no launch options)'}")
    for f in sorted(HEROIC.glob("GamesConfig/*.json")):
        for key, v in json.loads(f.read_text()).items():
            if isinstance(v, dict):
                env = {e["key"]: e["value"] for e in v.get("enviromentOptions", [])}
                print(f"heroic {key}  {Path(v.get('winePrefix', '')).name}\n    {env or '(no environment)'}")
    disabled = read_vdf(STEAM / "config/config.vdf").get(PRECACHE)
    print(f"steam shader pre-caching: {'off' if disabled == '1' else 'on'}")
    print(f"running games: {running_games() or 'none'}; steam {'open' if steam_pids() else 'closed'}")


def same(a, b):
    try:
        return shlex.split(a or "") == shlex.split(b or "")
    except ValueError:
        return a == b


def apply_steam(appid, new, note):
    problems = check_opts(new) if new else []
    if problems:
        die("; ".join(problems))
    file = localconfig()
    if same(read_vdf(file).get(opts_path(appid)), new) and not note.startswith("undo"):
        print("already set")
        return
    with Closed("steam"):
        old = read_vdf(file).get(opts_path(appid))
        edit_vdf(file, opts_path(appid), new or None)
        record("steam", appid, old, new or None, note)
    print(f"before: {old}\nafter:  {new or '(none)'}")


def cmd_set(a):
    file = localconfig()
    env, pre, post = parse_opts(read_vdf(file).get(opts_path(a.appid)))
    for item in a.env:
        k, _, v = item.partition("=")
        env[k] = v
    for k in a.unset:
        env.pop(k, None)
    if a.cache:
        root = Path(a.cache_dir).expanduser() / f"nvidia-{a.cache}"
        root.mkdir(parents=True, exist_ok=True)
        env.update({
            CACHE_PREFIX + "PATH": str(root),
            CACHE_PREFIX + "APP_NAME": a.cache,
            CACHE_PREFIX + "READ_ONLY_APP_NAME": ";".join(f"{a.cache}{i}" for i in range(8)),
            CACHE_PREFIX + "FORMAT_COMPATIBILITY": "0",
            CACHE_PREFIX + "SIZE": "17179869184",
            CACHE_PREFIX + "SKIP_CLEANUP": "1",
            "DISABLE_VK_LAYER_VALVE_steam_fossilize_1": "1",
        })
    for w in a.wrap:
        if w not in pre:
            pre.append(w)
    pre = [p for p in pre if p not in a.unwrap]
    apply_steam(a.appid, build_opts(env, pre, post), a.note)


def cmd_set_raw(a):
    apply_steam(a.appid, a.options, a.note)


def cmd_heroic(a):
    file = HEROIC / f"GamesConfig/{a.key}.json"
    if not file.exists():
        die(f"no Heroic config {file}")
    with Closed("heroic"):
        data = json.loads(file.read_text())
        old = data[a.key].get("enviromentOptions", [])
        env = {e["key"]: e["value"] for e in old}
        for item in a.env:
            k, _, v = item.partition("=")
            env[k] = v
        for k in a.unset:
            env.pop(k, None)
        new = [{"key": k, "value": v} for k, v in env.items()]
        data[a.key]["enviromentOptions"] = new
        write_atomic(file, json.dumps(data, indent=2, ensure_ascii=False))
        record("heroic", a.key, old, new, a.note)
    print(f"before: {old}\nafter:  {new}")


def cmd_precache(a):
    file, want = STEAM / "config/config.vdf", "1" if a.state == "off" else "0"
    if read_vdf(file).get(PRECACHE) == want:
        print("already set")
        return
    with Closed("steam"):
        old = read_vdf(file).get(PRECACHE)
        edit_vdf(file, PRECACHE, want)
        record("precache", "steam", old, want, a.note)
    print(f"shader pre-caching {a.state}")


def cmd_history(_):
    for i, c in enumerate(changes()):
        print(f"[{i}] {c['time']} {c['kind']} {c['target']}: {c['note']}\n    old {c['old']}\n    new {c['new']}")


def cmd_undo(a):
    log = changes()
    if not log:
        die("no recorded changes")
    if not 0 <= a.index < len(log):
        die("no such change")
    c = log[a.index]
    note = f"undo [{a.index}]"
    if c["kind"] == "steam":
        current = read_vdf(localconfig()).get(opts_path(c["target"]))
        if current != c["new"] and not a.force:
            die("the options changed since; pass --force to overwrite them")
        apply_steam(c["target"], c["old"], note)
    elif c["kind"] == "precache":
        cmd_precache(argparse.Namespace(state="off" if c["old"] == "1" else "on", note=note))
    else:
        file = HEROIC / f"GamesConfig/{c['target']}.json"
        with Closed("heroic"):
            data = json.loads(file.read_text())
            now = data[c["target"]].get("enviromentOptions", [])
            if now != c["new"] and not a.force:
                die("the environment changed since; pass --force to overwrite it")
            data[c["target"]]["enviromentOptions"] = c["old"]
            write_atomic(file, json.dumps(data, indent=2, ensure_ascii=False))
            record("heroic", c["target"], now, c["old"], note)


def main():
    p = argparse.ArgumentParser()
    s = p.add_subparsers(required=True)
    s.add_parser("list").set_defaults(f=cmd_list)
    c = s.add_parser("set")
    c.add_argument("appid")
    c.add_argument("--env", action="append", default=[], metavar="K=V")
    c.add_argument("--unset", action="append", default=[], metavar="K")
    c.add_argument("--wrap", action="append", default=[])
    c.add_argument("--unwrap", action="append", default=[])
    c.add_argument("--cache", metavar="NAME")
    c.add_argument("--cache-dir", default="~/.cache")
    c.add_argument("--note", required=True)
    c.set_defaults(f=cmd_set)
    c = s.add_parser("set-raw")
    c.add_argument("appid")
    c.add_argument("options")
    c.add_argument("--note", required=True)
    c.set_defaults(f=cmd_set_raw)
    c = s.add_parser("heroic")
    c.add_argument("key")
    c.add_argument("--env", action="append", default=[], metavar="K=V")
    c.add_argument("--unset", action="append", default=[], metavar="K")
    c.add_argument("--note", required=True)
    c.set_defaults(f=cmd_heroic)
    c = s.add_parser("precache")
    c.add_argument("state", choices=["on", "off"])
    c.add_argument("--note", required=True)
    c.set_defaults(f=cmd_precache)
    s.add_parser("history").set_defaults(f=cmd_history)
    c = s.add_parser("undo")
    c.add_argument("index", type=int)
    c.add_argument("--force", action="store_true")
    c.set_defaults(f=cmd_undo)
    a = p.parse_args()
    a.f(a)


if __name__ == "__main__":
    main()
