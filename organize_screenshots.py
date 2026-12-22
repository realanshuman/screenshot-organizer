#!/usr/bin/python3
"""Sort Mac screenshots into one folder per day.

  ~/Desktop/Screenshots/Screenshots 2026-12-22/Screenshot 2026-12-22 at 9.41.00 AM.png

Commands:
  preview    show what would move; changes nothing
  run        move the screenshots
  undo       put back everything the last run moved
  status     daily run on/off and the last run, as JSON (used by the menu bar app)
  daily-on   run automatically once a day (files finished days, leaves today's alone)
  daily-off  stop the automatic run
  uninstall  stop the automatic run and remove the app; screenshots stay put

By default only loose screenshots directly in Desktop, Documents and Downloads
are handled, so ones used inside project folders stay put. To include another
folder, add --from "/path/to/folder". Nothing is ever deleted or overwritten.
"""
import argparse
import datetime as dt
import json
import os
import plistlib
import re
import shutil
import subprocess
import sys
from collections import Counter
from pathlib import Path

HOME = Path.home()
DEST = HOME / "Desktop" / "Screenshots"
LOOSE = [HOME / "Desktop", HOME / "Documents", HOME / "Downloads"]
STATE = HOME / "Library" / "Application Support" / "Screenshot Organizer"
LABEL = "local.screenshot-organizer"
AGENT = HOME / "Library" / "LaunchAgents" / (LABEL + ".plist")


def app_path():
    """The app this script is inside, or the usual place when run from source."""
    for parent in Path(__file__).resolve().parents:
        if parent.suffix == ".app":
            return parent
    return HOME / "Applications" / "Screenshot Organizer.app"


APP = app_path()

IMAGES = {".png", ".jpg", ".jpeg", ".heic", ".tiff", ".gif", ".pdf"}
NAME = re.compile(r"^(Screenshot|Screen Shot) (\d{4}-\d{2}-\d{2})\b", re.I)


