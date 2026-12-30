import base64
import gzip
import json
import os
import pathlib
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

import umber_finch_check

SCRIPT = pathlib.Path(__file__).with_name("umber_finch_check.py")
NOW = 1798200000000
SECRET = "do-not-print-me"
INFO = "2026-12-25 10:00:00 [info] "

# A real LevelDB file with a made-up account ID
SUMMIT_TABLE = base64.b64decode(
    "0gJsAB3JAV9odHRwczovL2NsYXVkZS5haQABYQEBAAUBBAF4/gEA/gEA/gEADQF4FCIOY2FpX2dsaXN0ZW5pbmdfc3"
    "VtbWl0Lmxhc3QBAgXtHAABMTc5ODEwDQEkKgwebmV4dAEDAAUBVAFkby1ub3QtcHJpbnQtbWUgMTc5ODINLCAwAAAA"
    "AAEAAAABCnDlQICSiEIAIiMCBgAAAAAJAAAACwA8MRNFACIDZmlsdGVyLmxldmVsZGIuQnVpbHRpbkJsb29tRmlsdG"
    "VyMpEBEgAAAAABAAAAAHVqlVgACQNgAf////////8AjAEAAAAAAQAAAADA5MjrqAEw3QEXAAAAAAAAAAAAAAAAAAAA"
    "AAAAAAAAAAAAAAAAAAAAAAAAAFf7gIskdUfb")


def summit_log(which, value, sequence=9):
    key = b"_https://claude.ai\0\x01cai_glistening_summit." + which
    batch = (sequence.to_bytes(8, "little") + b"\1\0\0\0\1"
             + bytes([len(key)]) + key + bytes([len(value)]) + value)
    return b"".join(bytes(4) + len(part).to_bytes(2, "little") + bytes([kind]) + part
                    for kind, part in ((2, batch[:20]), (4, batch[20:])))


