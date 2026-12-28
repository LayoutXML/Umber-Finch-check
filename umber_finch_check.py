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
AFFECTED = {"19.28495.0", "19.28495.1", "19.56994.0", "19.56994.1", "20.3155.0", "20.3155.1"}
AFFECTED |= {f"19.39161.{n}" for n in range(8)}

VERSION = re.compile(r"(?<![\d.])(?:19\.(?:28495|39161|56994)|20\.3155)\.\d+(?![\d.])")
# e.g. 2026-12-25 10:00:00 [info] [umber-finch] worker forked
PREFIX = r"^(20\d\d-\d\d-\d\d \d\d:\d\d:\d\d) \[\w+\]\s+"
UMBER_LINE = re.compile(PREFIX + r"\[umber-finch\] (.{1,60})")
OTHER_FORK = re.compile(PREFIX + r"\[(?!umber-finch\])[\w-]+\] worker forked")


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
        locals_ = [local] + glob.glob(os.path.join(local, "Packages", "*Claude_*", "LocalCache", "Local"))
        data = [os.path.join(roaming, "Claude")]
        data += glob.glob(os.path.join(local, "Packages", "*Claude_*", "LocalCache", "Roaming", "Claude"))
        for folder in locals_:
            data.append(os.path.join(folder, "Claude-Data"))
            data += glob.glob(os.path.join(folder, "Claude-Data", "*claude_*"))
        logs = [os.path.join(d, "logs") for d in data]
        logs += [os.path.join(folder, "Claude", "logs") for folder in locals_]
        apps = glob.glob(os.path.join(local, "AnthropicClaude", "app-*", "resources", "app.asar"))
        return data, logs, apps
    data = os.path.join(os.environ.get("XDG_CONFIG_HOME", f"{home}/.config"), "Claude")
    return [data], [os.path.join(data, "logs")], glob.glob("/usr/lib/claude*/**/app.asar", recursive=True)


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


def verdict(found, lines, broken, readable, covered):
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
        return 2, "COULD NOT CHECK. Claude's data folder could not be read."
    if covered:
        return 1, ("NO TRACE FOUND. Your logs cover an affected version and do show other\n"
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
            print(f"   {'contains the module' if contains(app, b'umber-finch') else 'clean'}: {app}")
        except OSError as e:
            print(f"   could not read {app}: {e.strerror}")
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
            print(f"   could not read {folder}: {e.strerror}")
            continue
        # Windows leaves a marker file behind when the data has moved elsewhere.
        if names and all(n.startswith(".user-data-left") for n in names):
            continue
        readable = True
        records = [r for r in RECORDS if f"{r}.json" in names]
        if not records:
            print(f"   none in {folder}")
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
        print("   Claude's data folder was not found")

    print("\nLOGS")
    all_lines, covered = [], False
    folders = [f for f in args.log_dir or log_dirs if os.path.isdir(f)]
    if not folders:
        print("   not found")
    for folder in folders:
        versions, lines, forks, unreadable = scan_logs(folder)
        all_lines += lines
        for v in sorted(versions, key=lambda v: [int(n) for n in v.split(".")]):
            days = versions[v]
            seen = f"{min(days)} to {max(days)}" if days else "no date"
            print(f"   {v}: {seen}{'  (affected)' if v in AFFECTED else ''}")
            # Other helpers log the same line, so if they show up the logging works.
            if v in AFFECTED and days and any(min(days) <= d <= max(days) for d in forks):
                covered = True
        print(f"   umber-finch lines: {len(lines)}, other helper starts: {len(forks)}")
        for when, text in lines[:10]:
            print(f"      {when}  {text}")
        if unreadable:
            print(f"   unreadable log files: {unreadable}")

    code, text = verdict(found, all_lines, broken, readable and not blocked, covered)
    print(f"\nRESULT\n   {text}")
    return code


if __name__ == "__main__":
    sys.exit(main())
