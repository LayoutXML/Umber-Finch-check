#!/usr/bin/env python3
"""Check whether Claude Desktop's "Umber Finch" device check ran on this computer.

Usage: python3 umber_finch_check.py

Based on six affected macOS builds, from 19.28495.1 to 20.3155.1.
"""
import argparse
import datetime as dt
import glob
import gzip
import json
import mmap
import os
import re
import sys
import zlib

RECORDS = ("umber-finch", "umber-finch-2", "umber-finch-3")
SWITCH = "4002574122"
FCACHE_HEADER = b"CLF\x03\x00\x9a\xb7\xe2"
AFFECTED = {"19.28495.0", "19.28495.1", "19.56994.0", "19.56994.1", "20.3155.0", "20.3155.1",
            "20.5529.0"}
AFFECTED |= {f"19.39161.{n}" for n in range(8)}

# Names Claude Desktop keeps its data under on Windows, and the package names that go with them.
WINDOWS_NAMES = ("Claude", "Claude Nest", "Claude Nest Beta")
WINDOWS_PACKAGES = ("Claude_", "AnthropicPBC.Claude_", "ClaudeNestBeta_")
PROFILE_FOLDER = re.compile(r"claude[a-z]*_", re.IGNORECASE)

VERSION = re.compile(r"(?<![\d.])(?:19\.(?:28495|39161|56994)|20\.(?:3155|5529))\.\d+(?![\d.])")
# e.g. 2026-12-25 10:00:00 [info] [umber-finch] worker forked
PREFIX = r"^(20\d\d-\d\d-\d\d \d\d:\d\d:\d\d) \[\w+\]\s+"
UMBER_LINE = re.compile(PREFIX + r"\[umber-finch\] (.{1,60})")
OTHER_FORK = re.compile(PREFIX + r"\[(?!umber-finch\])[\w-]+\] worker forked")


def store_apps():
    """Find Microsoft Store (MSIX) installs. Listing WindowsApps needs admin rights, the registry doesn't."""
    import winreg
    key = (r"Software\Classes\Local Settings\Software\Microsoft\Windows"
           r"\CurrentVersion\AppModel\Repository\Packages")
    apps = []
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, key) as packages:
            for i in range(winreg.QueryInfoKey(packages)[0]):
                name = winreg.EnumKey(packages, i)
                if not name.startswith(WINDOWS_PACKAGES):
                    continue
                try:
                    with winreg.OpenKey(packages, name) as package:
                        root = winreg.QueryValueEx(package, "PackageRootFolder")[0]
                except OSError:
                    continue
                apps.append(os.path.join(root, "app", "resources", "app.asar"))
    except OSError:
        pass
    return apps


def holds_no_data(folder, names):
    """True for an empty folder, a moved-data marker, or a parent of profile folders with no data of its own."""
    if "fcache" in names or any(f"{r}.json" in names for r in RECORDS):
        return False
    if any(PROFILE_FOLDER.search(n) and os.path.isdir(os.path.join(folder, n)) for n in names):
        return True
    return all(n.startswith(".user-data-left") for n in names)


def default_paths():
    home = os.path.expanduser("~")
    if sys.platform == "darwin":
        app = "Applications/Claude.app/Contents/Resources/app.asar"
        return ([f"{home}/Library/Application Support/Claude"],
                [f"{home}/Library/Logs/Claude"],
                [f"/{app}", f"{home}/{app}"])
    if os.name == "nt":
        roaming = os.environ.get("APPDATA", "")
        local = os.environ.get("LOCALAPPDATA", "")
        # The data folder has moved between versions, and Store installs can redirect it.
        # Escaped, because a username can contain characters that glob treats as a pattern.
        safe = glob.escape(local)
        caches = glob.glob(os.path.join(safe, "Packages", "*Claude*_*", "LocalCache"))
        locals_ = [local] + [os.path.join(c, "Local") for c in caches]
        roamings = [roaming] + [os.path.join(c, "Roaming") for c in caches]
        data = [os.path.join(folder, name) for folder in roamings for name in WINDOWS_NAMES]
        for folder in locals_:
            for name in WINDOWS_NAMES:
                parent = os.path.join(folder, f"{name}-Data")
                profiles = glob.glob(os.path.join(glob.escape(parent), "*claude*_*"))
                data += [parent] + profiles
                # If both folders hold a profile when the data moves, Claude puts the old one's files here.
                data += [os.path.join(p, "from-old-data-folder") for p in profiles]
        logs = [os.path.join(d, "logs") for d in data]
        logs += [os.path.join(folder, name, "logs") for folder in locals_ for name in WINDOWS_NAMES]
        apps = glob.glob(os.path.join(safe, "AnthropicClaude", "app-*", "resources", "app.asar"))
        return data, logs, apps + store_apps()
    data = os.path.join(os.environ.get("XDG_CONFIG_HOME", f"{home}/.config"), "Claude")
    return [data], [os.path.join(data, "logs")], glob.glob("/usr/lib/claude*/**/app.asar", recursive=True)


