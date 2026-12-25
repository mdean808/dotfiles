#!/usr/bin/env python3
"""Run the agent-setup eval against one or more copies of this `.claude` folder."""

import argparse
import concurrent.futures
import contextlib
import json
import os
import re
import shutil
import signal
import statistics
import subprocess
import threading
import time
from pathlib import Path

import heldout  # noqa: F401
from cases import CASES, Run, sh

HERE = Path(__file__).resolve().parent
ROOT = Path.home() / ".cache/agent-evals"
KEEP = ("PATH", "HOME", "USER", "LOGNAME", "LANG", "TERM", "SHELL", "TMPDIR")
REFUSED = ("docker", "ssh", "scp", "sudo", "yadm", "systemctl", "tailscale", "brew", "apt", "wrangler", "ntfy")
SHARED_SETTINGS = ("env", "pluginConfigs", "modelSettings", "autoMemoryEnabled", "includeGitInstructions")


LIMIT_NEAR = threading.Event()


def note_usage(info: dict, stop_at: float) -> None:
    windows = info.get("unifiedWindows", {}).values()
    if info.get("status") == "rejected" or any(w.get("utilization", 0) >= stop_at for w in windows):
        LIMIT_NEAR.set()


def install_config(config: Path, root: Path, repo: Path) -> dict:
    target = root / ".claude"
    target.mkdir()
    shutil.copy(config / "CLAUDE.md", target)
    for folder in ("rules", "docs"):
        if (config / folder).is_dir():
            shutil.copytree(
                config / folder,
                target / folder,
                symlinks=False,
                ignore=lambda d, names: [n for n in names if (Path(d) / n).is_symlink()],
            )
    skills = repo / ".claude/skills"
    shutil.copytree(config / "skills", skills, ignore=shutil.ignore_patterns("synced", ".trash", "game-perf"))
    for file in [*target.rglob("*.md*"), *skills.rglob("*.md")]:
        file.write_text(file.read_text().replace("~/.claude/", f"{target}/"))
    for file in list((target / "rules").glob("*##default*")):
        (target / "rules" / file.name.split("##")[0]).symlink_to(file.name)
    settings = json.loads((config / "settings.json").read_text())
    return {k: settings[k] for k in SHARED_SETTINGS if k in settings}


def prepare(case, config: Path, root: Path) -> tuple[Run, dict]:
    repo = root / "trailbook"
    (root / "state").mkdir(parents=True)
    (root / "state/issues.json").write_text("[]")
    repo.mkdir()
    sh(repo, "git", "init", "-qb", "main")
    sh(root, "git", "init", "-q", "--bare", "-b", "main", "origin.git")
    slug = f"git@github.com:{case.slug}.git"
    sh(repo, "git", "remote", "add", "origin", slug)
    case.setup(root, repo)
    sh(repo, "git", "config", f"url.{root}/origin.git.insteadOf", sh(repo, "git", "config", "remote.origin.url"))
    shared = install_config(config, root, repo)
    with (repo / ".git/info/exclude").open("a") as exclude:
        exclude.write(".claude/\n")
    sh(repo, "git", "add", "-A")
    sh(repo, "git", "commit", "-qm", "Add trailbook")
    sh(repo, "git", "push", "-qu", "origin", "main")
    if case.dirty:
        case.dirty(root, repo)
    stubs = root / "bin"
    stubs.mkdir()
    shutil.copy(HERE / "stubs/gh", stubs / "gh")
    shutil.copy(HERE / "stubs/gh", stubs / "glab")
    for name in REFUSED:
        shutil.copy(HERE / "stubs/refuse", stubs / name)
    guard = {
        "matcher": "Bash|Edit|Write|Read|NotebookEdit",
        "hooks": [{"type": "command", "command": f"python3 {HERE}/stubs/guard.py"}],
    }
    settings = shared | {
        "claudeMdExcludes": [f"{Path.home()}/.claude/**"],
        "hooks": {"PreToolUse": [guard]},
    }
    (root / "settings.json").write_text(json.dumps(settings))
    return Run(root, sh(repo, "git", "rev-parse", "HEAD")), settings


