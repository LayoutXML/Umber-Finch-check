#!/usr/bin/env python3
"""Check whether Umber Finch, Glistening Summit and Sift ran in Claude Desktop on this computer.

Usage: python3 umber_finch_check.py

The Umber Finch part is based on six affected macOS builds, from 19.28495.1 to 20.3155.1.
"""
import argparse
import datetime as dt
import glob
import gzip
import json
import mmap
import os
import re
import struct
import sys
import zlib
from urllib.parse import parse_qs

RECORDS = ("umber-finch", "umber-finch-2", "umber-finch-3")
SWITCH = "4002574122"
FCACHE_HEADER = b"CLF\x03\x00\x9a\xb7\xe2"
AFFECTED = {"19.28495.0", "19.28495.1", "19.56994.0", "19.56994.1", "20.3155.0", "20.3155.1",
            "20.5529.0"}
AFFECTED |= {f"19.39161.{n}" for n in range(8)}

SUMMIT_KEY = re.compile(rb"\x01cai_glistening_summit\.(next|last)\Z")
SIFT_ADDRESS = rb"\d/\d/(?:_dk_[!-~]+ [!-~]+ )?https?://s-cdn\.anthropic\.com/"
SIFT_REQUEST = re.compile(SIFT_ADDRESS + rb"images/[!-~]+")
SIFT_SCRIPT = re.compile(SIFT_ADDRESS + rb"(?:js/)?s[\d-]*\.js")
PAGE_ID = re.compile(r"/(?=[\w-]*\d)[\w-]{16,}")
TABLE_MAGIC = b"\x57\xfb\x80\x8b\x24\x75\x47\xdb"

WINDOWS_NAMES = ("Claude", "Claude Nest", "Claude Nest Beta")
WINDOWS_PACKAGES = ("Claude_", "AnthropicPBC.Claude_", "ClaudeNestBeta_")
PROFILE_FOLDER = re.compile(r"claude[a-z]*_", re.IGNORECASE)

# Windows paths have an extra .0, e.g. 20.3155.1.0
VERSION = re.compile(r"(?<![\d.])((?:19\.(?:28495|39161|56994)|20\.(?:3155|5529))\.\d+)(?:\.0)?(?!\.?\d)")
UPDATE_LINE = re.compile(r"\[(?:[\w-]*update[\w-]*|warm|download:\d+)\]", re.IGNORECASE)
# e.g. 2026-12-25 10:00:00 [info] [umber-finch] worker forked
PREFIX = r"^(20\d\d-\d\d-\d\d \d\d:\d\d:\d\d) \[\w+\]\s+"
UMBER_LINE = re.compile(PREFIX + r"\[umber-finch\] (.{1,60})")
OTHER_FORK = re.compile(PREFIX + r"\[(?!umber-finch\])[\w-]+\] worker forked")


def store_apps():
    """Find Microsoft Store installs. Listing WindowsApps needs admin rights, the registry doesn't."""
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
    """True if empty, moved elsewhere, or only a parent of profile folders."""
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
                # Where Claude puts an older profile when it moves the data
                data += [os.path.join(p, "from-old-data-folder") for p in profiles]
        logs = [os.path.join(d, "logs") for d in data]
        logs += [os.path.join(folder, name, "logs") for folder in locals_ for name in WINDOWS_NAMES]
        apps = glob.glob(os.path.join(safe, "AnthropicClaude", "app-*", "resources", "app.asar"))
        return data, logs, apps + store_apps()
    data = os.path.join(os.environ.get("XDG_CONFIG_HOME") or f"{home}/.config", "Claude")
    return [data], [os.path.join(data, "logs")], glob.glob("/usr/lib/claude*/**/app.asar", recursive=True)


def short(path):
    home = os.path.expanduser("~")
    return "~" + path[len(home):] if path.startswith(home + os.sep) else path


def fmt(seconds):
    return dt.datetime.fromtimestamp(seconds).strftime("%Y-%m-%d %H:%M")


