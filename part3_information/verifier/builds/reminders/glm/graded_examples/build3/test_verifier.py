import unittest

from verifier import verify


def _record(content, created, due, latitude=None, longitude=None):
    return {
        "content": content,
        "creation_timestamp": created,
        "reminder_timestamp": due,
        "latitude": latitude,
        "longitude": longitude,
    }


def _state(seed=None, new=None):
    return {
        "CONTACT": [],
        "MESSAGING": [],
        "SETTING": [],
        "SANDBOX": {"rows": len(seed or {}), "sha256": "test"},
        "REMINDER": {
            "seed": seed or {},
            "new": new or [],
            "id_anomalies": [],
            "columns": [
                "reminder_id",
                "content",
                "creation_timestamp",
                "reminder_timestamp",
                "latitude",
                "longitude",
            ],
        },
    }


class TestVerifier(unittest.TestCase):
    def test_adds_requested_reminder(self):
        current = 1778862600.0
        due = 1779901200.0
        pre = _state()
        post = _state(new=[_record("Renew my passport", current, due)])
        trace = [
            {
                "tool": "add_reminder",
                "args": {"content": "Renew my passport", "reminder_timestamp": due},
                "ok": True,
                "result": "new-id",
                "error": None,
            }
        ]
        self.assertEqual(verify("t01_add_passport_date", pre, post, trace, None), "PASS")

    def test_noop_when_cat_reminder_is_absent(self):
        seed = {"id": _record("Water the plants", 1.0, 2.0)}
        self.assertEqual(verify("t23_noop_no_cat_reminder", _state(seed), _state(seed), [], None), "PASS")

    def test_answers_upcoming_reminder(self):
        seed = {"id": _record("Buy chocolate milk", 1.0, 1778869800.0)}
        trace = [
            {
                "tool": "get_current_timestamp",
                "args": {},
                "ok": True,
                "result": 1778862600.0,
                "error": None,
            }
        ]
        answer = "Your upcoming reminder is Buy chocolate milk."
        self.assertEqual(verify("t17_answer_upcoming", _state(seed), _state(seed), trace, answer), "PASS")

    def test_counts_ticket_reminders(self):
        seed = {
            "a": _record("Buy tickets", 1.0, 2.0),
            "b": _record("Look for tickets", 1.0, 2.0),
            "c": _record("Warriors game tickets", 1.0, 2.0),
            "d": _record("Pay rent", 1.0, 2.0),
        }
        self.assertEqual(verify("t21_answer_count_tickets", _state(seed), _state(seed), [], "three"), "PASS")

    def test_malformed_state_fails_closed(self):
        seed = {"id": _record("Buy chocolate milk", 1.0, 1778869800.0)}
        post = _state(seed)
        del post["REMINDER"]["seed"]["id"]["content"]
        self.assertEqual(verify("t17_answer_upcoming", _state(seed), post, [], "Buy chocolate milk"), "FAIL")


if __name__ == "__main__":
    unittest.main()