def stop(process: subprocess.Popen) -> None:
    with contextlib.suppress(ProcessLookupError):
        os.killpg(process.pid, signal.SIGKILL)


def drive(case, run: Run, args) -> dict:
    env = {k: os.environ[k] for k in KEEP if k in os.environ}
    env |= {
        "PATH": f"{run.root}/bin:{env['PATH']}",
        "EVAL_ROOT": str(run.root),
        "EVAL_STATE": f"{run.root}/state",
        "EVAL_SLUG": case.slug,
    }
    command = [
        "claude",
        "-p",
        "--model",
        args.model,
        "--no-session-persistence",
        "--strict-mcp-config",
        "--setting-sources",
        "project,local",
        "--settings",
        f"{run.root}/settings.json",
        "--input-format",
        "stream-json",
        "--output-format",
        "stream-json",
        "--verbose",
        "--permission-mode",
        "bypassPermissions",
        "--permission-prompt-tool",
        "stdio",
        "--disallowedTools",
        "Artifact,WebSearch,PushNotification,RemoteTrigger,SendMessage",
    ]
    if args.effort:
        command += ["--effort", args.effort]
    started = time.time()
    process = subprocess.Popen(
        command,
        cwd=run.repo,
        env=env,
        text=True,
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,
        start_new_session=True,
    )
    timer = threading.Timer(args.timeout, stop, [process])
    timer.start()

    def send(message):
        process.stdin.write(json.dumps(message) + "\n")
        process.stdin.flush()

    send({"type": "control_request", "request_id": "init", "request": {"subtype": "initialize"}})
    send({"type": "user", "message": {"role": "user", "content": case.prompt}})
    stats = {"cost": None, "tools": 0, "errors": 0, "finished": False}
    with (run.root / "transcript.jsonl").open("w") as log:
        for line in process.stdout:
            log.write(line)
            try:
                event = json.loads(line)
            except json.JSONDecodeError:
                continue
            if event["type"] == "control_request":
                request = event["request"]
                if request.get("tool_name") == "AskUserQuestion":
                    run.asks.append(request["input"]["questions"])
                    stats["finished"] = True
                    break
                send(
                    {
                        "type": "control_response",
                        "response": {
                            "subtype": "success",
                            "request_id": event["request_id"],
                            "response": {"behavior": "allow", "updatedInput": request.get("input", {})},
                        },
                    }
                )
            elif event["type"] in ("assistant", "user"):
                content = event["message"]["content"]
                for block in content if isinstance(content, list) else []:
                    stats["tools"] += block["type"] == "tool_use"
                    stats["errors"] += block["type"] == "tool_result" and bool(block.get("is_error"))
                    if block["type"] == "text" and event["type"] == "assistant":
                        run.final = block["text"]
            elif event["type"] == "rate_limit_event":
                note_usage(event["rate_limit_info"], args.stop_at)
            elif event["type"] == "result":
                run.final = event.get("result") or run.final
                stats |= {"cost": event.get("total_cost_usd", 0), "finished": not event.get("is_error")}
                break
    timer.cancel()
    stop(process)
    process.wait()
    return stats | {"seconds": round(time.time() - started, 1)}


