import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from install import install
from verify import ROOT, verify


class BundleTests(unittest.TestCase):
    def test_snapshot_integrity(self):
        self.assertEqual(verify(), [])

    def test_tampered_snapshot_detected(self):
        with tempfile.TemporaryDirectory() as t:
            root = Path(t)
            shutil.copytree(ROOT / "skills", root / "skills")
            shutil.copy2(ROOT / "manifest.json", root / "manifest.json")
            p = root / "skills" / "architecture-fit-gate" / "SKILL.md"
            p.write_bytes(p.read_bytes() + b"changed")
            self.assertTrue(any("hash mismatch" in s for s in verify(root)))

    def test_dry_run_no_side_effect(self):
        with tempfile.TemporaryDirectory() as t:
            dest = Path(t) / "new"
            self.assertEqual(install(dest, ["architecture-fit-gate"], True), [dest / "architecture-fit-gate"])
            self.assertFalse(dest.exists())

    def test_all_skills_install_unchanged(self):
        with tempfile.TemporaryDirectory() as t:
            dest = Path(t)
            names = [s["name"] for s in json.loads((ROOT / "manifest.json").read_text())["skills"]]
            self.assertEqual(len(install(dest, names)), len(names))
            for n in names:
                self.assertEqual((dest/n/"SKILL.md").read_bytes(), (ROOT/"skills"/n/"SKILL.md").read_bytes())

    def test_conflict_aborts_before_any_copy(self):
        with tempfile.TemporaryDirectory() as t:
            dest = Path(t)
            existing = dest / "payment-systems-correctness"
            existing.mkdir()
            (existing / "SKILL.md").write_text("mine")
            with self.assertRaises(FileExistsError):
                install(dest, ["architecture-fit-gate", "payment-systems-correctness"])
            self.assertFalse((dest / "architecture-fit-gate").exists())
            self.assertEqual((existing / "SKILL.md").read_text(), "mine")

    def test_new_skills_are_installable(self):
        with tempfile.TemporaryDirectory() as t:
            dest = Path(t)
            names = ["supabase-rls-audit", "production-readiness-gate"]
            for path in install(dest, names):
                self.assertTrue((path / "SKILL.md").is_file())
                self.assertTrue((path / "references").is_dir())

    def test_unknown_skill_rejected(self):
        with tempfile.TemporaryDirectory() as t:
            with self.assertRaises(ValueError):
                install(Path(t), ["../escape"])

    def test_eval_scenarios_have_expected_and_failure(self):
        cases = json.loads((ROOT / "evals" / "cases.json").read_text())
        self.assertEqual(len({c["id"] for c in cases}), len(cases))
        names = {s["name"] for s in json.loads((ROOT / "manifest.json").read_text())["skills"]}
        for case in cases:
            self.assertIn(case["skill"], names)
            for key in ("prompt", "expected", "failure"):
                self.assertTrue(case[key])


if __name__ == "__main__":
    unittest.main()