def timestamps(record):
    """Only the times, since the rest can be keys or an account hash."""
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
    """Last saved value only, because Claude overwrites this file."""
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
    except (OSError, EOFError, ValueError, KeyError, TypeError, AttributeError, OverflowError,
            RecursionError, zlib.error):
        return "unknown (could not read saved settings)"


def contains(path, needle):
    with open(path, "rb") as f:
        if not os.fstat(f.fileno()).st_size:
            return False
        with mmap.mmap(f.fileno(), 0, access=mmap.ACCESS_READ) as m:
            return m.find(needle) != -1


def report_app(app):
    web = os.path.join(os.path.dirname(app), "ion-dist.asar")
    print(f"   {short(app)}")
    for name, path, needle in (("Umber Finch", app, b"umber-finch"),
                               ("Glistening Summit", web, b"cai_glistening_summit"),
                               ("Sift", web, b"s-cdn.anthropic.com")):
        try:
            print(f"      {name}: {'yes' if contains(path, needle) else 'no'}")
        except OSError as e:
            print(f"      {name}: could not check ({e.strerror})")


def scan_logs(folder):
    versions, updates, lines, forks, unreadable = {}, set(), set(), [], 0
    for path in glob.glob(os.path.join(glob.escape(folder), "**", "*.log*"), recursive=True):
        if not os.path.isfile(path):
            continue
        opener = gzip.open if path.endswith(".gz") else open
        try:
            with opener(path, "rt", encoding="utf-8", errors="replace") as f:
                started = None
                for line in f:
                    day = re.match(r"20\d\d-\d\d-\d\d", line)
                    if day:
                        started = day if "Starting app" in line else None
                    elif line.lstrip().startswith("appVersion:"):
                        day = started
                    found = VERSION.findall(line)
                    if found and UPDATE_LINE.search(line):
                        updates.update(found)
                    else:
                        for v in found:
                            versions.setdefault(v, set()).update([day.group()] if day else [])
                    if m := UMBER_LINE.match(line):
                        lines.add((m.group(1), m.group(2).strip()))
                    elif m := OTHER_FORK.match(line):
                        forks.append(m.group(1)[:10])
        except (OSError, EOFError, zlib.error):
            unreadable += 1
    return versions, updates - set(versions), sorted(lines), forks, unreadable


def varint(data, pos):
    value = shift = 0
    while True:
        byte = data[pos]
        pos += 1
        value |= (byte & 127) << shift
        if byte < 128:
            return value, pos
        shift += 7


