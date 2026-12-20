"""Tests for voice-gate. Run from the repo folder: python -m unittest discover tests -v"""
import json, os, subprocess, sys, tempfile, unittest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)
import voice_gate as vg  # noqa: E402

def read(path):
    with open(path, encoding="utf-8") as fh:
        return fh.read()


SAMPLES = os.path.join(HERE, "samples")
EXPECTED = json.loads(read(os.path.join(HERE, "expected.json")))
PUBLIC = json.loads(read(os.path.join(ROOT, "data", "public-profile.json")))


def run_cli(*args):
    p = subprocess.run([sys.executable, os.path.join(ROOT, "voice_gate.py")] + list(args),
                       capture_output=True, text=True, encoding="utf-8")
    return p.returncode, p.stdout


class SamplesPublicOnly(unittest.TestCase):
    """The three sample drafts, checked without a personal baseline, must match expected.json."""

    def test_samples(self):
        for name, exp in EXPECTED.items():
            with self.subTest(sample=name):
                text = read(os.path.join(SAMPLES, name))
                r = vg.check(text, exp["voice"], None, PUBLIC, set())
                self.assertEqual(r["pass"], exp["pass"], json.dumps(r, indent=1))
                for k in exp.get("must_flag", []):
                    self.assertTrue(r[k], "%s should have %s findings" % (name, k))
                for k in exp.get("must_not_flag", []):
                    self.assertFalse(r[k], "%s should have no %s findings" % (name, k))

    def test_cli_exit_codes(self):
        for name, exp in EXPECTED.items():
            with self.subTest(sample=name):
                code, out = run_cli("check", os.path.join(SAMPLES, name), "--voice", exp["voice"], "--public-only")
                self.assertEqual(code, exp["exit"], out)
                self.assertIn("PASS" if exp["pass"] else "FIX THESE", out)


class BuildRoundTrip(unittest.TestCase):
    """build reads .txt and .eml, strips quoted replies, and the check uses the result."""

    def test_build_and_check(self):
        with tempfile.TemporaryDirectory() as tmp:
            prof_path = os.path.join(tmp, "profile.json")
            code, out = run_cli("build", "--writing", os.path.join(HERE, "fixtures", "writing"),
                                "--profile", prof_path, "--min-texts", "3", "--signoff", "Writer")
            self.assertEqual(code, 0, out)
            prof = json.loads(read(prof_path))
            self.assertEqual(prof["texts"], 7)
            self.assertIn("casual", prof["voices"])
            self.assertIn("business", prof["voices"])
            self.assertNotIn("burgers", prof["vocab"], "quoted reply text should be stripped from .eml files")
            ai = vg.check(read(os.path.join(SAMPLES, "fail_ai.txt")), "business", prof, PUBLIC, set())
            self.assertFalse(ai["pass"])
            human = vg.check(read(os.path.join(SAMPLES, "pass_human.txt")), "business", prof, PUBLIC, set())
            self.assertFalse(human["hard"] or human["structure"], json.dumps(human, indent=1))


class Pieces(unittest.TestCase):
    def test_links_and_known_terms_skipped(self):
        text = ("Schedule a time at https://example.org/calendar-booking-page or write to the office. "
                "We cover optometry practices.")
        r = vg.check(text, "casual", None, PUBLIC, {"optometry"})
        self.assertFalse([w for w in r["words"] if w["word"] in ("optometry", "calendar-booking-page")], r["words"])

    def test_one_dash_is_ordinary(self):
        base = read(os.path.join(SAMPLES, "pass_human.txt"))
        r = vg.check(base.replace("this morning and", "this morning \u2014 and", 1), "business", None, PUBLIC, set())
        self.assertFalse(r["structure"])

    def test_public_profile_has_no_private_sources(self):
        self.assertEqual(set(PUBLIC["sources"]), {"wikitext_103", "stackexchange_pre2022"})
        self.assertEqual(PUBLIC["sources"]["stackexchange_pre2022"]["created_before"], "2022-11-01")


if __name__ == "__main__":
    unittest.main()
