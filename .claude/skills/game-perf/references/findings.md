# Findings

Measured 2026-11-29 on an RTX 3070, NVIDIA 620.73.04 (open modules), Arch,
Hyprland, Ryzen 5800X, 32 GB RAM, Proton Experimental 20261123b with DXVK
3.1.1-240. `probe/probe.py` re-measures everything marked [probe].

## NVIDIA shader cache

- Index format v3 stores 32-bit offsets. Entries past 4 GiB can't be read and
  are recompiled. Format v4 uses 64-bit offsets. [probe]
- The default location uses v4. Setting `__GL_SHADER_DISK_CACHE_PATH` switches
  the driver to v3, unless `__GL_SHADER_DISK_CACHE_FORMAT_COMPATIBILITY=0` is
  also set. That variable is undocumented. [probe]
- A cache folder that doesn't exist saves nothing, with no error. [probe]
- Files are numbered per running process, `<name>0`, `<name>1` and so on. Wine
  helpers (`explorer.exe`, `xalia.exe`) take numbers too and start in the same
  second as the game, so its number can change. A process doesn't read its
  siblings' files unless they're in `READ_ONLY_APP_NAME`, separated by `;`
  with exact names. [probe]
- Every Proton game is `wine64-preloader` to the driver, so unnamed games
  share files in the default location. Native games each get their own.
  [probe]
- Without `SKIP_CLEANUP`, the size limit is shared by the whole folder. A
  program started without the variables can delete another game's cache.
- Compiled bytes differ on every run, so two entries with one key and
  different bytes don't prove a mismatch. Header bytes 20-28 are a checksum.
- `gamectl.py set --cache` applies all of this.

## Steam

- Steam merges NVIDIA caches into one v3 file. Past 4 GiB it corrupts it and
  drops the broken entries at the next merge, logging `Mismatching key!`.
  Open when measured: ValveSoftware/steam-for-linux#13622. A Valve developer
  confirmed it is Steam's to fix. If it's fixed, private caches may no longer
  be needed.
- About 65,000 entries at valid offsets were recompiled too. Cause unknown.
- With pre-caching on, Steam also recorded about 1.4 GB per Overwatch session.
- `user_settings.py` in a Proton folder sets variables for all its games, but
  a new Proton doesn't have the file. Launch options don't depend on Proton.

## Memory

- DXVK on NVIDIA keeps every pipeline library in RAM. It's real data: glibc
  arena limits don't shrink it and jemalloc used more. [probe]
- `dxvk.trackPipelineLifetime = True` frees libraries at once and reloads them
  from the disk cache. Reloading takes about 0.2 ms from a warm cache and
  20 ms without one, so it stutters if the cache is broken. Fix the cache
  before judging it. [probe]
- `dxvk.enableGraphicsPipelineLibrary = False` also lowers RAM, but compiles
  during gameplay.
- DXVK's attempt at pipeline binaries was closed because it used too much
  memory on NVIDIA (doitsujin/dxvk#5772).
- DX12 was reported to use about 5 GB in Overwatch, with invisible heroes
  while shaders compile. Not tested here.

## Overwatch (2357570)

| | Before | After |
|---|---|---|
| RAM | about 22 GB | 7.7 GB peak in 10 minutes |
| Swap | up to 7.1 GB | 0 |
| CPU time per launch | 2 h 46 min cold | 5½ min warm, reboot included |
| Stutter | spikes, long recompiles | none reported |

Kept: private v4 cache in `/mnt/games/.cache/nvidia-overwatch` with the
read-only list, `trackPipelineLifetime`, the Fossilize layer off, Shader
Pre-Caching off. The session variables in `~/.config/hypr/user/gaming.lua`
protect the default cache used by the other games.

## Mistakes to avoid

- A mistyped path (`/mtn`) cost a full compile, because the driver gives no
  error. `gamectl.py` rejects it, and `watch --expect` catches the rest.
- Reading a path component as an app ID blamed the wrong game. Print the ID
  next to the game's name.
- Telling the user to look for `overwatch0.bin` was wrong. Go by the folder's
  growth, not by file number.
- Anything in `/tmp` is lost on reboot. Keep runs in
  `~/.local/state/game-perf`.
