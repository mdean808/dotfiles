#!/usr/bin/env python3
import json
import math
import random
import subprocess
import sys
import urllib.request
from pathlib import Path

from PIL import Image, ImageDraw

SIZE = (1920, 1080)
SUPERSAMPLE = 2
SEED = 7
CREDENTIALS = Path.home() / ".claude/.credentials.json"
CACHE = Path.home() / ".cache/usage-wallpaper"
STATE = CACHE / "state.json"
DMS_SESSION = Path.home() / ".local/state/dms/session.json"
USAGE_URL = "https://api.anthropic.com/api/oauth/usage"

KEYFRAMES = [
    (0, ["#03120a", "#145c38", "#3fae6e", "#d4f7dc"]),
    (40, ["#0f1204", "#4d6a12", "#b9b22a", "#f7f0b8"]),
    (65, ["#170a02", "#7a3a0a", "#e0801c", "#ffe0a8"]),
    (85, ["#140303", "#6e1010", "#d23a26", "#ffb09a"]),
    (100, ["#000000", "#080101", "#240606", "#4a1010"]),
]


def hex_rgb(h):
    return [int(h[i : i + 2], 16) / 255 for i in (1, 3, 5)]


def to_linear(c):
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def to_srgb(c):
    c = min(max(c, 0.0), 1.0)
    return 12.92 * c if c <= 0.0031308 else 1.055 * c ** (1 / 2.4) - 0.055


def rgb_to_oklab(rgb):
    r, g, b = (to_linear(c) for c in rgb)
    l = (0.4122214708 * r + 0.5363325363 * g + 0.0514459929 * b) ** (1 / 3)
    m = (0.2119034982 * r + 0.6806995451 * g + 0.1073969566 * b) ** (1 / 3)
    s = (0.0883024619 * r + 0.2817188376 * g + 0.6299787005 * b) ** (1 / 3)
    return [
        0.2104542553 * l + 0.7936177850 * m - 0.0040720468 * s,
        1.9779984951 * l - 2.4285922050 * m + 0.4505937099 * s,
        0.0259040371 * l + 0.7827717662 * m - 0.8086757660 * s,
    ]


def oklab_to_rgb(lab):
    L, a, b = lab
    l = (L + 0.3963377774 * a + 0.2158037573 * b) ** 3
    m = (L - 0.1055613458 * a - 0.0638541728 * b) ** 3
    s = (L - 0.0894841775 * a - 1.2914855480 * b) ** 3
    return [
        to_srgb(4.0767416621 * l - 3.3077085255 * m + 0.2309667613 * s),
        to_srgb(-1.2684380046 * l + 2.6097574011 * m - 0.3413193965 * s),
        to_srgb(-0.0041960863 * l - 0.7034186493 * m + 1.7076768663 * s),
    ]


def lerp(a, b, t):
    return [x + (y - x) * t for x, y in zip(a, b)]


def stops_for(used):
    used = min(max(used, 0), 100)
    for (p0, s0), (p1, s1) in zip(KEYFRAMES, KEYFRAMES[1:]):
        if used <= p1:
            t = (used - p0) / (p1 - p0)
            return [lerp(rgb_to_oklab(hex_rgb(a)), rgb_to_oklab(hex_rgb(b)), t) for a, b in zip(s0, s1)]
    raise ValueError(used)


def palette(used, n):
    stops = stops_for(used)
    k = len(stops) - 1
    colors = []
    for i in range(n):
        x = i / (n - 1) * k
        j = min(int(x), k - 1)
        colors.append(tuple(round(c * 255) for c in oklab_to_rgb(lerp(stops[j], stops[j + 1], x - j))))
    return colors


def render_blobs(used):
    w, h = SIZE[0] * SUPERSAMPLE, SIZE[1] * SUPERSAMPLE
    pal = palette(used, 10)
    rng = random.Random(SEED)
    img = Image.new("RGB", (w, h), pal[1])
    draw = ImageDraw.Draw(img)
    specs = sorted(
        ((rng.uniform(-0.05, 1.05) * w, rng.uniform(-0.05, 1.05) * h, rng.uniform(0.15, 0.6) * h) for _ in range(9)),
        key=lambda s: -s[2],
    )
    for i, (cx, cy, r) in enumerate(specs):
        harmonics = [(rng.uniform(0.05, 0.15), rng.uniform(0, 6), k) for k in (2, 3)]
        points = []
        for degrees in range(0, 360, 3):
            th = math.radians(degrees)
            rr = r * (1 + sum(amp * math.sin(k * th + phase) for amp, phase, k in harmonics))
            points.append((cx + rr * math.cos(th), cy + rr * math.sin(th)))
        draw.polygon(points, fill=pal[2 + i % (len(pal) - 2)])
    return img.resize(SIZE, Image.LANCZOS)


def fetch_five_hour_used():
    token = json.loads(CREDENTIALS.read_text())["claudeAiOauth"]["accessToken"]
    request = urllib.request.Request(
        USAGE_URL,
        headers={
            "Authorization": f"Bearer {token}",
            "anthropic-beta": "oauth-2025-04-20",
            "User-Agent": "usage-wallpaper",
        },
    )
    with urllib.request.urlopen(request, timeout=15) as response:
        five_hour = json.load(response).get("five_hour") or {}
    return float(five_hour.get("utilization_precise", five_hour.get("utilization")) or 0)


def last_level():
    try:
        return json.loads(STATE.read_text())["level"]
    except (FileNotFoundError, KeyError, json.JSONDecodeError):
        return None


def call_wallpaper_ipc(*args):
    result = subprocess.run(
        ["dms", "ipc", "call", "wallpaper", *args],
        check=True,
        capture_output=True,
        text=True,
    )
    if result.stdout.startswith("ERROR"):
        raise RuntimeError(result.stdout.strip())


def set_wallpaper(path):
    try:
        session = json.loads(DMS_SESSION.read_text())
    except (FileNotFoundError, json.JSONDecodeError):
        session = {}
    if session.get("perMonitorWallpaper"):
        for screen in session.get("monitorWallpapers", {}):
            call_wallpaper_ipc("setFor", screen, str(path))
    else:
        call_wallpaper_ipc("set", str(path))


def apply(level):
    CACHE.mkdir(parents=True, exist_ok=True)
    path = CACHE / f"blobs-{level:03d}.png"
    render_blobs(level).save(path)
    set_wallpaper(path)
    for old in CACHE.glob("blobs-*.png"):
        if old != path:
            old.unlink()
    STATE.write_text(json.dumps({"level": level}))


def main():
    if len(sys.argv) > 1:
        level = round(float(sys.argv[1]))
    else:
        level = round(fetch_five_hour_used())
    if level != last_level() or len(sys.argv) > 1:
        apply(level)


if __name__ == "__main__":
    main()
