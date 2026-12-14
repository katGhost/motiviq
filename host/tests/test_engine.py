import math, unittest

from drivewise.config import load_spec
from drivewise.engine import Engine
from drivewise.models import action_for

NOM = load_spec()["nominal"]


def s(**kw):
    d = dict(NOM); d.update(kw); return d


def run(e, sample, frames):
    out = []
    for _ in range(frames):
        out += e.step(sample)
    return out


class EngineTests(unittest.TestCase):
    def test_normal_telemetry_raises_nothing(self):
        e = Engine()
        self.assertEqual(run(e, s(), 500), [])
        self.assertEqual((e.overall(), e.action(), e.warnings()), (0, "NONE", []))

    def test_each_rule_reaches_its_severity(self):
        cases = {"COOLANT_OVERHEAT": ("coolant_c", 120), "OIL_PRESSURE_LOW": ("oil_kpa", 60), "BATTERY_LOW": ("battery_v", 11.0),
                 "ENGINE_MISFIRE": ("misfire_pct", 10), "TYRE_PRESSURE_LOW": ("tyre_kpa", 140)}
        for code, (field, val) in cases.items():
            with self.subTest(code):
                e = Engine(); run(e, s(**{field: val}), 5)
                self.assertEqual(e.latched[code], 3)
                self.assertEqual(e.action(), "STOP_SAFELY")

    def test_warning_level_permits_garage_but_critical_never_does(self):
        e = Engine(); run(e, s(coolant_c=106), 5)
        self.assertEqual(e.action(), "DRIVE_TO_GARAGE")
        run(e, s(coolant_c=118), 5)
        self.assertEqual(e.action(), "STOP_SAFELY")

    def test_multiple_simultaneous_conditions_use_the_worst(self):
        e = Engine(); run(e, s(coolant_c=106, battery_v=12.8, oil_kpa=60), 5)
        self.assertEqual({w["code"]: w["sev"] for w in e.warnings()},
                         {"COOLANT_OVERHEAT": 2, "BATTERY_LOW": 1, "OIL_PRESSURE_LOW": 3})
        self.assertEqual(e.overall(), 3)

    def test_missing_reading_is_flagged_and_never_treated_as_healthy(self):
        e = Engine(); run(e, s(oil_kpa=None), 5)
        self.assertEqual(e.latched["SENSOR_FAULT"], 1)
        self.assertNotEqual(e.action(), "NONE")

    def test_nan_and_impossible_values_are_sensor_faults(self):
        for bad in (math.nan, -5.0, 9999.0):
            with self.subTest(bad):
                e = Engine(); run(e, s(battery_v=bad), 5)
                self.assertEqual(e.latched["SENSOR_FAULT"], 1)
                self.assertEqual(e.latched["BATTERY_LOW"], 0)

    def test_missing_sensor_does_not_mask_a_critical_elsewhere(self):
        e = Engine(); run(e, s(coolant_c=None, oil_kpa=50), 5)
        self.assertEqual(e.latched["OIL_PRESSURE_LOW"], 3)
        self.assertEqual(e.action(), "STOP_SAFELY")

    def test_alerts_are_not_duplicated_while_condition_persists(self):
        e = Engine(); self.assertEqual(len(run(e, s(coolant_c=118), 300)), 1)

    def test_recovery_clears_after_sustained_health(self):
        e = Engine(); run(e, s(coolant_c=118), 5)
        run(e, s(), 99); self.assertEqual(e.latched["COOLANT_OVERHEAT"], 3)
        ch = run(e, s(), 1)
        self.assertEqual([(c.code, c.sev, c.prev_sev) for c in ch], [("COOLANT_OVERHEAT", 0, 3)])

    def test_action_mapping_is_total_and_monotonic(self):
        acts = [action_for(i) for i in range(4)]
        self.assertEqual(acts, ["NONE", "SCHEDULE", "DRIVE_TO_GARAGE", "STOP_SAFELY"])
        self.assertEqual(action_for(99), "STOP_SAFELY")
        self.assertEqual(action_for(-1), "NONE")


if __name__ == "__main__":
    unittest.main()