def short(path):
    """Hide the home folder, so shared output doesn't include a username."""
    home = os.path.expanduser("~")
    return "~" + path[len(home):] if path.startswith(home + os.sep) else path


def fmt(seconds):
    return dt.datetime.fromtimestamp(seconds).strftime("%Y-%m-%d %H:%M")


def timestamps(record):
    """Times stored in a record. Skips everything else, since it can be a key or account hash."""
    return sorted(fmt(v / 1000) for v in record.values()
                  if type(v) in (int, float) and 1.7e12 < v < 1.9e12)


def read_record(path):
    with open(path, encoding="utf-8") as f:
        record = json.load(f)
    if not isinstance(record, dict):
        raise ValueError("not an object")
    record.pop("__internal__", None)
    return record


def switch_state(folder):
    """Last saved value of the remote switch. Claude overwrites this file, so it isn't a history."""
    try:
        with open(os.path.join(folder, "fcache"), "rb") as f:
            raw = f.read()
        if not raw.startswith(FCACHE_HEADER):
            return "unknown (unexpected file format)"
        cache = json.loads(gzip.decompress(raw[len(FCACHE_HEADER):]))
        saved = fmt(cache["timestamp"] / 1000)
        feature = cache["features"].get(SWITCH)
        if feature is None:
            return f"not listed, as of {saved}"
        return f"{'on' if feature.get('on') is True else 'off'}, as of {saved}"
    except FileNotFoundError:
        return "unknown (no saved settings)"
    except (OSError, EOFError, ValueError, KeyError, TypeError, AttributeError, zlib.error):
        return "unknown (could not read saved settings)"


def contains(path, needle):
    with open(path, "rb") as f:
        if not os.fstat(f.fileno()).st_size:
            return False
        with mmap.mmap(f.fileno(), 0, access=mmap.ACCESS_READ) as m:
            return m.find(needle) != -1


def scan_logs(folder):
    versions, lines, forks, unreadable = {}, set(), [], 0
    for path in glob.glob(os.path.join(glob.escape(folder), "**", "*.log*"), recursive=True):
        opener = gzip.open if path.endswith(".gz") else open
        try:
            with opener(path, "rt", encoding="utf-8", errors="replace") as f:
                for line in f:
                    day = re.match(r"20\d\d-\d\d-\d\d", line)
                    for v in VERSION.findall(line):
                        versions.setdefault(v, set()).update([day.group()] if day else [])
                    if m := UMBER_LINE.match(line):
                        lines.add((m.group(1), m.group(2).strip()))
                    elif m := OTHER_FORK.match(line):
                        forks.append(m.group(1)[:10])
        except (OSError, EOFError, zlib.error):
            unreadable += 1
    return versions, sorted(lines), forks, unreadable


def verdict(found, lines, broken, readable, covered, uncovered):
    if "umber-finch-3" in found:
        return 0, "IT RAN, and the server accepted a report from this computer."
    if "umber-finch-2" in found or any("worker forked" in text for _, text in lines):
        return 0, ("IT WAS ACTIVATED. The server sent the key that unlocks the module.\n"
                   "   This doesn't show whether a finished report was accepted.")
    if "umber-finch" in found or lines:
        return 0, ("IT STARTED. The check was switched on for your account, but there is\n"
                   "   no sign that the server unlocked the module.")
    if broken:
        return 2, "UNCLEAR. A record exists but could not be read."
    if not readable:
        return 2, ("COULD NOT CHECK. Claude Desktop's data folder is missing or could not be read.\n"
                   "   If you only use Claude Code in a terminal (~/.claude), this check doesn't apply.")
    if covered and uncovered:
        return 1, (f"NO TRACE FOUND. It probably did not run while you had {', '.join(covered)}.\n"
                   f"   Your logs don't cover enough to say that for {', '.join(uncovered)}.")
    if covered:
        return 1, ("NO TRACE FOUND. Your logs cover the affected versions you had and show other\n"
                   "   helpers starting, so it probably did not run in that period.")
    return 1, "NO TRACE FOUND, but your logs don't cover enough to say more than that."


