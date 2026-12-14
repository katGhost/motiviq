"""The Python engine must pass the exact vectors the C engine passes (spec/vectors.json)."""
import json, os, subprocess, sys, unittest

from drivewise.config import ROOT, SPEC_DIR, load_spec
from drivewise.engine import Engine

V = json.load(open(os.path.join(SPEC_DIR, "vectors.json")))
NOM = load_spec()["nominal"]


def sample(over):
    s = dict(NOM); s.update(over); return s


class Conformance(unittest.TestCase):
    def test_classify_vectors(self):
        e = Engine()
        for v in V["classify"]:
            with self.subTest(v["name"]):
                got = {c: s for c, s in e.classify(sample(v["sample"])).items() if s}
                self.assertEqual(got, v["expect"])

    def test_sequence_vectors(self):
        for v in V["sequences"]:
            with self.subTest(v["name"]):
                e, changes = Engine(), 0
                for step in v["steps"]:
                    for _ in range(step["repeat"]):
                        changes += len(e.step(sample(step["sample"])))
                self.assertEqual({c: s for c, s in e.latched.items() if s}, v["expect_latched"])
                self.assertEqual(changes, v["expect_changes"])

    def test_generated_c_headers_match_spec(self):
        r = subprocess.run([sys.executable, os.path.join(ROOT, "tools", "gen_c.py"), "--check"], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)


if __name__ == "__main__":
    unittest.main()
