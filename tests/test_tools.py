import importlib.util
import json
import pathlib
import subprocess
import sys
import tempfile
import unittest
from datetime import date

ROOT = pathlib.Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("check_freshness", ROOT / "tools" / "check_freshness.py")
cf = importlib.util.module_from_spec(spec)
spec.loader.exec_module(cf)
spec = importlib.util.spec_from_file_location("make_demo", ROOT / "tools" / "make_demo.py")
md = importlib.util.module_from_spec(spec)
spec.loader.exec_module(md)


class TestFreshness(unittest.TestCase):
    def test_fresh_on_release_day(self):
        self.assertEqual(cf.check(date(2026, 10, 31)), [])

    def test_flags_old_rates_holidays_and_tax_year(self):
        problems = " ".join(cf.check(date(2027, 4, 15)))
        self.assertIn("Trading charges", problems)
        self.assertIn("holiday calendar", problems)
        self.assertIn("Tax year 2027-28", problems)

    def test_tax_year(self):
        self.assertEqual(cf.current_tax_year(date(2027, 3, 31)), "2026-27")
        self.assertEqual(cf.current_tax_year(date(2027, 4, 1)), "2027-28")


class TestDemo(unittest.TestCase):
    def test_svg_is_valid_and_keeps_columns(self):
        import xml.etree.ElementTree as ET
        svg = md.build([("Q & A?", "python3 x.py --a 1", ["Broker   Total", "Dhan  <₹1>"])])
        root = ET.fromstring(svg)
        self.assertTrue(root.tag.endswith("svg"))
        self.assertIn("Broker   Total", svg)       # spaces survive as NBSP
        self.assertIn("&lt;₹1&gt;", svg)

    def test_every_scene_command_runs(self):
        for _, cmd, _ in md.SCENES:
            with self.subTest(cmd=cmd.split()[1]):
                self.assertTrue(md.run(cmd))


class TestInstallSkills(unittest.TestCase):
    def test_installs_full_pack_and_resolves_sibling_script(self):
        with tempfile.TemporaryDirectory(prefix="skill workspace ") as directory:
            workspace = pathlib.Path(directory)
            destination = workspace / ".agents" / "skills"
            other_skill = destination / "other-skill" / "SKILL.md"
            other_skill.parent.mkdir(parents=True)
            other_skill.write_text("Keep this skill", encoding="utf-8")

            subprocess.run([sys.executable, ROOT / "tools" / "install_skills.py", workspace],
                           check=True, capture_output=True)

            expected = {path.parent.name for path in (ROOT / "skills").glob("*/SKILL.md")}
            installed = {path.parent.name for path in destination.glob("*/SKILL.md")}
            self.assertEqual(installed, expected | {"other-skill"})
            self.assertEqual(other_skill.read_text(encoding="utf-8"), "Keep this skill")

            result = subprocess.run(
                [sys.executable, "-X", "utf8", "../technical-analysis/scripts/ta.py", "divergence",
                 "--csv", ROOT / "examples" / "sample_ohlcv.csv", "--json"],
                cwd=destination / "rsi-divergence", check=True, capture_output=True,
            )
            self.assertIsInstance(json.loads(result.stdout), list)

    def test_conflict_keeps_existing_skill_and_skips_pack(self):
        with tempfile.TemporaryDirectory() as directory:
            workspace = pathlib.Path(directory)
            destination = workspace / ".agents" / "skills"
            existing = destination / "trading-costs" / "SKILL.md"
            existing.parent.mkdir(parents=True)
            existing.write_text("Custom instructions", encoding="utf-8")

            result = subprocess.run([sys.executable, ROOT / "tools" / "install_skills.py", workspace],
                                    capture_output=True)

            self.assertEqual(result.returncode, 1)
            self.assertIn(b"trading-costs", result.stderr)
            self.assertEqual(list(destination.iterdir()), [existing.parent])
            self.assertEqual(existing.read_text(encoding="utf-8"), "Custom instructions")


if __name__ == "__main__":
    unittest.main()