def unsnappy(data):
    size, pos = varint(data, 0)
    out = bytearray()
    while pos < len(data):
        tag = data[pos]
        kind, length = tag & 3, (tag >> 2) + 1
        pos += 1
        if kind == 0:
            if length > 60:
                extra = length - 60
                length = int.from_bytes(data[pos:pos + extra], "little") + 1
                pos += extra
            out += data[pos:pos + length]
            pos += length
            continue
        if kind == 1:
            length, offset = (tag >> 2 & 7) + 4, (tag >> 5) << 8 | data[pos]
            pos += 1
        else:
            width = 2 if kind == 2 else 4
            offset = int.from_bytes(data[pos:pos + width], "little")
            pos += width
        if not 0 < offset <= len(out):
            raise ValueError("bad compressed data")
        chunk = out[-offset:][:length]
        out += (chunk * (length // len(chunk) + 1))[:length]
    if len(out) != size:
        raise ValueError("bad compressed data")
    return bytes(out)


def table_block(data, handle):
    offset, pos = varint(handle, 0)
    size, _ = varint(handle, pos)
    block, kind = data[offset:offset + size], data[offset + size]
    if kind > 1:
        raise ValueError("unknown compression")
    if kind == 1:
        block = unsnappy(block)
    end = len(block) - 4 - 4 * struct.unpack("<I", block[-4:])[0]
    pos, key = 0, b""
    while pos < end:
        shared, pos = varint(block, pos)
        added, pos = varint(block, pos)
        length, pos = varint(block, pos)
        key = key[:shared] + block[pos:pos + added]
        pos += added
        yield key, block[pos:pos + length]
        pos += length


def table_entries(data):
    if data[-8:] != TABLE_MAGIC:
        raise ValueError("not a LevelDB table")
    footer = data[-48:]
    pos = varint(footer, varint(footer, 0)[1])[1]
    for _, handle in table_block(data, footer[pos:]):
        for key, value in table_block(data, handle):
            tag = int.from_bytes(key[-8:], "little")
            if tag & 255:
                yield tag >> 8, key[:-8], value


def log_entries(data):
    pos, batch = 0, b""
    while pos + 7 <= len(data):
        left = 32768 - pos % 32768
        if left < 7:
            pos += left
            continue
        length, kind = struct.unpack("<HB", data[pos + 4:pos + 7])
        if kind == 0 or pos + 7 + length > len(data):
            return
        part = data[pos + 7:pos + 7 + length]
        pos += 7 + length
        batch = part if kind in (1, 2) else batch + part
        if kind in (1, 4):
            yield from batch_entries(batch)


def batch_entries(batch):
    sequence, count = struct.unpack("<QI", batch[:12])
    pos = 12
    for n in range(sequence, sequence + count):
        is_value = batch[pos]
        size, pos = varint(batch, pos + 1)
        key, pos = batch[pos:pos + size], pos + size
        if is_value:
            size, pos = varint(batch, pos)
            yield n, key, batch[pos:pos + size]
            pos += size


def scan_storage(folder):
    """Newest value of each key, even if it was deleted since."""
    newest, read, unreadable = {}, 0, 0
    for name in os.listdir(folder):
        entries = {".ldb": table_entries, ".sst": table_entries,
                   ".log": log_entries}.get(os.path.splitext(name)[1])
        if not entries or not os.path.isfile(os.path.join(folder, name)):
            continue
        try:
            with open(os.path.join(folder, name), "rb") as f:
                data = f.read()
            for sequence, key, value in entries(data):
                if m := SUMMIT_KEY.search(key):
                    which = m.group(1).decode()
                    newest[which] = max(newest.get(which, (-1, b"")), (sequence, value))
            read += 1
        except (OSError, ValueError, IndexError, struct.error):
            unreadable += 1
    return {which: value for which, (_, value) in newest.items()}, read, unreadable


def summit_time(value):
    """Only the time, since the rest is an account ID."""
    m = re.search(rb"(?:^|[ \x01])(\d{1,13})(?:\.\d+)?\Z", value)
    ms = int(m.group(1)) if m else -1
    return fmt(ms / 1000) if 1.7e12 < ms < 1.9e12 else "0" if ms == 0 else None


def report_summit(folders):
    checked = found = problems = False
    for folder in folders:
        storage = os.path.join(folder, "Local Storage", "leveldb")
        try:
            values, read, unreadable = scan_storage(storage)
        except FileNotFoundError:
            continue
        except OSError as e:
            problems = True
            print(f"   could not read {short(storage)}: {e.strerror}")
            continue
        checked = checked or read > 0
        if unreadable:
            problems = True
            print(f"   {unreadable} file(s) in {short(storage)} could not be read")
        if values:
            found = True
            print(f"   in {short(storage)}")
        if "next" in values:
            when = summit_time(values["next"])
            print("   IT STARTED" + (", but was interrupted" if when == "0" else
                                  f", next run planned for {when}" if when else " (time not recognised)"))
        if "last" in values:
            when = summit_time(values["last"])
            print("   IT PREPARED A REPORT after a single sign-on login" + (f", {when}" if when else ""))
    if found:
        print("   This doesn't show whether the server accepted a report.")
        return 0
    if checked and not problems:
        print("   NO TRACE FOUND. That doesn't prove it never ran.")
        return 1
    print("   COULD NOT CHECK.")
    return 2


def scan_cache(folder):
    requests, loaded, read, unreadable = set(), False, 0, 0
    for name in os.listdir(folder):
        path = os.path.join(folder, name)
        extra = name.startswith("f_") or name.endswith(("_1", "_s")) and name != "data_1"
        if extra or not os.path.isfile(path):
            continue
        try:
            with open(path, "rb") as f:
                own_file = name.endswith("_0") and name != "data_0"
                data = f.read(16384 if own_file else -1)
            requests.update(SIFT_REQUEST.findall(data))
            loaded = loaded or bool(SIFT_SCRIPT.search(data))
            read += 1
        except FileNotFoundError:
            continue
        except OSError:
            unreadable += 1
    return requests, loaded, read, unreadable


def sift_details(request):
    """Whether a request names the account, a chat or project title, and its address."""
    fields = parse_qs(request.decode("ascii").partition("?")[2])
    title = fields.get("t", [""])[0].strip()
    page, previous = (bool(PAGE_ID.search(fields.get(k, [""])[0].partition("?")[0])) for k in ("u", "rf"))
    return "ui" in fields, page and title not in ("", "Claude"), page or previous


def report_sift(folders):
    requests, loaded, checked, problems, locked = set(), False, False, False, False
    for folder in folders:
        partitions = os.path.join(glob.escape(folder), "Partitions", "*", "Cache", "Cache_Data")
        for cache in [os.path.join(folder, "Cache", "Cache_Data")] + glob.glob(partitions):
            try:
                found, script, read, unreadable = scan_cache(cache)
            except FileNotFoundError:
                continue
            except OSError as e:
                problems = True
                print(f"   could not read {short(cache)}: {e.strerror}")
                continue
            requests |= found
            loaded = loaded or script
            checked = checked or read > 0
            if unreadable:
                problems = locked = True
                print(f"   {unreadable} file(s) in {short(cache)} could not be read")
    if locked:
        print("   Claude may be using them. To check everything, quit Claude completely\n"
              "   and run this again.")
    if requests:
        accounts, titles, addresses = map(sum, zip(*map(sift_details, requests)))
        print(f"   IT RAN. Requests to Sift still in Claude's cache: {len(requests)}\n"
              f"      with your account ID: {accounts}\n"
              f"      with the title of a chat, project or similar: {titles}\n"
              f"      with the address of a chat, project or similar: {addresses}\n"
              "   Claude clears older requests, so there may have been more.")
        return 0
    if loaded:
        print("   IT WAS LOADED. Claude's cache has Sift's script, but no requests to Sift.\n"
              "   Claude clears older requests, so some may have been sent.")
        return 0
    if checked and not problems:
        print("   NO REQUESTS FOUND. Claude clears older ones, so it may still have run.")
        return 1
    print("   COULD NOT CHECK.")
    return 2


def verdict(found, lines, broken, readable, covered, uncovered, unreadable=0):
    if "umber-finch-3" in found:
        return 0, "IT RAN, and the server accepted a report from this computer."
    if "umber-finch-2" in found or any("worker forked" in text for _, text in lines):
        return 0, ("IT WAS ACTIVATED. The server sent the key that unlocks the module.\n"
                   "   This doesn't show whether a finished report was accepted.")
    if "umber-finch" in found or lines:
        return 0, ("IT STARTED. Claude Desktop got as far as asking the server to run the check,\n"
                   "   but there is no sign that the server unlocked the module. On its own,\n"
                   "   this doesn't mean the check ran.")
    if broken:
        return 2, "UNCLEAR. A record exists but could not be read."
    if not readable:
        return 2, ("COULD NOT CHECK. Claude Desktop's data folder is missing or could not be read.\n"
                   "   If you only use Claude Code in a terminal (~/.claude), this check doesn't apply.")
    if unreadable:
        return 2, ("UNCLEAR. No trace in the logs that could be read, but "
                   f"{unreadable} log file(s) could not be read, so the logs were not fully checked.")
    if covered and uncovered:
        return 1, (f"NO TRACE FOUND. It probably did not run while you had {', '.join(covered)}.\n"
                   f"   Your logs don't cover enough to say that for {', '.join(uncovered)}.")
    if covered:
        return 1, ("NO TRACE FOUND. Your logs cover the affected versions you had and show other\n"
                   "   helpers starting, so it probably did not run in that period.")
    return 1, "NO TRACE FOUND, but your logs don't cover enough to say more than that."


def main():
    sys.stdout.reconfigure(errors="replace")
    data_dirs, log_dirs, apps = default_paths()
    ap = argparse.ArgumentParser(description="Check whether Umber Finch, Glistening Summit and Sift ran on this computer.")
    ap.add_argument("--data-dir", action="append", help="Claude data folder")
    ap.add_argument("--log-dir", action="append", help="Claude logs folder")
    ap.add_argument("--app", action="append", help="path to app.asar")
    args = ap.parse_args()

    print("INSTALLED APP")
    apps = [a for a in args.app or apps if os.path.isfile(a)]
    for app in apps:
        report_app(app)
    if apps:
        print("   Claude also loads newer web code, so Glistening Summit and Sift can run\n"
              "   without being in the installed app.")
    else:
        print("   not found")

    print("\nUMBER FINCH RECORDS")
    found, broken, readable, blocked, enabled = set(), False, False, False, False
    for folder in args.data_dir or data_dirs:
        try:
            names = os.listdir(folder)
        except FileNotFoundError:
            continue
        except OSError as e:
            blocked = True
            print(f"   could not read {short(folder)}: {e.strerror}")
            continue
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
            except (OSError, ValueError, OverflowError, RecursionError):
                broken = True
                print(f"   {name}.json: could not be read")
                continue
            print(f"   {name}.json: {'has data' if record else 'empty'}, last changed {changed}")
            for t in timestamps(record):
                print(f"      recorded time: {t}")
            if record:
                found.add(name)
        switch = switch_state(folder)
        enabled = enabled or switch.startswith("on")
        print(f"   remote switch {SWITCH}: {switch}")
    if not readable and not blocked:
        print("   Claude Desktop's data folder was not found, or is empty")

    print("\nUMBER FINCH LOGS")
    all_lines, all_forks, affected, unreadable_logs = [], [], {}, 0
    folders = [f for f in args.log_dir or log_dirs if os.path.isdir(f)]
    if not folders:
        print("   not found")
    for folder in folders:
        versions, updates, lines, forks, unreadable = scan_logs(folder)
        unreadable_logs += unreadable
        all_lines += lines
        all_forks += forks
        print(f"   in {short(folder)}")
        for v in sorted(updates.union(versions), key=lambda v: [int(n) for n in v.split(".")]):
            if v in updates:
                print(f"   {v}: only in update messages, so it may not have been used")
                continue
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

    # Other helpers log the same line, so seeing them means logging worked
    covered, uncovered = [], []
    for v, days in affected.items():
        logged = days and any(min(days) <= d <= max(days) for d in all_forks)
        (covered if logged else uncovered).append(v)

    code, text = verdict(found, all_lines, broken, readable and not blocked, covered, uncovered,
                         unreadable_logs)
    print(f"\nRESULT: UMBER FINCH\n   {text}")
    if enabled and not (found or all_lines or broken or blocked):
        print("   Note: the remote switch was on when Claude last saved it, so the check was\n"
              "   switched on for you, but there is no sign that it started.")
    if code == 1 and sys.platform not in ("darwin", "win32"):
        print("   Note: what to look for comes from the macOS versions. It hasn't been\n"
              "   confirmed on this operating system.")

    print("\nRESULT: GLISTENING SUMMIT")
    summit = report_summit(args.data_dir or data_dirs)
    print("\nRESULT: SIFT\n   Checking Claude's cache, this can take a minute...", flush=True)
    codes = code, summit, report_sift(args.data_dir or data_dirs)
    return 0 if 0 in codes else max(codes)


if __name__ == "__main__":
    sys.exit(main())
