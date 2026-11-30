#!/usr/bin/env python3
import glob
import os
import re
import struct
from pathlib import Path

HOME = Path.home()


def steam_libraries():
    f = HOME / ".local/share/Steam/steamapps/libraryfolders.vdf"
    return re.findall(r'"path"\s+"([^"]+)"', f.read_text()) if f.exists() else []


def entries(toc):
    data = Path(toc).read_bytes()
    if len(data) < 32 or data[:4] != b"CDVN":
        return None, []
    version = struct.unpack_from("<I", data, 4)[0] >> 16
    step, fmt = (24, "<II") if version == 3 else (32, "<QQ")
    return version, [(data[o:o + 16], *struct.unpack_from(fmt, data, o + 16)) for o in range(32, len(data) - step + 1, step)]


def audit(toc):
    version, items = entries(toc)
    if not items:
        return None
    path = toc[:-3] + "bin"
    size, bad = os.path.getsize(path), 0
    with open(path, "rb") as f:
        for key, offset, _ in items:
            f.seek(offset)
            bad += f.read(20)[4:20] != key
    return version, size, len(items), bad


def main():
    roots = [f"{d}/steamapps/shadercache/{a}/nvidiav1" for d in steam_libraries() for a in ("*",)]
    roots += [str(HOME / ".cache/nvidia"), str(HOME / ".nv")]
    roots += [str(HOME / ".cache/nvidia-*")] + [f"{os.path.dirname(os.path.dirname(d))}/*/.cache/nvidia-*" for d in steam_libraries()]
    roots += [str(p) for d in steam_libraries() for p in Path(d).parent.glob(".cache/nvidia-*")]
    tocs = sorted({t for r in roots for t in glob.glob(f"{r}/GLCache/*/*/*.toc")})
    holders = {}
    for fd in glob.glob("/proc/[0-9]*/fd/*"):
        try:
            target = os.readlink(fd)
        except OSError:
            continue
        if target.endswith(".bin") and "GLCache" in target:
            pid = fd.split("/")[2]
            holders.setdefault(target, []).append(f"{Path('/proc', pid, 'comm').read_text().strip()}({pid})")
    for toc in tocs:
        result = audit(toc)
        if not result or result[1] < 1_000_000:
            continue
        version, size, count, bad = result
        state = f"BROKEN {bad}/{count} unreadable" if bad else "ok"
        if not bad and version == 3 and size > 3.5 * 2**30:
            state = "ok, near the v3 4 GiB limit"
        held = f"  open in {', '.join(holders[toc[:-3] + 'bin'])}" if toc[:-3] + "bin" in holders else ""
        print(f"v{version} {size / 1e9:6.2f} GB {count:7d} entries  {state}{held}\n    {toc[:-3]}bin")
    for d in steam_libraries():
        for app in sorted(glob.glob(f"{d}/steamapps/shadercache/*")):
            total = sum(os.path.getsize(os.path.join(r, f)) for r, _, fs in os.walk(app) for f in fs)
            if total > 1e9:
                print(f"steam shadercache {os.path.basename(app)}: {total / 1e9:.1f} GB")
    log = HOME / ".local/share/Steam/logs"
    n = sum(Path(f).read_text(errors="replace").count("Mismatching key!") for f in glob.glob(f"{log}/shader_log*.txt"))
    print(f"Steam shader log 'Mismatching key!' lines: {n}")


if __name__ == "__main__":
    main()
