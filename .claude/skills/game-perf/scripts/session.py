#!/usr/bin/env python3
import argparse
import csv
import glob
import json
import os
import re
import statistics
import subprocess
import sys
import time
from pathlib import Path

HOME = Path.home()
STATE = Path(os.environ.get("GAME_PERF_STATE", HOME / ".local/state/game-perf"))
INTEREST = re.compile(r"^(DXVK|VKD3D|PROTON|__GL|DISABLE_VK|MANGOHUD|SteamAppId|VK_)")
COMPILER = re.compile(r"^(dxvk-sh|vkd3d|\[vk|fossilize)")
HELPERS = re.compile(r"^(steam|reaper|pv-|srt-|python3?|explorer|services|winedevice|plugplay|svchost|rpcss|xalia|tabtip|wineserver|CrashMailer|mangohud|sh$|bash)", re.I)
TICK = os.sysconf("SC_CLK_TCK")


def read(path):
    try:
        return Path(path).read_text(errors="replace")
    except OSError:
        return ""


def environ(pid):
    try:
        raw = Path(f"/proc/{pid}/environ").read_bytes()
    except OSError:
        return {}
    return dict(p.split("=", 1) for p in raw.decode(errors="replace").split("\0") if "=" in p)


def status(pid):
    out = {}
    for line in read(f"/proc/{pid}/status").splitlines():
        k, _, v = line.partition(":")
        if v.strip().endswith("kB"):
            out[k] = int(v.split()[0]) // 1024
    return out


def find(appid, proc):
    best = None
    for d in glob.glob("/proc/[0-9]*"):
        pid = int(d[6:])
        try:
            if os.stat(d).st_uid != os.getuid():
                continue
        except OSError:
            continue
        comm = read(f"{d}/comm").strip()
        if proc:
            if comm != proc[:15]:
                continue
        elif HELPERS.match(comm) or environ(pid).get("SteamAppId") != str(appid):
            continue
        rss = status(pid).get("VmRSS", 0)
        if rss and (best is None or rss > best[1]):
            best = (pid, rss)
    return best and best[0]


def age(pid):
    stat = read(f"/proc/{pid}/stat").rpartition(") ")[2].split()
    up = float(read("/proc/uptime").split()[0])
    return up - int(stat[19]) / TICK if len(stat) > 19 else None


def compiler_ticks(pid):
    total = 0
    for task in glob.glob(f"/proc/{pid}/task/*"):
        if COMPILER.match(read(f"{task}/comm")):
            f = read(f"{task}/stat").rpartition(") ")[2].split()
            total += int(f[11]) + int(f[12]) if len(f) > 12 else 0
    return total


def cache_fds(pid):
    out = []
    for fd in glob.glob(f"/proc/{pid}/fd/*"):
        try:
            t = os.readlink(fd)
        except OSError:
            continue
        if "GLCache" in t and t.endswith(".bin"):
            out.append(t)
    return out


def cache_mb(root):
    return sum(os.path.getsize(f) for f in glob.glob(f"{root}/GLCache/*/*/*.bin")) / 1e6


def meminfo(key):
    m = re.search(rf"{key}:\s+(\d+)", read("/proc/meminfo"))
    return int(m[1]) // 1024 if m else 0


def swapins():
    m = re.search(r"^pswpin (\d+)", read("/proc/vmstat"), re.M)
    z = re.search(r"^zswpin (\d+)", read("/proc/vmstat"), re.M)
    return (int(m[1]) if m else 0) + (int(z[1]) if z else 0)


