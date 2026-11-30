#!/usr/bin/env python3
import json
import os
import shutil
import struct
import subprocess
import tempfile
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
P = "__GL_SHADER_DISK_CACHE_"
BIG = {P + "SIZE": "17179869184", P + "SKIP_CLEANUP": "1"}


def build(work):
    include = Path("/usr/include/vulkan")
    flags = []
    if not include.exists():
        subprocess.run(["git", "clone", "-q", "--depth", "1", "https://github.com/KhronosGroup/Vulkan-Headers", work / "vkh"], check=True)
        flags = [f"-I{work / 'vkh/include'}"]
    subprocess.run(["glslangValidator", "-V", HERE / "shader.frag", "-o", work / "s.spv"], check=True, stdout=subprocess.DEVNULL)
    subprocess.run(["gcc", "-w", "-O1", *flags, HERE / "probe.c", "-o", work / "probe", "-l:libvulkan.so.1", "-lpthread"], check=True)


class Lab:
    def __init__(self, work):
        self.work, self.n = work, 0

    def dir(self):
        self.n += 1
        d = self.work / f"c{self.n}"
        d.mkdir()
        return d

    def cmd(self, n=40, threads=4, base=1, release=0, hold=0, exe="probe"):
        return [str(self.work / exe), str(n), str(threads), str(base), str(self.work / "s.spv"), str(release), str(hold)]

    def env(self, home=None, **extra):
        e = {k: v for k, v in os.environ.items() if not k.startswith(P) and k != "XDG_CACHE_HOME"}
        if home:
            (home / ".cache").mkdir(exist_ok=True)
            e["HOME"] = str(home)
        e.update(extra)
        return e

    def run(self, env, **kw):
        return json.loads(subprocess.run(self.cmd(**kw), env=env, check=True, capture_output=True, text=True).stdout)


def files(root):
    out = {}
    for toc in sorted(Path(root).rglob("*.toc")):
        d = toc.read_bytes()
        v = struct.unpack_from("<I", d, 4)[0] >> 16
        out[toc.stem] = (v, (len(d) - 32) // (24 if v == 3 else 32))
    return out


def private(d, compat=True, name="game", ro=False):
    e = {P + "PATH": str(d), P + "APP_NAME": name, **BIG}
    if compat:
        e[P + "FORMAT_COMPATIBILITY"] = "0"
    if ro:
        e[P + "READ_ONLY_APP_NAME"] = ";".join(f"{name}{i}" for i in range(8))
    return e


def overflow(lab, compat):
    d = lab.dir()
    lab.run(lab.env(**private(d, compat, "src")))
    toc = next(Path(d).rglob("src0.toc"))
    data, blob = toc.read_bytes(), toc.with_suffix(".bin").read_bytes()
    v = struct.unpack_from("<I", data, 4)[0] >> 16
    step, fmt = (24, "<II") if v == 3 else (32, "<QQ")
    items = [(data[o:o + 16], *struct.unpack_from(fmt, data, o + 16)) for o in range(32, len(data) - step + 1, step)]
    d2 = lab.dir()
    folder = d2 / toc.parent.relative_to(d)
    folder.mkdir(parents=True)
    with open(folder / "merged.bin", "wb") as b, open(folder / "merged.toc", "wb") as t:
        b.write(blob[:32])
        t.write(data[:32])
        pos = 32
        for i, (key, off, size) in enumerate(items):
            if i == len(items) // 2:
                pos = (1 << 32) + 4096
            b.seek(pos)
            b.write(blob[off:off + 32 + size])
            t.write(key + struct.pack(fmt, pos & 0xFFFFFFFF if v == 3 else pos, size))
            pos += 32 + size
    e = private(d2, compat, "game")
    e[P + "READ_ONLY_APP_NAME"] = "merged"
    lab.run(lab.env(**e))
    return f"v{v}: {files(d2).get('game0', (0, 0))[1]} of {len(items)} recompiled"


def slots(lab, ro):
    d = lab.dir()
    e = lab.env(**private(d, ro=ro))
    holders = []
    for i in range(2):
        holders.append(subprocess.Popen(lab.cmd(n=1, threads=1, base=9000 + i, hold=20), env=e, stdout=subprocess.PIPE))
        holders[-1].stdout.readline()
    lab.run(e)
    for h in holders:
        h.kill()
        h.wait()
    before = sum(v[1] for v in files(d).values())
    lab.run(e)
    return sum(v[1] for v in files(d).values()) - before


def main():
    work = Path(tempfile.mkdtemp(prefix="game-perf-probe-", dir=Path.home() / ".cache"))
    r = {}
    try:
        build(work)
        lab = Lab(work)
        driver = Path("/proc/driver/nvidia/version")
        r["driver"] = driver.read_text().split("\n")[0] if driver.exists() else "none"
        d = lab.dir()
        lab.run(lab.env(home=d, **BIG))
        r["default location format"] = files(d)
        d = lab.dir()
        lab.run(lab.env(**private(d, False)))
        r["PATH set, no compat"] = files(d)
        d = lab.dir()
        lab.run(lab.env(**private(d, True)))
        r["PATH set, compat=0"] = files(d)
        missing = work / "missing"
        lab.run(lab.env(**private(missing)))
        r["missing folder saves anything"] = bool(files(missing)) if missing.exists() else False
        r["half past 4 GiB, no compat"] = overflow(lab, False)
        r["half past 4 GiB, compat=0"] = overflow(lab, True)
        r["recompiled when slot changes, no read-only list"] = slots(lab, False)
        r["recompiled when slot changes, read-only list"] = slots(lab, True)
        d = lab.dir()
        shutil.copy(work / "probe", work / "wine64-preloader")
        for base in (1, 500):
            subprocess.run(lab.cmd(exe="wine64-preloader", base=base), env=lab.env(home=d, **BIG), stdout=subprocess.DEVNULL, check=True)
        r["two Wine programs share files"] = files(d)
        for name, release in (("keep all", 0), ("free at once", 1)):
            d = lab.dir()
            e = lab.env(**private(d))
            r[f"{name}, cold"] = lab.run(e, n=1500, threads=os.cpu_count(), release=release)
            time.sleep(0.5)
            r[f"{name}, warm"] = lab.run(e, n=1500, threads=os.cpu_count(), release=release)
    finally:
        shutil.rmtree(work, ignore_errors=True)
    for k, v in r.items():
        print(f"{k}: {v}")


if __name__ == "__main__":
    main()