def spotlight(query):
    """Paths under home matching a Spotlight query."""
    r = subprocess.run(["/usr/bin/mdfind", "-0", "-onlyin", str(HOME), query],
                       stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
    return {Path(os.fsdecode(p)) for p in r.stdout.split(b"\0") if p}


def off_limits(path):
    """App data, hidden folders, packages, code projects, already-sorted files."""
    if DEST in path.parents:
        return True
    parts = path.relative_to(HOME).parts
    if parts[0] == "Library" or any(p.startswith(".") for p in parts):
        return True
    for parent in path.parents:
        if parent == HOME:
            return False
        if parent.suffix in {".app", ".photoslibrary", ".bundle"} or (parent / ".git").exists():
            return True
    return False


def find(extra):
    # macOS tags its own screenshots, so renamed ones are recognised too.
    tagged = spotlight("kMDItemIsScreenCapture == 1")
    found = set()
    for folder in LOOSE + extra:
        if folder.is_dir():
            found |= {p for p in folder.iterdir() if NAME.match(p.name) or p in tagged}
    return sorted(p for p in found
                  if HOME in p.parents and p.suffix.lower() in IMAGES
                  and p.is_file() and not p.is_symlink() and not off_limits(p))


def day_of(path):
    """Date in the file name, else the date the file was created."""
    m = NAME.match(path.name)
    if m:
        try:
            return dt.date.fromisoformat(m.group(2))
        except ValueError:
            pass
    return dt.date.fromtimestamp(path.stat().st_birthtime)


def free_name(path, taken=()):
    """`path`, or `path (2)`, `(3)`... if that name is in use."""
    candidate, n = path, 2
    while os.path.lexists(candidate) or candidate in taken:
        candidate = path.with_name(f"{path.stem} ({n}){path.suffix}")
        n += 1
    return candidate


def make_plan(extra, finished_days_only):
    plan, taken = [], set()
    for src in find(extra):
        day = day_of(src)
        if finished_days_only and day >= dt.date.today():
            continue
        dst = free_name(DEST / f"Screenshots {day}" / src.name, taken)
        taken.add(dst)
        plan.append((src, dst))
    return plan


def short(path):
    return "~/" + str(path.relative_to(HOME))


def preview(plan):
    print(f"{len(plan)} screenshots would move into {short(DEST)}\n\nFrom:")
    for folder, n in Counter(s.parent for s, _ in plan).most_common():
        print(f"  {n:5}  {short(folder)}")
    print("\nInto:")
    for folder, n in sorted(Counter(d.parent.name for _, d in plan).items()):
        print(f"  {n:5}  {folder}")
    renamed = sum(s.name != d.name for s, d in plan)
    if renamed:
        print(f"\n{renamed} would get a number added because the name is already used that day.")


def run(plan):
    if not plan:
        print("Nothing to organize.")
        return 0
    STATE.mkdir(parents=True, exist_ok=True)
    log = STATE / f"run-{dt.datetime.now():%Y%m%d-%H%M%S-%f}.jsonl"
    moved = failed = 0
    with log.open("w") as f:
        for src, dst in plan:
            try:
                dst.parent.mkdir(parents=True, exist_ok=True)
                dst = free_name(dst)
                # Logged before the move, so an interrupted run can still be undone.
                f.write(json.dumps([str(src), str(dst)]) + "\n")
                f.flush()
                os.rename(src, dst)
                moved += 1
            except OSError as e:
                failed += 1
                print(f"Could not move {src}: {e}", file=sys.stderr)
    print(f"Moved {moved} screenshots into {short(DEST)}. Failed: {failed}.")
    return 1 if failed else 0


def undo():
    logs = sorted(STATE.glob("run-*.jsonl"))
    if not logs:
        print("Nothing to undo.")
        return 0
    back = missing = failed = 0
    folders = set()
    for line in reversed(logs[-1].read_text().splitlines()):
        src, dst = map(Path, json.loads(line))
        if not dst.exists():
            missing += 1
            continue
        try:
            src.parent.mkdir(parents=True, exist_ok=True)
            os.rename(dst, free_name(src))
            folders.add(dst.parent)
            back += 1
        except OSError as e:
            failed += 1
            print(f"Could not restore {dst}: {e}", file=sys.stderr)
    for folder in folders:
        try:
            folder.rmdir()  # only succeeds when empty
        except OSError:
            pass
    if not failed:
        logs[-1].rename(logs[-1].with_suffix(".undone"))
    print(f"Put back {back}. No longer in the day folder: {missing}. Failed: {failed}.")
    return 1 if failed else 0


def launchctl(*args):
    return subprocess.run(["/bin/launchctl", *args], stderr=subprocess.DEVNULL).returncode


def status():
    count, when = 0, ""
    logs = sorted(STATE.glob("run-*.jsonl"))
    if logs:
        count = len(logs[-1].read_text().splitlines())
        t = dt.datetime.strptime(logs[-1].stem, "run-%Y%m%d-%H%M%S-%f")
        when = f"{t:%b} {t.day}"
    loaded = subprocess.run(["/bin/launchctl", "print", f"gui/{os.getuid()}/{LABEL}"],
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL).returncode == 0
    print(json.dumps({"daily": loaded and AGENT.exists(), "lastCount": count, "lastTime": when}))
    return 0


def daily_on():
    program = APP / "Contents" / "MacOS" / "Screenshot Organizer"
    # Elsewhere (Downloads, or the temporary copy macOS opens it from) the path would not last.
    if APP.parent not in (Path("/Applications"), HOME / "Applications") or not program.exists():
        print("Move Screenshot Organizer to your Applications folder, open it from there, "
              "and try again.", file=sys.stderr)
        return 1
    STATE.mkdir(parents=True, exist_ok=True)
    AGENT.parent.mkdir(parents=True, exist_ok=True)
    with AGENT.open("wb") as f:
        plistlib.dump({
            "Label": LABEL,
            "ProgramArguments": [str(program), "--daily"],
            # If the Mac is asleep at this time, macOS runs it on wake.
            "StartCalendarInterval": {"Hour": 0, "Minute": 5},
            "StandardOutPath": str(STATE / "auto.log"),
            "StandardErrorPath": str(STATE / "auto.log"),
        }, f)
    domain = f"gui/{os.getuid()}"
    launchctl("bootout", f"{domain}/{LABEL}")
    if launchctl("bootstrap", domain, str(AGENT)):
        print("macOS refused to load the daily job.", file=sys.stderr)
        return 1
    print("Daily run is on (12:05 AM).")
    return 0


def daily_off():
    launchctl("bootout", f"gui/{os.getuid()}/{LABEL}")
    if AGENT.exists():
        AGENT.unlink()
    print("Daily run is off.")
    return 0


def uninstall():
    daily_off()
    if APP.exists():
        shutil.rmtree(APP)
    print("App removed. Your screenshots stay where they are.")
    return 0


def main():
    p = argparse.ArgumentParser(description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("command", choices=[
        "preview", "run", "undo", "status", "daily-on", "daily-off", "uninstall"])
    p.add_argument("--from", dest="extra", action="append", default=[], metavar="FOLDER",
                   help="also take screenshots directly inside this folder (repeatable)")
    p.add_argument("--finished-days", action="store_true", help="leave today's screenshots alone")
    a = p.parse_args()
    if a.command in ("preview", "run"):
        extra = [Path(f).expanduser().resolve() for f in a.extra]
        for folder in extra:
            if not folder.is_dir():
                p.error(f"not a folder: {folder}")
        plan = make_plan(extra, a.finished_days)
        return preview(plan) if a.command == "preview" else run(plan)
    return {"undo": undo, "status": status, "daily-on": daily_on,
            "daily-off": daily_off, "uninstall": uninstall}[a.command]()


if __name__ == "__main__":
    try:
        sys.exit(main())
    except PermissionError as e:
        sys.exit(f"macOS is blocking access to {e.filename}. Allow it in System Settings > "
                 "Privacy & Security > Files & Folders > Screenshot Organizer.")
