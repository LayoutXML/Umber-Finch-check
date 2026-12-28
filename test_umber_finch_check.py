import json
import pathlib
import subprocess
import sys
import tempfile
import unittest

SCRIPT = pathlib.Path(__file__).with_name("umber_finch_check.py")
NOW = 1798200000000
SECRET = "do-not-print-me"
INFO = "2026-12-25 10:00:00 [info] "


class CheckTest(unittest.TestCase):
    def check(self, code, text, records=None, log="", app=b"x", make_data=True):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = pathlib.Path(tmp)
            data, logs = tmp / "Claude", tmp / "logs"
            logs.mkdir()
            if make_data:
                data.mkdir()
            for name, content in (records or {}).items():
                body = content if isinstance(content, str) else json.dumps(content)
                (data / name).write_text(body)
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

    def test_not_covered(self):
        late = "2026-12-28 10:00:00 [info] [heavy-work] worker forked\n"
        self.check(1, "don't cover enough", log=INFO + "20.3155.1\n" + late)
        self.check(1, "don't cover enough", log=INFO + "20.3155.2\n" + INFO + "[heavy-work] worker forked\n")

    def test_unrelated_text(self):
        self.check(1, "umber-finch lines: 0", log="stay_number: null\n" + INFO + "typed [umber-finch] worker forked\n")

    def test_installed_app(self):
        self.check(1, "contains the module", app=b"xx umber-finch.bin xx")


if __name__ == "__main__":
    unittest.main()
