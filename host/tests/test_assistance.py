import unittest

from drivewise.assistance import Assistance, gate_for
from drivewise.models import Snapshot


def snap(action="NONE", error=None):
    return Snapshot(mode="simulated", action=action, error=error)


class AssistanceTests(unittest.TestCase):
    def test_critical_offers_roadside_help_and_no_garage_routing(self):
        r = Assistance().options(snap("STOP_SAFELY"))
        self.assertEqual((r["gate"], r["options"]), ("stop", []))
        self.assertIn("112", r["roadside"]["message"])

    def test_source_error_fails_closed(self):
        self.assertEqual(gate_for(snap("DRIVE_TO_GARAGE", error="unreachable")), "stop")
        self.assertEqual(Assistance().options(snap("NONE", error="unreachable"))["options"], [])

    def test_warning_level_lists_nearest_garages_sorted(self):
        r = Assistance().options(snap("DRIVE_TO_GARAGE"))
        self.assertEqual(r["gate"], "go")
        kms = [g["km"] for g in r["options"]]
        self.assertEqual((len(kms), kms), (3, sorted(kms)))
        self.assertNotIn("nav_url", r["options"][0])            # no external link until the driver authorises

    def test_all_clear_has_no_suggestions(self):
        self.assertEqual(Assistance().options(snap("NONE"))["options"], [])

    def test_navigation_requires_authorisation_and_is_audited(self):
        a = Assistance(); gid = a.options(snap("DRIVE_TO_GARAGE"))["options"][0]["id"]
        res = a.authorize("navigate", gid, snap("DRIVE_TO_GARAGE"))
        self.assertTrue(res["ok"]); self.assertIn("google.com/maps", res["nav_url"])
        self.assertEqual(a.audit[-1]["allowed"], True)

    def test_navigation_is_refused_if_the_car_became_critical_after_the_list_was_shown(self):
        a = Assistance(); gid = a.options(snap("DRIVE_TO_GARAGE"))["options"][0]["id"]
        res = a.authorize("navigate", gid, snap("STOP_SAFELY"))
        self.assertEqual((res["ok"], res["reason"]), (False, "blocked_by_safety_gate"))
        self.assertNotIn("nav_url", res); self.assertFalse(a.audit[-1]["allowed"])

    def test_booking_allowed_for_non_urgent_but_navigation_is_not(self):
        a = Assistance(); gid = a.options(snap("DRIVE_TO_GARAGE"))["options"][0]["id"]
        self.assertTrue(a.authorize("book", gid, snap("SCHEDULE"))["ok"])
        self.assertFalse(a.authorize("navigate", gid, snap("SCHEDULE"))["ok"])

    def test_unknown_requests_are_rejected(self):
        a = Assistance()
        self.assertFalse(a.authorize("call-tow", "x", snap("DRIVE_TO_GARAGE"))["ok"])
        self.assertFalse(a.authorize("navigate", "no-such-garage", snap("DRIVE_TO_GARAGE"))["ok"])


if __name__ == "__main__":
    unittest.main()
