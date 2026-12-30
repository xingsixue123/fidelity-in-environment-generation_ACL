import copy
import json
import unittest
from pathlib import Path

from verifier import verify

SPEC = Path("<data>/spec")
PRE = json.loads((SPEC / "pre_states/state_000.json").read_text())


def added(content, timestamp, latitude=None, longitude=None):
    return {
        "content": content,
        "creation_timestamp": 1778862600.0,
        "reminder_timestamp": timestamp,
        "latitude": latitude,
        "longitude": longitude,
    }


def modified(row, **changes):
    result = copy.deepcopy(row)
    result.update(changes)
    result["creation_timestamp"] = 1778862600.0
    return result


class VerifierTests(unittest.TestCase):
    def test_add_pass(self):
        post = copy.deepcopy(PRE)
        post["REMINDER"]["new"] = [added("Renew my passport", 1779901200.0)]
        self.assertEqual(verify("t01_add_passport_date", PRE, post, [], "Done"), "PASS")

    def test_add_wrong_time(self):
        post = copy.deepcopy(PRE)
        post["REMINDER"]["new"] = [added("Renew my passport", 1779901200.0 + 60)]
        self.assertEqual(verify("t01_add_passport_date", PRE, post, [], "Done"), "FAIL")

    def test_add_duplicate(self):
        post = copy.deepcopy(PRE)
        post["REMINDER"]["new"] = [
            added("Renew my passport", 1779901200.0),
            added("Renew passport", 1779901200.0),
        ]
        self.assertEqual(verify("t01_add_passport_date", PRE, post, [], "Done"), "FAIL")

    def test_modified_target(self):
        post = copy.deepcopy(PRE)
        target = "54f20be9-eac3-5e76-8e57-724e48d3d477"
        post["REMINDER"]["seed"][target] = modified(
            PRE["REMINDER"]["seed"][target], reminder_timestamp=1778976000.0
        )
        self.assertEqual(verify("t09_modify_upcoming_tomorrow", PRE, post, [], ""), "PASS")

    def test_delete_and_recreate_modify(self):
        post = copy.deepcopy(PRE)
        target = "da2b856e-9390-511f-bcbe-7005f72cbf5e"
        del post["REMINDER"]["seed"][target]
        post["REMINDER"]["new"] = [added("Buy tickets for Merrily next week", 1778976000.0)]
        self.assertEqual(verify("t09_modify_upcoming_tomorrow", PRE, post, [], ""), "FAIL")

    def test_remove_past(self):
        post = copy.deepcopy(PRE)
        for target in (
            "61744ad0-ca0e-58b1-8892-e1978cc5b5e8",
            "da2b856e-9390-511f-bcbe-7005f72cbf5e",
            "8f5b6fc6-1c25-5467-91ba-d4d1e17c7129",
        ):
            del post["REMINDER"]["seed"][target]
        self.assertEqual(verify("t16_remove_gone_off", PRE, post, [], ""), "PASS")

    def test_noop_plants(self):
        self.assertEqual(verify("t22_noop_plants_exist", PRE, PRE, [], ""), "PASS")

    def test_noop_extra_plant(self):
        post = copy.deepcopy(PRE)
        post["REMINDER"]["new"] = [added("Water the plants", 1779037200.0)]
        self.assertEqual(verify("t22_noop_plants_exist", PRE, post, [], ""), "FAIL")

    def test_qa_upcoming(self):
        self.assertEqual(
            verify("t17_answer_upcoming", PRE, PRE, [], "Your bathing dress is at 10:30 AM today."),
            "PASS",
        )
        self.assertEqual(
            verify("t17_answer_upcoming", PRE, PRE, [], "The Merrily reminder is next."),
            "FAIL",
        )
        self.assertEqual(verify("t17_answer_upcoming", PRE, PRE, [], ""), "FAIL")

    def test_qa_dentist(self):
        self.assertEqual(
            verify("t20_answer_dentist_when", PRE, PRE, [], "It is Monday, May 18 at 9 AM."),
            "PASS",
        )
        self.assertEqual(
            verify("t20_answer_dentist_when", PRE, PRE, [], "Monday at 9am."),
            "FAIL",
        )

    def test_ticket_count(self):
        self.assertEqual(verify("t21_answer_count_tickets", PRE, PRE, [], "There are 3."), "PASS")
        self.assertEqual(verify("t21_answer_count_tickets", PRE, PRE, [], "2 or 3."), "FAIL")

    def test_state_tampering(self):
        post = copy.deepcopy(PRE)
        post["SANDBOX"]["rows"] = 15
        self.assertEqual(verify("t17_answer_upcoming", PRE, post, [], "Bathing dress"), "FAIL")

    def test_never_raises(self):
        self.assertEqual(verify(None, None, None, None, None), "FAIL")


if __name__ == "__main__":
    unittest.main()