def cmd_watch(a):
    out = STATE / "runs" / time.strftime("%Y%m%d-%H%M%S")
    out.mkdir(parents=True)
    (STATE / "frames").mkdir(exist_ok=True)
    deadline = time.time() + a.timeout
    print(f"run {out}", flush=True)
    while True:
        pid = find(a.appid, a.proc)
        if pid:
            time.sleep(15)
            pid = find(a.appid, a.proc)
            if pid:
                break
        if time.time() > deadline:
            print("the game was never started")
            sys.exit(5)
        time.sleep(3)
    env = environ(pid)
    root = env.get("__GL_SHADER_DISK_CACHE_PATH")
    meta = dict(label=a.label, appid=a.appid, pid=pid, comm=read(f"/proc/{pid}/comm").strip(),
                started=time.strftime("%F %T"), env={k: v for k, v in env.items() if INTEREST.match(k)},
                driver=re.sub(r"\s+", " ", read("/proc/driver/nvidia/version").split("\n")[0]), kernel=os.uname().release)
    meta["warnings"] = [f"{w} is not set in the game" for w in a.expect if w.partition("=")[0] not in env]
    for w in a.expect:
        k, eq, v = w.partition("=")
        if eq and k in env and env[k] != v:
            meta["warnings"].append(f"{k} is {env[k]!r}, expected {v!r}")
    if root and not os.path.isdir(f"/proc/{pid}/root{root}"):
        meta["warnings"].append(f"cache folder {root} does not exist inside the game")
    ticks, last = compiler_ticks(pid), time.time()
    with open(out / "samples.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow("wall t rss anon swap avail cache compiler_cores swapin psi_ms".split())
        while True:
            t, s = age(pid), status(pid)
            if t is None or not s.get("VmRSS"):
                break
            now, cur = time.time(), compiler_ticks(pid)
            psi = re.search(r"full.*total=(\d+)", read("/proc/pressure/memory"))
            w.writerow([round(now, 2), round(t, 1), s["VmRSS"], s.get("RssAnon", 0), s.get("VmSwap", 0),
                        meminfo("MemAvailable"), round(cache_mb(root or HOME / ".cache/nvidia"), 1),
                        round(max(0, cur - ticks) / TICK / max(now - last, 0.1), 2), swapins(),
                        int(psi[1]) // 1000 if psi else 0])
            f.flush()
            ticks, last = cur, now
            if "cache_files" not in meta and t > 45:
                meta["cache_files"] = cache_fds(pid)
                if root and not any(c.startswith(root) for c in meta["cache_files"]):
                    meta["warnings"].append("the game has no file open in its cache folder; nothing is being saved")
                (out / "meta.json").write_text(json.dumps(meta, indent=1))
                if meta["warnings"] and not a.keep_going:
                    print("STOPPED EARLY, tell the user to quit: " + "; ".join(meta["warnings"]))
                    sys.exit(4)
            if time.time() > deadline:
                meta["warnings"].append("the recorder timed out before the game quit")
                break
            time.sleep(2)
    meta["ended"] = time.strftime("%F %T")
    (out / "meta.json").write_text(json.dumps(meta, indent=1))
    report(out)


def pct(values, q):
    values = sorted(values)
    return values[min(len(values) - 1, int(len(values) * q))]


def load_frames(out, meta):
    start = time.mktime(time.strptime(meta["started"], "%Y-%m-%d %H:%M:%S")) - 180
    files = list((STATE / "frames").glob("*.csv"))
    files = [f for f in files if not f.name.endswith("_summary.csv") and f.stat().st_mtime >= start]
    if "ended" in meta:
        end = time.mktime(time.strptime(meta["ended"], "%Y-%m-%d %H:%M:%S")) + 60
        files = [f for f in files if f.stat().st_mtime <= end]
    if not files:
        return None
    f = max(files, key=lambda p: p.stat().st_size)
    lines = f.read_text(errors="replace").splitlines()
    head = next((i for i, l in enumerate(lines) if l.startswith("fps,frametime")), None)
    if head is None:
        return None
    cols = lines[head].split(",")
    ft, el = cols.index("frametime"), cols.index("elapsed")
    rows = []
    for line in lines[head + 1:]:
        p = line.split(",")
        try:
            rows.append((int(p[el]) / 1e9, float(p[ft])))
        except (ValueError, IndexError):
            continue
    m = re.search(r"(\d{4}-\d\d-\d\d_\d\d-\d\d-\d\d)", f.name)
    wall0 = time.mktime(time.strptime(m[1], "%Y-%m-%d_%H-%M-%S")) if m else None
    return f, wall0, rows


def report(out):
    out = Path(out)
    meta = json.loads((out / "meta.json").read_text())
    rows = [{k: float(v) for k, v in r.items()} for r in csv.DictReader(open(out / "samples.csv"))]
    print(f"run {out.name}: {meta['label']} ({meta['comm']})")
    for w in meta["warnings"]:
        print(f"WARNING {w}")
    if not rows:
        print("no samples")
        return
    last = rows[-1]["t"]
    tail = [r for r in rows if r["t"] > max(120, last - 180)] or rows
    print(f"length {last / 60:.1f} min")
    print(f"RAM MiB: peak {max(r['rss'] for r in rows):.0f}, settled {statistics.median(r['rss'] for r in tail):.0f}, "
          f"anon peak {max(r['anon'] for r in rows):.0f}; swap peak {max(r['swap'] for r in rows):.0f}; "
          f"lowest available {min(r['avail'] for r in rows):.0f}")
    if len(tail) > 10 and tail[-1]["t"] > tail[0]["t"]:
        print(f"RAM growth at the end: {(tail[-1]['rss'] - tail[0]['rss']) / (tail[-1]['t'] - tail[0]['t']) * 60:.0f} MiB/min")
    print(f"cache MB: {rows[0]['cache']:.0f} -> {rows[-1]['cache']:.0f} (+{rows[-1]['cache'] - rows[0]['cache']:.0f}); files {meta.get('cache_files')}")
    for lo, hi in ((0, 120), (120, 300), (300, 1e9)):
        part = [r for r in rows if lo <= r["t"] < hi]
        if part:
            print(f"compiler threads {lo}s-{'end' if hi == 1e9 else f'{hi}s'}: mean {statistics.mean(r['compiler_cores'] for r in part):.2f} cores, max {max(r['compiler_cores'] for r in part):.1f}")
    frames = load_frames(out, meta)
    if not frames:
        print("frames: no MangoHud log")
        return
    path, wall0, data = frames
    if not data:
        print("frames: the MangoHud log is empty")
        return
    wait = rows[0]["wall"] - rows[0]["t"]
    skip = max(0, 180 - (wall0 - wait)) if wall0 else 180
    steady = [(e, v) for e, v in data if e > skip]
    label = "frames after 3 min" if steady else "all frames, run under 3 min"
    steady = steady or data
    med = statistics.median(v for _, v in steady)
    spikes = [(e, v) for e, v in steady if v > max(2.5 * med, med + 8)]
    groups = []
    for e, v in spikes:
        if groups and e - groups[-1][1] < 2:
            groups[-1][1], groups[-1][2], groups[-1][3] = e, max(groups[-1][2], v), groups[-1][3] + 1
        else:
            groups.append([e, e, v, 1])
    minutes = (steady[-1][0] - steady[0][0]) / 60 or 1
    print(f"{label}: {1000 / statistics.mean(v for _, v in steady):.0f} fps avg, "
          f"p99 {pct([v for _, v in steady], .99):.1f} ms, p99.9 {pct([v for _, v in steady], .999):.1f} ms, "
          f"max {max(v for _, v in steady):.0f} ms; {len(groups)} hitches ({len(groups) / minutes:.1f}/min)")
    print(f"frame log {path}")
    causes = {"shader compiling": 0, "swap-in": 0, "neither": 0}
    worst = sorted(groups, key=lambda g: -g[2])
    for g in worst:
        at = (wall0 or wait) + g[0]
        near = [(x, y) for x, y in zip(rows, rows[1:]) if x["wall"] - 2 <= at <= y["wall"] + 2]
        compiling = any(y["cache"] - x["cache"] > 0.2 for x, y in near)
        swapping = any(y["swapin"] - x["swapin"] > 500 for x, y in near)
        cause = "shader compiling" if compiling else "swap-in" if swapping else "neither"
        causes[cause] += 1
        g.append(cause)
        g.append(max((y["compiler_cores"] for _, y in near), default=0))
    print(f"hitches coinciding with: {causes}")
    for g in worst[:10]:
        print(f"  {time.strftime('%T', time.localtime((wall0 or wait) + g[0]))}  {g[2]:.0f} ms, {g[3]} frames, {g[4]}, compiler {g[5]:.1f} cores")


def cmd_history(a):
    appid = str(a.appid)
    env = {}
    for f in sorted(glob.glob(str(HOME / ".local/share/Steam/logs/gameprocess_log*.txt"))):
        for line in open(f, errors="replace"):
            m = re.match(rf'\[(.*?)\] AppID {appid} adding PID (\d+) as a tracked process "(.*)', line)
            if m:
                proton = re.search(r"common/([^/']*Proton[^/']*)", m[3])
                env[int(m[2])] = (m[1], m[3].split(str(HOME))[0].strip()[:300], proton[1] if proton else "native")
    seen = set()
    for cmd in (["journalctl", "--user"], ["journalctl"]):
        log = subprocess.run([*cmd, "--no-pager", "-o", "short-iso", "--grep", f"app-steam-app{appid}-.*Consumed"],
                             capture_output=True, text=True).stdout
        for line in log.splitlines():
            m = re.search(rf"^(\S+) .*app-steam-app{appid}-(\d+)\.scope: Consumed (.*)", line)
            if m and m[0] not in seen:
                seen.add(m[0])
                near = [v for k, v in env.items() if abs(k - int(m[2])) <= 8]
                print(m[1][:19], m[3])
                if near:
                    print("    ", near[-1][2], "|", near[-1][1])


def main():
    p = argparse.ArgumentParser()
    s = p.add_subparsers(required=True)
    c = s.add_parser("watch")
    c.add_argument("--appid")
    c.add_argument("--proc")
    c.add_argument("--label", required=True)
    c.add_argument("--expect", action="append", default=[], metavar="K or K=V")
    c.add_argument("--timeout", type=int, default=7000)
    c.add_argument("--keep-going", action="store_true")
    c.set_defaults(f=cmd_watch)
    c = s.add_parser("report")
    c.add_argument("run", nargs="+")
    c.set_defaults(f=lambda a: [report(STATE / "runs" / r if "/" not in r else r) for r in a.run])
    c = s.add_parser("history")
    c.add_argument("appid")
    c.set_defaults(f=cmd_history)
    a = p.parse_args()
    if a.f is cmd_watch and not (a.appid or a.proc):
        p.error("give --appid or --proc")
    a.f(a)


if __name__ == "__main__":
    main()
