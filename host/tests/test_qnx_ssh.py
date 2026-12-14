import json, time, unittest

from drivewise.providers.qnx_ssh import QnxSshSource

STATE = {"seq": 5, "uptime_ms": 1, "sensors": {"coolant_c": 118.0}, "warnings": [{"code": "COOLANT_OVERHEAT", "sev": 3}],
         "overall_sev": 3, "action": "STOP_SAFELY", "rt": {"hz": 100, "latency_us_p99": 20}}
EVENT = {"id": 1, "t_ms": 1, "code": "COOLANT_OVERHEAT", "sev": 3, "prev_sev": 0, "action": "STOP_SAFELY", "value": 118.0, "detect_latency_us": 21}


def src():
    return QnxSshSource("qnx-dw", autostart=False)


class SshSourceTests(unittest.TestCase):
    def test_parses_state_and_events_and_dedups_repeated_tails(self):
        s = src()
        s.ingest(json.dumps({**STATE, "seq": 4}))
        for line in [json.dumps(STATE), json.dumps(EVENT), "garbage", "", json.dumps(STATE), json.dumps(EVENT)]:
            s.ingest(line)
        snap = s.snapshot()
        self.assertEqual((snap.mode, snap.action, snap.overall_sev), ("qnx", "STOP_SAFELY", 3))
        self.assertEqual(snap.rt["hz"], 100)
        self.assertEqual(len(s.events(0)), 1)                   # the loop re-sends the tail every cycle
        self.assertEqual(len(s.events(1)), 0)

    def test_no_data_or_stale_data_fails_closed(self):
        s = src()
        self.assertIsNotNone(s.snapshot().error)
        s.ingest(json.dumps({**STATE, "seq": 4}), now=time.time() - 61)
        s.ingest(json.dumps(STATE), now=time.time() - 60)
        self.assertIsNotNone(s.snapshot().error)               # old data is not trusted

    def test_frozen_state_file_is_never_fresh(self):
        s = src()
        s.ingest(json.dumps(STATE), now=time.time() - 60)
        s.ingest(json.dumps(STATE))                             # monitor or sensor process is dead
        self.assertIsNotNone(s.snapshot().error)

    def test_events_survive_a_monitor_restart(self):
        s = src()
        s.ingest(json.dumps({**EVENT, "t_ms": 100}))
        s.ingest(json.dumps({**EVENT, "t_ms": 9000}))           # same id 1 after restart
        self.assertEqual([e["id"] for e in s.events(0)], [1, 2])

    def test_inject_rejects_anything_but_a_plain_scenario_name(self):
        s = src()
        for bad in ("", "x; rm -rf /", "../etc", "Over heat"):
            self.assertFalse(s.inject(bad))


if __name__ == "__main__":
    unittest.main()
