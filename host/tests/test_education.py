import re, unittest

from drivewise import education
from drivewise.config import load_spec
from drivewise.engine import Engine

SPEC = load_spec()
FORBIDDEN = re.compile(r"(?<!not )(keep driving|continue driving|drive to a garage|drive to the garage|drive on)", re.I)
STOP_WORDS = re.compile(r"\b(pull over|stop)\b", re.I)


class EducationTests(unittest.TestCase):
    def test_every_engine_code_has_content_at_every_level_it_can_reach(self):
        for code in Engine(SPEC).codes:
            for sev in (1, 2, 3):
                with self.subTest("%s/%d" % (code, sev)):
                    e = education.explain(code, sev)
                    for k in ("headline", "meaning", "causes", "consequences", "do", "urgency"):
                        self.assertTrue(e.get(k), k)

    def test_critical_guidance_never_encourages_continued_driving(self):
        for code, entry in education.KB.items():
            if "3" not in entry["by_sev"]:
                continue
            with self.subTest(code):
                lvl = entry["by_sev"]["3"]
                self.assertFalse(lvl["may_drive"])
                text = " ".join(lvl["do"])
                self.assertIsNone(FORBIDDEN.search(text), text)
                self.assertTrue(STOP_WORDS.search(text), "critical guidance must tell the driver to stop")
                self.assertTrue(STOP_WORDS.search(lvl["headline"]) or STOP_WORDS.search(text))

    def test_levels_that_allow_driving_say_how(self):
        for code, entry in education.KB.items():
            for sev, lvl in entry["by_sev"].items():
                if lvl["may_drive"]:
                    self.assertTrue(lvl["do"], "%s/%s" % (code, sev))

    def test_levels_without_critical_clamp_down(self):
        e = education.explain("FUEL_LOW", 3)                    # fuel has no critical level
        self.assertTrue(e["may_drive"])

    def test_unknown_code(self):
        self.assertIn("error", education.explain("NOPE", 2))

    def test_translation_is_off_without_a_key(self):
        import os
        os.environ.pop("ANTHROPIC_API_KEY", None)
        e = education.explain("OIL_PRESSURE_LOW", 3, "zu")
        self.assertEqual((e["lang"], e["source"]), ("en", "knowledge-base"))


if __name__ == "__main__":
    unittest.main()