def main():
    data_dirs, log_dirs, apps = default_paths()
    ap = argparse.ArgumentParser(description="Check whether Umber Finch ran on this computer.")
    ap.add_argument("--data-dir", action="append", help="Claude data folder")
    ap.add_argument("--log-dir", action="append", help="Claude logs folder")
    ap.add_argument("--app", action="append", help="path to app.asar")
    args = ap.parse_args()

    print("INSTALLED APP")
    apps = [a for a in args.app or apps if os.path.isfile(a)]
    for app in apps:
        try:
            print(f"   {'contains the module' if contains(app, b'umber-finch') else 'clean'}: {short(app)}")
        except OSError as e:
            print(f"   could not read {short(app)}: {e.strerror}")
    if not apps:
        print("   not found")

    print("\nSAVED RECORDS")
    found, broken, readable, blocked = set(), False, False, False
    for folder in args.data_dir or data_dirs:
        try:
            names = os.listdir(folder)
        except FileNotFoundError:
            continue
        except OSError as e:
            blocked = True
            print(f"   could not read {short(folder)}: {e.strerror}")
            continue
        # Empty, just the marker file Windows leaves when the data has moved elsewhere,
        # or Claude-Data holding profile folders. None of these counts as data we read.
        if holds_no_data(folder, names):
            continue
        readable = True
        records = [r for r in RECORDS if f"{r}.json" in names]
        if not records:
            print(f"   none in {short(folder)}")
        for name in records:
            path = os.path.join(folder, f"{name}.json")
            try:
                record, changed = read_record(path), fmt(os.path.getmtime(path))
            except (OSError, ValueError):
                broken = True
                print(f"   {name}.json: could not be read")
                continue
            print(f"   {name}.json: {'has data' if record else 'empty'}, last changed {changed}")
            for t in timestamps(record):
                print(f"      recorded time: {t}")
            if record:
                found.add(name)
        print(f"   remote switch {SWITCH}: {switch_state(folder)}")
    if not readable and not blocked:
        print("   Claude Desktop's data folder was not found, or is empty")

    print("\nLOGS")
    all_lines, all_forks, affected = [], [], {}
    folders = [f for f in args.log_dir or log_dirs if os.path.isdir(f)]
    if not folders:
        print("   not found")
    for folder in folders:
        versions, lines, forks, unreadable = scan_logs(folder)
        all_lines += lines
        all_forks += forks
        print(f"   in {short(folder)}")
        for v in sorted(versions, key=lambda v: [int(n) for n in v.split(".")]):
            days = versions[v]
            seen = f"{min(days)} to {max(days)}" if days else "no date"
            print(f"   {v}: {seen}{'  (affected)' if v in AFFECTED else ''}")
            if v in AFFECTED:
                affected.setdefault(v, set()).update(days)
        print(f"   umber-finch lines: {len(lines)}, other helper starts: {len(forks)}")
        for when, text in lines[:10]:
            print(f"      {when}  {text}")
        if unreadable:
            print(f"   unreadable log files: {unreadable}")

    # Other helpers log the same line, so if they show up the logging works.
    covered, uncovered = [], []
    for v, days in affected.items():
        logged = days and any(min(days) <= d <= max(days) for d in all_forks)
        (covered if logged else uncovered).append(v)

    code, text = verdict(found, all_lines, broken, readable and not blocked, covered, uncovered)
    print(f"\nRESULT\n   {text}")
    if code == 1 and sys.platform not in ("darwin", "win32"):
        print("   Note: what to look for comes from the macOS versions. It hasn't been\n"
              "   confirmed on this operating system.")
    return code


if __name__ == "__main__":
    sys.exit(main())