class CheckTest(unittest.TestCase):
    def check(self, code, text, records=None, log="", app=b"x", make_data=True):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = pathlib.Path(tmp)
            data, logs = tmp / "Claude", tmp / "logs"
            logs.mkdir()
            if make_data:
                data.mkdir()
            if records is None:
                records = {"config.json": {}} if make_data else {}
            for name, content in records.items():
                if not isinstance(content, (str, bytes)):
                    content = json.dumps(content)
                (data / name).write_bytes(content if isinstance(content, bytes) else content.encode())
            (logs / "main.log").write_text(log)
            (tmp / "app.asar").write_bytes(app)
            r = subprocess.run([sys.executable, SCRIPT, "--data-dir", data, "--log-dir", logs,
                                "--app", tmp / "app.asar"], capture_output=True, text=True)
        self.assertEqual(r.stderr, "")
        self.assertEqual(r.returncode, code, r.stdout)
        self.assertIn(text, r.stdout)
        self.assertNotIn(SECRET, r.stdout)

    def test_report_accepted(self):
        self.check(0, "IT RAN", {"umber-finch-3.json": {"a": SECRET}, "umber-finch.json": {SECRET: NOW}})

    def test_attestation(self):
        self.check(0, "IT WAS ACTIVATED", {"umber-finch-2.json": {"at": NOW, "id": SECRET, "a": SECRET}})

    def test_worker_log_line(self):
        self.check(0, "IT WAS ACTIVATED", log=INFO + "[umber-finch] worker forked\n")

    def test_started(self):
        self.check(0, "IT STARTED", {"umber-finch.json": {SECRET: NOW}})
        self.check(0, "recorded time: 2026-12-", {"umber-finch.json": {SECRET: NOW}})

    def test_not_sent_log_line(self):
        self.check(0, "IT STARTED", log=INFO + "[umber-finch] not sent (TypeError)\n")

    def test_empty_records(self):
        self.check(1, "NO TRACE", {"umber-finch.json": {}, "umber-finch-2.json": {"__internal__": {"v": 1}}})

    def test_broken_record(self):
        self.check(2, "UNCLEAR", {"umber-finch-2.json": "{nope"})
        self.check(2, "UNCLEAR", {"umber-finch-2.json": "[1]"})

    def test_missing_folder_is_not_a_pass(self):
        self.check(2, "COULD NOT CHECK", make_data=False)

    def test_covered(self):
        self.check(1, "probably did not run", log=INFO + "20.3155.1\n" + INFO + "[heavy-work] worker forked\n")

    def test_version_at_startup(self):
        start = INFO + "Starting app {\n  appVersion: '20.3155.1',\n  isPackaged: true\n}\n"
        helper = INFO + "[heavy-work] worker forked\n"
        self.check(1, "20.3155.1: 2026-12-25 to 2026-12-25  (affected)", log=start)
        self.check(1, "probably did not run", log=start + helper)
        old = INFO + "[quit-cleanup] previous quit: {\n  quit_app_version: '19.56994.1'\n}\n"
        update = INFO.replace("25", "20") + "[updater] Staged version 20.3155.1\n"
        self.check(1, "19.56994.1: no date", log=update + old + start + helper)
        self.check(1, "20.3155.1: 2026-12-25 to 2026-12-25", log=update + old + start + helper)

    def test_all_affected_versions(self):
        for v in ("19.28495.0", "19.28495.1", "19.39161.0", "19.39161.1", "19.39161.4", "19.39161.7", "19.56994.1", "20.3155.1", "20.5529.0"):
            self.check(1, f"{v}: 2026-12-25 to 2026-12-25  (affected)", log=INFO + v + "\n")
        self.check(1, "19.39161.8: 2026-12-25 to 2026-12-25\n", log=INFO + "19.39161.8\n")

    def test_windows_package_version(self):
        path = "C:\\WindowsApps\\Claude_20.3155.1.0_x64__x\\app\n"
        log = INFO + "appVersion: 20.3155.1\n2026-12-26 10:00:00 [info] " + path
        self.check(1, "20.3155.1: 2026-12-25 to 2026-12-26  (affected)", log=log)
        for text in ("20.3155.1.05", "20.3155.1.2", "1.20.3155.1"):
            self.assertEqual(umber_finch_check.VERSION.findall(text), [])

    def test_downloaded_version(self):
        update = INFO + "[updater] Staged version 20.3155.2 is still current (latest: 20.3155.2, lastTarget: null)\n"
        self.check(1, "20.3155.2: only in update messages", log=INFO + "20.3155.1\n" + update)
        self.check(1, "20.3155.2: 2026-12-25 to 2026-12-25", log=INFO + "20.3155.2\n" + update)
        for text in ("[warm] Fetching VM hash for version 20.3155.2 from downloads.claude.ai/releases...",
                     "[warm] Waiting for YukonSilverConfig before warm download (version: 20.3155.2)",
                     "[download:1] Starting download from https://example.com/20.3155.2/x"):
            self.check(1, "20.3155.2: only in update messages", log=INFO + "20.3155.1\n" + INFO + text + "\n")
        update = update.replace("20.3155.2", "20.3155.1")
        self.check(1, "don't cover enough", log=update + INFO + "[heavy-work] worker forked\n")

    def test_not_covered(self):
        late = "2026-12-28 10:00:00 [info] [heavy-work] worker forked\n"
        self.check(1, "don't cover enough", log=INFO + "20.3155.1\n" + late)
        self.check(1, "don't cover enough", log=INFO + "20.3155.2\n" + INFO + "[heavy-work] worker forked\n")

    def test_unrelated_text(self):
        self.check(1, "umber-finch lines: 0", log="stay_number: null\n" + INFO + "typed [umber-finch] worker forked\n")

    def test_switch(self):
        def fcache(features):
            body = json.dumps({"timestamp": NOW, "features": features}).encode()
            return b"CLF\x03\x00\x9a\xb7\xe2" + gzip.compress(body)

        on = fcache({"4002574122": {"on": True, "value": True}})
        self.check(1, "4002574122: on, as of 2026-12-", {"fcache": on})
        self.check(1, "4002574122: off, as of", {"fcache": fcache({"4002574122": {"on": False}})})
        self.check(1, "4002574122: not listed", {"fcache": fcache({"1": {"on": True}})})
        self.check(1, "4002574122: unknown (no saved")
        self.check(1, "4002574122: unknown (could not", {"fcache": on[:-12]})
        self.check(1, "4002574122: unknown (could not", {"fcache": fcache([])})
        self.check(1, "4002574122: unknown (unexpected", {"fcache": "hello"})

    def test_partly_covered(self):
        log = "2026-12-16 10:00:00 [info] 19.28495.1\n" + INFO + "20.3155.1\n" + INFO + "[heavy-work] worker forked\n"
        self.check(1, "did not run while you had 20.3155.1.", log=log)
        self.check(1, "to say that for 19.28495.1.", log=log)

    def test_empty_data_folder(self):
        self.check(2, "COULD NOT CHECK", {})

    def test_store_apps(self):
        class Key(str):
            def __enter__(self): return self
            def __exit__(self, *_): pass
        names = ["Claude_20.3155.2.0_x64__pzs8sxrjxfjjc", "Other_1.0"]
        reg = mock.Mock(HKEY_CURRENT_USER="HKCU")
        reg.OpenKey.side_effect = lambda _, name: Key(name)
        reg.QueryInfoKey.return_value = (len(names), 0, 0)
        reg.EnumKey.side_effect = lambda _, i: names[i]
        reg.QueryValueEx.side_effect = lambda key, _: (f"/WindowsApps/{key}", 1)
        with mock.patch.dict("sys.modules", winreg=reg):
            apps = umber_finch_check.store_apps()
            self.assertEqual(len(apps), 1)
            self.assertIn(names[0], apps[0])
            reg.OpenKey.side_effect = FileNotFoundError
            self.assertEqual(umber_finch_check.store_apps(), [])

    def test_moved_data_folder(self):
        self.check(2, "COULD NOT CHECK", {".user-data-left.claude_x": ""})

    def test_container_folder_is_not_a_pass(self):
        for name in ("claude_x", "anthropicpbc.claude_x", "claudenestbeta_x"):
            with tempfile.TemporaryDirectory() as tmp:
                pathlib.Path(tmp, name).mkdir()
                pathlib.Path(tmp, "README.txt").write_text("x")
                r = subprocess.run([sys.executable, SCRIPT, "--data-dir", tmp, "--log-dir", tmp,
                                    "--app", SCRIPT], capture_output=True, text=True)
            self.assertEqual(r.returncode, 2, r.stdout)
            self.assertIn("COULD NOT CHECK", r.stdout)

    def test_home_folder_is_hidden(self):
        home = os.path.expanduser("~")
        self.assertEqual(umber_finch_check.short(os.path.join(home, "x")), os.path.join("~", "x"))
        self.assertEqual(umber_finch_check.short(home + "2"), home + "2")

    def windows_paths(self, tmp):
        env = {"APPDATA": str(tmp / "Roaming"), "LOCALAPPDATA": str(tmp / "Local")}
        with mock.patch.dict("os.environ", env), mock.patch("sys.platform", "win32"), \
                mock.patch("os.name", "nt"), \
                mock.patch("umber_finch_check.store_apps", return_value=[]):
            return umber_finch_check.default_paths()

    def test_windows_set_aside_folder(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = pathlib.Path(tmp)
            profile = tmp / "Local/Claude-Data/claude_x"
            old = profile / "from-old-data-folder"
            old.mkdir(parents=True)
            (profile / "config.json").write_text("{}")
            (old / "umber-finch-3.json").write_text(json.dumps({"a": SECRET}))
            data, _, _ = self.windows_paths(tmp)
            args = [a for d in data for a in ("--data-dir", d)]
            r = subprocess.run([sys.executable, SCRIPT, *args, "--log-dir", tmp, "--app", SCRIPT],
                               capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout)
        self.assertIn("IT RAN", r.stdout)
        self.assertNotIn(SECRET, r.stdout)

    def test_windows_nest_folders(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = pathlib.Path(tmp)
            local, roaming = tmp / "Local", tmp / "Roaming"
            store = local / "Packages/ClaudeNestBeta_x/LocalCache"
            expected = [roaming / "Claude Nest", roaming / "Claude Nest Beta",
                        local / "Claude Nest-Data/claude_x", store / "Roaming/Claude Nest Beta",
                        local / "Claude Nest Beta-Data/claudenestbeta_x"]
            for folder in expected:
                folder.mkdir(parents=True)
            data, logs, _ = self.windows_paths(tmp)
        self.assertLessEqual({str(p) for p in expected}, set(data))
        self.assertIn(str(local / "Claude Nest Beta/logs"), logs)

    def test_windows_username_with_brackets(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = pathlib.Path(tmp, "a[b]")
            expected = [tmp / "Local/Claude-Data/claude_x",
                        tmp / "Local/Packages/Claude_x/LocalCache/Roaming/Claude"]
            for folder in expected:
                folder.mkdir(parents=True)
            data, _, _ = self.windows_paths(tmp)
        self.assertLessEqual({str(p) for p in expected}, set(data))

    def test_windows_paths(self):
        with tempfile.TemporaryDirectory() as tmp:
            local, roaming = pathlib.Path(tmp, "Local"), pathlib.Path(tmp, "Roaming")
            store = local / "Packages/Claude_x/LocalCache"
            expected = [roaming / "Claude", local / "Claude-Data", local / "Claude-Data/claude_x",
                        store / "Roaming/Claude", store / "Local/Claude-Data/claude_x"]
            for folder in expected + [store / "Local/Claude/logs"]:
                folder.mkdir(parents=True)
            env = {"APPDATA": str(roaming), "LOCALAPPDATA": str(local)}
            with mock.patch.dict("os.environ", env), mock.patch("sys.platform", "win32"), \
                    mock.patch("os.name", "nt"), \
                    mock.patch("umber_finch_check.store_apps", return_value=[]):
                data, logs, _ = umber_finch_check.default_paths()
        self.assertLessEqual({str(p) for p in expected}, set(data))
        self.assertIn(str(local / "Claude/logs"), logs)
        self.assertIn(str(store / "Local/Claude/logs"), logs)

    def test_installed_app(self):
        self.check(1, "contains the module", app=b"xx umber-finch.bin xx")

    def check_summit(self, text, files, code=1):
        with tempfile.TemporaryDirectory() as tmp:
            storage = pathlib.Path(tmp) / "Local Storage" / "leveldb"
            storage.mkdir(parents=True)
            for name, content in files.items():
                (storage / name).write_bytes(content)
            r = subprocess.run([sys.executable, SCRIPT, "--data-dir", tmp, "--log-dir", tmp,
                                "--app", tmp], capture_output=True, text=True)
        self.assertEqual(r.stderr, "")
        self.assertEqual(r.returncode, code, r.stdout)
        self.assertIn(text, r.stdout.split("GLISTENING SUMMIT")[1])
        self.assertNotIn(SECRET, r.stdout)

    def test_summit_table(self):
        self.check_summit("started, next run planned for 2026-12-", {"000005.ldb": SUMMIT_TABLE})
        self.check_summit("prepared a report after a single sign-on login, 2026-12-",
                          {"000005.ldb": SUMMIT_TABLE})

    def test_summit_log(self):
        interrupted = summit_log(b"next", b"\1" + SECRET.encode() + b" 0")
        self.check_summit("started, but was interrupted", {"000007.log": interrupted})
        self.check_summit("started, but was interrupted",
                          {"000005.ldb": SUMMIT_TABLE, "000007.log": interrupted})

    def test_summit_time_with_decimals(self):
        value = b"\1" + SECRET.encode() + b" 1798200000000.5183"
        self.check_summit("started, next run planned for 2026-12-", {"000007.log": summit_log(b"next", value)})

    def test_summit_unexpected_value(self):
        self.check_summit("started (time not recognised)", {"000007.log": summit_log(b"next", b"\1" + SECRET.encode())})

    def test_summit_nothing_found(self):
        self.check_summit("No record found", {"000007.log": b""})

    def test_summit_not_checked(self):
        self.check_summit("Could not check", {})
        self.check_summit("Could not check", {"000005.ldb": SUMMIT_TABLE[:-20]})


if __name__ == "__main__":
    unittest.main()