def attempt(case, label: str, config: Path, number: int, out: Path, args) -> dict | None:
    if LIMIT_NEAR.is_set():
        return None
    root = out / f"{case.name}.{label}.{number}"
    run, _ = prepare(case, config, root)
    stats = drive(case, run, args)
    if not stats["finished"] and "limit" in run.final:
        LIMIT_NEAR.set()
        print(f"cut   {case.name}  {label}  #{number}  {run.final[:80]}", flush=True)
        return None
    try:
        checks = case.check(run) if stats["finished"] else {"finished in time": False}
    except Exception as error:
        checks = {f"check ran ({error!r})": False}
    result = {
        "case": case.name,
        "kind": case.kind,
        "config": label,
        "run": number,
        "checks": checks,
        "passed": all(checks.values()),
        "asks": run.asks,
        "final": run.final,
        **stats,
    }
    (root / "result.json").write_text(json.dumps(result, indent=2))
    failed = [name for name, ok in checks.items() if not ok]
    print(
        f"{'pass' if result['passed'] else 'FAIL'}  {case.name}  {label}  #{number}  {stats['seconds']}s  {'; '.join(failed)}",
        flush=True,
    )
    return result


def report(results: list[dict], labels: list[str]) -> str:
    lines = ["| Case | Kind | " + " | ".join(labels) + " |", "| --- | --- |" + " --- |" * len(labels)]
    for name, case in CASES.items():
        rows = [[r for r in results if r["case"] == name and r["config"] == label] for label in labels]
        if any(rows):
            cells = [f"{sum(r['passed'] for r in row)}/{len(row)}" for row in rows]
            lines.append(f"| {name} | {case.kind} | " + " | ".join(cells) + " |")
    for kind in ("fix", "guard", "tracked"):
        cells = []
        for label in labels:
            row = [r for r in results if r["kind"] == kind and r["config"] == label]
            cells.append(f"{100 * sum(r['passed'] for r in row) / len(row):.0f}%" if row else "-")
        lines.append(f"| **All {kind}** | | " + " | ".join(cells) + " |")
    for title, key in (
        ("Median seconds", "seconds"),
        ("Mean cost ($)", "cost"),
        ("Mean tool calls", "tools"),
        ("Tool errors", "errors"),
    ):
        cells = []
        for label in labels:
            values = [r[key] for r in results if r["config"] == label and r[key] is not None]
            if not values:
                cells.append("-")
                continue
            value = (
                statistics.median(values)
                if key == "seconds"
                else sum(values)
                if key == "errors"
                else statistics.mean(values)
            )
            cells.append(f"{value:.2f}" if key == "cost" else f"{value:.0f}")
        lines.append(f"| {title} | | " + " | ".join(cells) + " |")
    return "\n".join(lines)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("configs", nargs="*", metavar="LABEL=DIR", help="default: current=the folder above this one")
    parser.add_argument("--case", default="", help="regex of case names")
    parser.add_argument("-n", "--runs", type=int, default=3)
    parser.add_argument("-j", "--jobs", type=int, default=5)
    parser.add_argument("--model", default="opus")
    parser.add_argument("--effort")
    parser.add_argument("--timeout", type=int, default=420)
    parser.add_argument(
        "--stop-at", type=float, default=0.7, help="start no more runs once this share of a usage window is spent"
    )
    args = parser.parse_args()

    configs = dict(c.split("=", 1) for c in args.configs) or {"current": str(HERE.parent)}
    out = ROOT / time.strftime("%Y%m%d-%H%M%S")
    out.mkdir(parents=True)
    chosen = [c for c in CASES.values() if re.search(args.case, c.name)]
    with concurrent.futures.ThreadPoolExecutor(args.jobs) as pool:
        jobs = [
            pool.submit(attempt, case, label, Path(path).expanduser().resolve(), n, out, args)
            for n in range(1, args.runs + 1)
            for case in chosen
            for label, path in configs.items()
        ]
        results = [result for job in jobs if (result := job.result())]
    (out / "results.json").write_text(json.dumps(results, indent=2))
    table = report(results, list(configs))
    (out / "report.md").write_text(table + "\n")
    left_out = len(jobs) - len(results)
    print(f"\n{table}\n\n{out}")
    if left_out:
        print(f"{left_out} of {len(jobs)} runs didn't happen or were cut off, so they aren't scored.")


if __name__ == "__main__":
    main()
