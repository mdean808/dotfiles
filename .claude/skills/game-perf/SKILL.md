---
name: game-perf
description: Diagnose and fix game performance on this Linux machine, with the
  agent changing Steam and Heroic settings itself and measuring each result.
  Use for stutter, frame-time spikes, low FPS, high RAM or VRAM, swapping,
  shaders recompiling on every launch or reboot, long "Processing Vulkan
  shaders", huge shader caches, or Proton, DXVK and NVIDIA launch options,
  even if the user only says a game runs badly.
---

# game-perf

Fix one game by testing one change at a time and measuring it. The user only
starts the game, plays, and quits. Everything else is yours: reading the
system, editing launch options, recording the session, judging the result and
undoing what didn't help.

If the user only asks for causes or options, diagnose and report. Change
nothing.

## Scripts

Run them with `python3 ~/.claude/skills/game-perf/scripts/<script>`.

- `gamectl.py list` shows games, launch options and pre-caching.
- `gamectl.py set <appid> ...` edits Steam launch options: `--env K=V`,
  `--unset K`, `--wrap CMD`, `--unwrap CMD`, and `--cache NAME --cache-dir DIR`
  for a private NVIDIA cache. `set-raw` replaces the whole string.
- `gamectl.py heroic <key> --env K=V` edits a Heroic game's environment.
- `gamectl.py precache on|off` sets Steam Shader Pre-Caching for all games.
- `gamectl.py history` and `undo <n>` list and reverse recorded changes.
- `session.py history <appid>` shows past sessions with their memory peaks and
  launch options. Read it first: the user has often already run the test you
  were about to ask for.
- `session.py watch` records one session and prints a report. `report <run>`
  prints it again.
- `nvcache.py` checks every NVIDIA cache for unreadable entries.
- `probe/probe.py` measures how the installed NVIDIA driver behaves.

An edit closes Steam or Heroic, writes, then reopens it, because an open
launcher overwrites the file. It refuses while a game runs. Every edit is
logged with its old value, so don't copy config files as backups.

## Limits

- Invoking this skill covers launch options, Heroic environments, Steam
  pre-caching, and new cache folders. Propose anything else and wait: deleting
  caches, packages, drivers, kernel or `/etc` settings, dotfiles, in-game
  settings.
- Never attach a debugger, `LD_PRELOAD` a library, or patch files of a game.
  Anti-cheat can ban for it. Reading `/proc` is fine.
- Add MangoHud only to games that already use it. For others, ask once, since
  an overlay is also code in the game's process.
- Don't kill Steam, a game or a Wine process. Never `pkill -f`: the pattern
  matches your own shell.
- Keep names, emails and paths out of web searches. Don't post anywhere.

## Steps

### 1. Read the system

Run `gamectl.py list`, `session.py history <appid>` and `nvcache.py`. Read
free RAM, swap, GPU, driver, kernel, the Proton version the game really
launched with, and the session environment
(`systemctl --user show-environment`).

Read [references/findings.md](references/findings.md). Its driver facts hold
only for the version it names. If the driver differs, run `probe/probe.py`
before relying on them, and check whether the upstream bugs are still open.
If a result changed, update the file.

### 2. Form causes that predict different numbers

Search upstream trackers (`gh`) and recent reports. Treat each one as a claim
to test, including a maintainer's and this skill's own notes. For each likely
cause, write down what the recorder would show if it were true. When two
causes predict the same thing, find a test that separates them, offline if
possible, so the user plays fewer sessions.

Read source at the exact commit in use before saying what an option does.

### 3. Measure a baseline

Use a past session from `history` if it answers the question. Otherwise
record one with no changes except frame logging.

### 4. Change one thing and measure it

1. Apply it with `gamectl.py`. Add frame logging when MangoHud is in use, and
   append to an existing `MANGOHUD_CONFIG` instead of replacing it. Create
   the folder first and pass its absolute path:

   ```
   frames=$HOME/.local/state/game-perf/frames
   mkdir -p "$frames"
   gamectl.py set <appid> --note "frame log" --env \
     "MANGOHUD_CONFIG=read_cfg,autostart_log=1,log_interval=0,\
   output_folder=$frames"
   ```

   Keep the value on one line with no spaces when you run it.
2. Start the recorder in the background with a 2-hour limit. Pass every
   variable you set, so a wrong launch is caught in the first minute:
   `session.py watch --appid <id> --label "<change>" --expect K=V ...`
   Heroic games use `--proc <exe name>` instead of `--appid`.
3. Ask for one thing, then end the turn. Say what to do in the game and for
   how long, and that you'll pick it up when they quit:
   > Start Overwatch, play one match, and quit. I'm recording it.
4. When the recorder finishes, you're woken with its report. Exit 4 means the
   change didn't reach the game. Tell the user to quit, fix it, and don't
   count the session. Exit 5 means they never started it.
5. Judge it on the numbers. Keep a change only if it moved what it was meant
   to move and nothing got worse. Otherwise `undo` it before the next test.

Never ask the user to edit a setting, run a command, read a number or describe
smoothness. Do ask if something looked wrong that a log can't show, such as
missing models or artifacts.

A first session after a cache, Proton, driver or game change compiles shaders.
Use it as a warm-up and judge the next one.

### 5. Prove it lasts

Done when a later session shows all of these:

- The problem's own number improved, in a session at least as long as the
  baseline.
- The private cache grew by little on a relaunch.
- The same holds after a reboot, if the problem involved caches. Ask the user
  to reboot and play once. `uptime -s` proves the reboot happened.

Then remove frame logging, run `nvcache.py` again, and stop.

### 6. Report

Give the before and after numbers, the settings that stayed, and what each
does. List what you ruled out, what you didn't verify, and any deletion or
system change you propose, with its size or effect. Add a fact to
`findings.md` only if you measured it, with the date and driver. Correct or
delete what you disproved.

## Reading a report

- **Hitches with "shader compiling", cache growing:** new shaders, or a cache
  that isn't kept. Compare the growth across launches.
- **The same hitches on a relaunch, cache growing again:** the cache is lost or
  unreadable. Run `nvcache.py`.
- **Compiler cores high, cache flat:** pipelines rebuilt from a warm cache.
  Normal at launch.
- **Hitches with "swap-in", available RAM low:** memory pressure.
- **Hitches with "neither":** not shaders or memory. Check CPU limits, the
  compositor, background load and the network.
- **systemd's memory peak far above anon RAM:** file cache, which the kernel
  can reclaim. Judge by anon RAM and swap.
- **RAM still growing at the end:** the session was too short to settle.
