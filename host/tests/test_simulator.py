import unittest

from drivewise.engine import Engine
from drivewise.providers.simulator import Simulator, SimulatedSource

EXPECT = {"overheat": ("COOLANT_OVERHEAT", 3), "oil": ("OIL_PRESSURE_LOW", 3), "battery": ("BATTERY_LOW", 3),
          "misfire": ("ENGINE_MISFIRE", 3), "tyre": ("TYRE_PRESSURE_LOW", 2), "fuel": ("FUEL_LOW", 2),
          "sensorfault": ("SENSOR_FAULT", 1)}


def run(sim, eng, frames):
    for _ in range(frames):
        eng.step(sim.step())


class SimulatorTests(unittest.TestCase):
    def test_deterministic_for_a_seed(self):
        a, b = Simulator(seed=7), Simulator(seed=7)
        self.assertEqual([a.step() for _ in range(200)], [b.step() for _ in range(200)])

    def test_normal_operation_stays_quiet(self):
        sim = Simulator(); eng = Engine(sim.spec); run(sim, eng, 6000)      # 60 simulated seconds
        self.assertEqual(eng.warnings(), [])

    def test_every_scenario_produces_its_alert(self):
        for name, (code, sev) in EXPECT.items():
            with self.subTest(name):
                sim = Simulator(); eng = Engine(sim.spec); sim.set_scenario(name); run(sim, eng, 2500)
                self.assertGreaterEqual(eng.latched[code], sev)

    def test_slow_tyre_leak_stays_non_critical_so_the_garage_path_can_be_demonstrated(self):
        sim = Simulator(); eng = Engine(sim.spec); sim.set_scenario("tyre"); run(sim, eng, 3000)
        self.assertEqual(eng.latched["TYRE_PRESSURE_LOW"], 2)
        self.assertEqual(eng.action(), "DRIVE_TO_GARAGE")

    def test_multi_scenario_raises_several_warnings(self):
        sim = Simulator(); eng = Engine(sim.spec); sim.set_scenario("multi"); run(sim, eng, 2500)
        self.assertGreaterEqual(len(eng.warnings()), 3)

    def test_reset_recovers_to_normal(self):
        sim = Simulator(); eng = Engine(sim.spec); sim.set_scenario("overheat"); run(sim, eng, 2000)
        self.assertEqual(eng.action(), "STOP_SAFELY")
        sim.set_scenario("reset"); run(sim, eng, 300)
        self.assertEqual(eng.warnings(), [])

    def test_unknown_scenario_is_rejected(self):
        self.assertFalse(Simulator().set_scenario("explode"))

    def test_source_is_labelled_simulated_and_has_no_fake_rt_metrics(self):
        src = SimulatedSource(autostart=False); src.advance(10); snap = src.snapshot()
        self.assertEqual(snap.mode, "simulated")
        self.assertIsNone(snap.rt)                      # never invent real-time numbers for simulated data

    def test_source_emits_one_event_per_change(self):
        src = SimulatedSource(autostart=False); src.inject("overheat"); src.advance(1200)
        sevs = [e["sev"] for e in src.events(0) if e["code"] == "COOLANT_OVERHEAT"]
        self.assertEqual(sevs, [1, 2, 3])                       # escalation, each level announced exactly once
        self.assertTrue(all(e["detect_latency_us"] is None for e in src.events(0)))   # not measured in simulation


if __name__ == "__main__":
    unittest.main()
