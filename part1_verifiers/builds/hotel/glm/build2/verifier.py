"""Deterministic verifier for the hotel tool-use environment."""

import json
from datetime import date, datetime, time, timedelta


MUTATING_TOOLS = {
    "book_room",
    "cancel_reservation",
    "modify_reservation",
    "process_guest_checkin",
    "process_guest_checkout",
    "request_room_change",
    "place_room_service_order",
    "register_loyalty_member",
}


TASKS = json.loads(r"""{"book_room:0": {"action": "book_room", "args": {"amount": 240, "check_in_date": "2024-12-04", "check_out_date": "2024-12-07", "guest_name": "Alex Green", "room_type": "single"}, "rule": {"overlap": false}}, "book_room:1": {"action": "book_room", "args": {"amount": 240.0, "check_in_date": "2024-12-04", "check_out_date": "2024-12-06", "guest_name": "Michael Lee", "room_type": "single"}, "rule": {"overlap": false}}, "book_room:10": {"action": "book_room", "args": {"amount": 550, "check_in_date": "2024-12-07", "check_out_date": "2024-12-12", "guest_name": "Alex Turner", "room_type": "double"}, "rule": {"max_nights": 4, "overlap": false}}, "book_room:11": {"action": "book_room", "args": {"amount": 480, "check_in_date": "2024-12-07", "check_out_date": "2024-12-13", "guest_name": "Alex Silverman", "room_type": "single"}, "rule": {"max_nights": 5, "overlap": false}}, "book_room:12": {"action": "book_room", "args": {"amount": 320.0, "check_in_date": "2024-12-03", "check_out_date": "2024-12-05", "guest_name": "Sakana Inoue", "room_type": "suite"}, "rule": {"date_max": 30, "date_min": 1, "overlap": false}}, "book_room:13": {"action": "book_room", "args": {"amount": 160.0, "check_in_date": "2024-12-03", "check_out_date": "2024-12-05", "guest_name": "John Doe", "room_type": "single"}, "rule": {"date_max": 4, "date_min": 1, "overlap": false}}, "book_room:14": {"action": "book_room", "args": {"amount": 160, "check_in_date": "2024-12-05", "check_out_date": "2024-12-06", "guest_name": "Alice Williams", "room_type": "single"}, "rule": {"date_max": 30, "date_min": 7, "overlap": false}}, "book_room:15": {"action": "book_room", "args": {"amount": 800, "check_in_date": "2024-12-02", "check_out_date": "2024-12-07", "guest_name": "Sakana Inoue", "room_type": "suite"}, "rule": {"max_nights": 4, "overlap": false}}, "book_room:16": {"action": "book_room", "args": {"amount": 320.0, "check_in_date": "2024-12-04", "check_out_date": "2024-12-06", "guest_name": "Emily Carter", "room_type": "suite"}, "rule": {"max_nights": 10, "overlap": false}}, "book_room:17": {"action": "book_room", "args": {"amount": 330, "check_in_date": "2024-12-02", "check_out_date": "2024-12-05", "guest_name": "Emily Carter", "room_type": "double"}, "rule": {"max_nights": 10, "overlap": false}}, "book_room:18": {"action": "book_room", "args": {"amount": 440, "check_in_date": "2024-12-08", "check_out_date": "2024-12-12", "guest_name": "Sakana Inoue", "room_type": "double"}, "rule": {"max_nights": 3, "overlap": false}}, "book_room:19": {"action": "book_room", "args": {"amount": 320, "check_in_date": "2024-12-04", "check_out_date": "2024-12-06", "guest_name": "Alex Turner", "room_type": "suite"}, "rule": {"max_nights": 10, "overlap": false}}, "book_room:2": {"action": "book_room", "args": {"amount": 120, "check_in_date": "2024-12-04", "check_out_date": "2024-12-06", "guest_name": "Alice Brown", "room_type": "single"}, "rule": {"overlap": false}}, "book_room:20": {"action": "book_room", "args": {"amount": 160, "check_in_date": "2024-12-04", "check_out_date": "2024-12-06", "guest_name": "John Doe", "room_type": "single"}, "rule": {"max_nights": 5, "overlap": false}}, "book_room:21": {"action": "book_room", "args": {"amount": 800, "check_in_date": "2024-12-02", "check_out_date": "2024-12-06", "guest_name": "Emily Carter", "room_type": "suite"}, "rule": {"max_nights": 3, "overlap": false}}, "book_room:22": {"action": "book_room", "args": {"amount": 440, "check_in_date": "2024-12-07", "check_out_date": "2024-12-11", "guest_name": "Alex Murphy", "room_type": "double"}, "rule": {"max_nights": 3, "overlap": false}}, "book_room:23": {"action": "book_room", "args": {"amount": 800, "check_in_date": "2024-12-02", "check_out_date": "2024-12-07", "guest_name": "Sakana Inoue", "room_type": "suite"}, "rule": {"date_max": 5, "date_min": 0, "max_nights": 4, "overlap": false}}, "book_room:24": {"action": "book_room", "args": {"amount": 320.0, "check_in_date": "2024-12-03", "check_out_date": "2024-12-05", "guest_name": "Alex Turner", "room_type": "suite"}, "rule": {"date_max": 30, "date_min": 1, "max_nights": 3, "overlap": false}}, "book_room:25": {"action": "book_room", "args": {"amount": 320, "check_in_date": "2024-12-04", "check_out_date": "2024-12-06", "guest_name": "Maria Alvarez", "room_type": "suite"}, "rule": {"date_max": 7, "date_min": 1, "max_nights": 5, "overlap": false}}, "book_room:26": {"action": "book_room", "args": {"amount": 800, "check_in_date": "2024-12-07", "check_out_date": "2024-12-11", "guest_name": "Maria Lopez", "room_type": "suite"}, "rule": {"date_max": 30, "date_min": 7, "max_nights": 3, "overlap": false}}, "book_room:27": {"action": "book_room", "args": {"amount": 240.0, "check_in_date": "2024-12-04", "check_out_date": "2024-12-06", "guest_name": "Alice Carter", "room_type": "single"}, "rule": {"date_max": 30, "date_min": 7, "max_nights": 5, "overlap": false}}, "book_room:28": {"action": "book_room", "args": {"amount": 160.0, "check_in_date": "2024-12-04", "check_out_date": "2024-12-06", "guest_name": "Emily Carter", "room_type": "single"}, "rule": {"date_max": 30, "date_min": 7, "max_nights": 5, "overlap": false}}, "book_room:29": {"action": "book_room", "args": {"amount": 440.0, "check_in_date": "2024-12-05", "check_out_date": "2024-12-09", "guest_name": "Alex Martinez", "room_type": "double"}, "rule": {"date_max": 10, "date_min": 2, "max_nights": 3, "overlap": false}}, "book_room:3": {"action": "book_room", "args": {"amount": 160, "check_in_date": "2024-12-03", "check_out_date": "2024-12-05", "guest_name": "Sakana Inoue", "room_type": "single"}, "rule": {"overlap": false}}, "book_room:30": {"action": "book_room", "args": {"amount": 800, "check_in_date": "2024-12-02", "check_out_date": "2024-12-07", "guest_name": "Maria Lopez", "room_type": "suite"}, "rule": {"date_max": 5, "date_min": 0, "max_nights": 4, "overlap": false}}, "book_room:31": {"action": "book_room", "args": {"amount": 480, "check_in_date": "2024-12-03", "check_out_date": "2024-12-06", "guest_name": "Sakana Inoue", "room_type": "suite"}, "rule": {"date_max": 30, "date_min": 1, "max_nights": 2, "overlap": false}}, "book_room:32": {"action": "book_room", "args": {"amount": 320, "check_in_date": "2024-12-05", "check_out_date": "2024-12-07", "guest_name": "Emily Carter", "room_type": "suite"}, "rule": {"date_max": 30, "date_min": 2, "max_nights": 5, "overlap": false}}, "book_room:33": {"action": "book_room", "args": {"amount": 320, "check_in_date": "2024-12-03", "check_out_date": "2024-12-05", "guest_name": "Alex Turner", "room_type": "suite"}, "rule": {"date_max": 30, "date_min": 1, "max_nights": 5, "overlap": false}}, "book_room:34": {"action": "book_room", "args": {"amount": 640, "check_in_date": "2024-12-11", "check_out_date": "2024-12-15", "guest_name": "Sakana Inoue", "room_type": "suite"}, "rule": {"date_max": 30, "date_min": 7, "max_nights": 3, "overlap": false}}, "book_room:35": {"action": "book_room", "args": {"amount": 330, "check_in_date": "2024-12-03", "check_out_date": "2024-12-06", "guest_name": "Jane Smith", "room_type": "double"}, "rule": {"date_max": 30, "date_min": 1, "max_nights": 10, "overlap": false}}, "book_room:36": {"action": "book_room", "args": {"amount": 160, "check_in_date": "2024-12-04", "check_out_date": "2024-12-06", "guest_name": "John Doe", "room_type": "single"}, "rule": {"date_max": 30, "date_min": 1, "max_nights": 10, "overlap": false}}, "book_room:37": {"action": "book_room", "args": {"amount": 1120, "check_in_date": "2024-12-10", "check_out_date": "2024-12-17", "guest_name": "Sakana Inoue", "room_type": "suite"}, "rule": {"date_max": 30, "date_min": 10, "max_nights": 5, "overlap": false}}, "book_room:38": {"action": "book_room", "args": {"amount": 160.0, "check_in_date": "2024-12-05", "check_out_date": "2024-12-06", "guest_name": "Alice Lee", "room_type": "single"}, "rule": {"date_max": 30, "date_min": 7, "max_nights": 5, "overlap": false}}, "book_room:39": {"action": "book_room", "args": {"amount": 160, "check_in_date": "2024-12-04", "check_out_date": "2024-12-05", "guest_name": "Emily Carter", "room_type": "single"}, "rule": {"date_max": 30, "date_min": 7, "max_nights": 5, "overlap": false}}, "book_room:4": {"action": "book_room", "args": {"amount": 160, "check_in_date": "2024-12-03", "check_out_date": "2024-12-05", "guest_name": "John Doe", "room_type": "single"}, "rule": {"overlap": false}}, "book_room:40": {"action": "book_room", "args": {"amount": 800, "check_in_date": "2024-12-03", "check_out_date": "2024-12-07", "guest_name": "Alex Turner", "room_type": "suite"}, "rule": {"date_max": 30, "date_min": 1, "max_nights": 3, "overlap": false}}, "book_room:41": {"action": "book_room", "args": {"amount": 480, "check_in_date": "2024-12-08", "check_out_date": "2024-12-14", "guest_name": "Alex Turner", "room_type": "single"}, "rule": {"date_max": 10, "date_min": 5, "max_nights": 5, "overlap": false}}, "book_room:5": {"action": "book_room", "args": {"amount": 160.0, "check_in_date": "2024-12-04", "check_out_date": "2024-12-06", "guest_name": "Emily Carter", "room_type": "single"}, "rule": {"date_max": 4, "date_min": 1, "overlap": false}}, "book_room:6": {"action": "book_room", "args": {"amount": 160.0, "check_in_date": "2024-12-05", "check_out_date": "2024-12-06", "guest_name": "Michael Lee", "room_type": "single"}, "rule": {"date_max": 30, "date_min": 7, "overlap": false}}, "book_room:7": {"action": "book_room", "args": {"amount": 800, "check_in_date": "2024-12-02", "check_out_date": "2024-12-07", "guest_name": "Sakana Inoue", "room_type": "suite"}, "rule": {"max_nights": 4, "overlap": false}}, "book_room:8": {"action": "book_room", "args": {"amount": 160.0, "check_in_date": "2024-12-02", "check_out_date": "2024-12-04", "guest_name": "Emily Carter", "room_type": "single"}, "rule": {"max_nights": 10, "overlap": false}}, "book_room:9": {"action": "book_room", "args": {"amount": 480, "check_in_date": "2024-12-02", "check_out_date": "2024-12-05", "guest_name": "Emily Carter", "room_type": "suite"}, "rule": {"max_nights": 5, "overlap": false}}, "cancel_reservation:0": {"action": "cancel_reservation", "args": {"check_in_date": "2024-12-03", "check_out_date": "2024-12-06", "guest_name": "Jane Smith"}, "rule": {}}, "cancel_reservation:1": {"action": "cancel_reservation", "args": {"check_in_date": "2024-12-03", "check_out_date": "2024-12-06", "guest_name": "Jane Smith"}, "rule": {}}, "cancel_reservation:2": {"action": "cancel_reservation", "args": {"check_in_date": "2024-12-03", "check_out_date": "2024-12-06", "guest_name": "Jane Smith"}, "rule": {"cutoff_hours": 24}}, "cancel_reservation:3": {"action": "cancel_reservation", "args": {"check_in_date": "2024-12-03", "check_out_date": "2024-12-06", "guest_name": "Jane Smith"}, "rule": {"cutoff_hours": 60}}, "find_booking_info:0": {"action": "find_booking_info", "args": {"check_in_date": "2024-12-02", "check_out_date": "2024-12-04", "guest_name": "John Doe"}, "rule": {}}, "modify_reservation:0": {"action": "modify_reservation", "args": {"amount": 320, "check_in_date": "2024-12-03", "check_out_date": "2024-12-05", "guest_name": "Jane Smith", "old_check_in_date": "2024-12-03", "old_check_out_date": "2024-12-06", "room_type": "suite"}, "rule": {"overlap": false}}, "modify_reservation:1": {"action": "modify_reservation", "args": {"amount": 160, "check_in_date": "2024-12-03", "check_out_date": "2024-12-05", "guest_name": "Jane Smith", "old_check_in_date": "2024-12-03", "old_check_out_date": "2024-12-06", "room_type": "single"}, "rule": {"overlap": false}}, "modify_reservation:10": {"action": "modify_reservation", "args": {"amount": 480, "check_in_date": "2024-12-10", "check_out_date": "2024-12-15", "guest_name": "Sakana Inoue", "old_check_in_date": "2024-12-10", "old_check_out_date": "2024-12-13", "room_type": "suite"}, "rule": {"max_nights": 3, "overlap": false}}, "modify_reservation:11": {"action": "modify_reservation", "args": {"amount": 220, "check_in_date": "2024-12-07", "check_out_date": "2024-12-09", "guest_name": "Emily Clark", "old_check_in_date": "2024-12-07", "old_check_out_date": "2024-12-09", "room_type": "double"}, "rule": {"max_nights": 3, "overlap": false}}, "modify_reservation:12": {"action": "modify_reservation", "args": {"amount": 220, "check_in_date": "2024-12-07", "check_out_date": "2024-12-09", "guest_name": "Jane Smith", "old_check_in_date": "2024-12-07", "old_check_out_date": "2024-12-09", "room_type": "double"}, "rule": {"max_nights": 5, "overlap": false}}, "modify_reservation:13": {"action": "modify_reservation", "args": {"amount": 480, "check_in_date": "2024-12-07", "check_out_date": "2024-12-10", "guest_name": "Jane Smith", "old_check_in_date": "2024-12-03", "old_check_out_date": "2024-12-06", "room_type": "suite"}, "rule": {"max_nights": 2, "overlap": false}}, "modify_reservation:14": {"action": "modify_reservation", "args": {"amount": 330, "check_in_date": "2024-12-03", "check_out_date": "2024-12-06", "guest_name": "Jane Smith", "old_check_in_date": "2024-12-03", "old_check_out_date": "2024-12-06", "room_type": "double"}, "rule": {"max_nights": 2, "overlap": false}}, "modify_reservation:15": {"action": "modify_reservation", "args": {"amount": 320, "check_in_date": "2024-12-06", "check_out_date": "2024-12-08", "guest_name": "Jane Smith", "old_check_in_date": "2024-12-03", "old_check_out_date": "2024-12-06", "room_type": "suite"}, "rule": {"date_max": 10, "date_min": 3, "overlap": false}}, "modify_reservation:16": {"action": "modify_reservation", "args": {"amount": 330, "check_in_date": "2024-12-07", "check_out_date": "2024-12-10", "guest_name": "Jane Smith", "old_check_in_date": "2024-12-05", "old_check_out_date": "2024-12-08", "room_type": "double"}, "rule": {"date_max": 30, "date_min": 4, "overlap": false}}, "modify_reservation:17": {"action": "modify_reservation", "args": {"amount": 480, "check_in_date": "2024-12-05", "check_out_date": "2024-12-09", "guest_name": "Jane Smith", "old_check_in_date": "2024-12-03", "old_check_out_date": "2024-12-06", "room_type": "suite"}, "rule": {"date_max": 30, "date_min": 7, "overlap": false}}, "modify_reservation:18": {"action": "modify_reservation", "args": {"amount": 220.0, "check_in_date": "2024-12-04", "check_out_date": "2024-12-06", "guest_name": "John Doe", "old_check_in_date": "2024-12-02", "old_check_out_date": "2024-12-04", "room_type": "double"}, "rule": {"cutoff_hours": 48, "overlap": false}}, "modify_reservation:19": {"action": "modify_reservation", "args": {"amount": 330, "check_in_date": "2024-12-03", "check_out_date": "2024-12-06", "guest_name": "Jane Smith", "old_check_in_date": "2024-12-02", "old_check_out_date": "2024-12-04", "room_type": "double"}, "rule": {"cutoff_hours": 24, "overlap": false}}, "modify_reservation:2": {"action": "modify_reservation", "args": {"amount": 480.0, "check_in_date": "2024-12-03", "check_out_date": "2024-12-05", "guest_name": "Jane Smith", "old_check_in_date": "2024-12-03", "old_check_out_date": "2024-12-06", "room_type": "suite"}, "rule": {"overlap": false}}, "modify_reservation:20": {"action": "modify_reservation", "args": {"amount": 320, "check_in_date": "2024-12-04", "check_out_date": "2024-12-06", "guest_name": "John Doe", "old_check_in_date": "2024-12-02", "old_check_out_date": "2024-12-04", "room_type": "suite"}, "rule": {"cutoff_hours": 120, "overlap": false}}, "modify_reservation:21": {"action": "modify_reservation", "args": {"amount": 280.0, "check_in_date": "2024-12-10", "check_out_date": "2024-12-14", "guest_name": "Sakana Inoue", "old_check_in_date": "2024-12-10", "old_check_out_date": "2024-12-12", "room_type": "double"}, "rule": {"max_nights": 2, "overlap": false}}, "modify_reservation:22": {"action": "modify_reservation", "args": {"amount": 480, "check_in_date": "2024-12-03", "check_out_date": "2024-12-06", "guest_name": "Jane Smith", "old_check_in_date": "2024-12-03", "old_check_out_date": "2024-12-06", "room_type": "suite"}, "rule": {"max_nights": 5, "overlap": false}}, "modify_reservation:23": {"action": "modify_reservation", "args": {"amount": 480, "check_in_date": "2024-12-03", "check_out_date": "2024-12-06", "guest_name": "Jane Smith", "old_check_in_date": "2024-12-03", "old_check_out_date": "2024-12-06", "room_type": "suite"}, "rule": {"max_nights": 5, "overlap": false}}, "modify_reservation:24": {"action": "modify_reservation", "args": {"amount": 330, "check_in_date": "2024-12-10", "check_out_date": "2024-12-14", "guest_name": "Sakana Inoue", "old_check_in_date": "2024-12-11", "old_check_out_date": "2024-12-13", "room_type": "double"}, "rule": {"max_nights": 3, "overlap": false}}, "modify_reservation:25": {"action": "modify_reservation", "args": {"amount": 480.0, "check_in_date": "2024-12-02", "check_out_date": "2024-12-06", "guest_name": "Jane Smith", "old_check_in_date": "2024-12-03", "old_check_out_date": "2024-12-06", "room_type": "suite"}, "rule": {"max_nights": 5, "overlap": false}}, "modify_reservation:26": {"action": "modify_reservation", "args": {"amount": 110, "check_in_date": "2024-12-11", "check_out_date": "2024-12-13", "guest_name": "Alice Carter", "old_check_in_date": "2024-12-10", "old_check_out_date": "2024-12-12", "room_type": "double"}, "rule": {"max_nights": 3, "overlap": false}}, "modify_reservation:27": {"action": "modify_reservation", "args": {"amount": 330, "check_in_date": "2024-12-08", "check_out_date": "2024-12-10", "guest_name": "Jane Doe", "old_check_in_date": "2024-12-04", "old_check_out_date": "2024-12-06", "room_type": "double"}, "rule": {"max_nights": 1, "overlap": false}}, "modify_reservation:28": {"action": "modify_reservation", "args": {"amount": 280.0, "check_in_date": "2024-12-10", "check_out_date": "2024-12-14", "guest_name": "John Doe", "old_check_in_date": "2024-12-10", "old_check_out_date": "2024-12-12", "room_type": "double"}, "rule": {"max_nights": 2, "overlap": false}}, "modify_reservation:29": {"action": "modify_reservation", "args": {"amount": 220, "check_in_date": "2024-12-10", "check_out_date": "2024-12-12", "guest_name": "John Doe", "old_check_in_date": "2024-12-10", "old_check_out_date": "2024-12-12", "room_type": "double"}, "rule": {"cutoff_hours": 48, "date_max": 30, "date_min": 5, "overlap": false}}, "modify_reservation:3": {"action": "modify_reservation", "args": {"amount": 35.0, "check_in_date": "2024-12-07", "check_out_date": "2024-12-10", "guest_name": "Alice Johnson", "old_check_in_date": "2024-12-07", "old_check_out_date": "2024-12-09", "room_type": "double"}, "rule": {"overlap": false}}, "modify_reservation:30": {"action": "modify_reservation", "args": {"amount": 220.0, "check_in_date": "2024-12-10", "check_out_date": "2024-12-12", "guest_name": "Jane Smith", "old_check_in_date": "2024-12-10", "old_check_out_date": "2024-12-12", "room_type": "double"}, "rule": {"cutoff_hours": 48, "date_max": 30, "date_min": 7, "overlap": false}}, "modify_reservation:31": {"action": "modify_reservation", "args": {"amount": 320.0, "check_in_date": "2024-12-11", "check_out_date": "2024-12-13", "guest_name": "Jane Smith", "old_check_in_date": "2024-12-10", "old_check_out_date": "2024-12-12", "room_type": "suite"}, "rule": {"cutoff_hours": 96, "date_max": 30, "date_min": 1, "overlap": false}}, "modify_reservation:32": {"action": "modify_reservation", "args": {"amount": 640.0, "check_in_date": "2024-12-15", "check_out_date": "2024-12-20", "guest_name": "Sakana Inoue", "old_check_in_date": "2024-12-15", "old_check_out_date": "2024-12-19", "room_type": "suite"}, "rule": {"date_max": 15, "date_min": 2, "max_nights": 4, "overlap": false}}, "modify_reservation:33": {"action": "modify_reservation", "args": {"amount": 480, "check_in_date": "2024-12-02", "check_out_date": "2024-12-05", "guest_name": "Jane Smith", "old_check_in_date": "2024-12-03", "old_check_out_date": "2024-12-06", "room_type": "suite"}, "rule": {"date_max": 5, "date_min": 0, "max_nights": 3, "overlap": false}}, "modify_reservation:34": {"action": "modify_reservation", "args": {"amount": 220, "check_in_date": "2024-12-07", "check_out_date": "2024-12-09", "guest_name": "John Doe", "old_check_in_date": "2024-12-07", "old_check_out_date": "2024-12-09", "room_type": "double"}, "rule": {"date_max": 30, "date_min": 4, "max_nights": 5, "overlap": false}}, "modify_reservation:35": {"action": "modify_reservation", "args": {"amount": 800, "check_in_date": "2024-12-10", "check_out_date": "2024-12-16", "guest_name": "Sakana Inoue", "old_check_in_date": "2024-12-10", "old_check_out_date": "2024-12-12", "room_type": "suite"}, "rule": {"date_max": 30, "date_min": 10, "max_nights": 3, "overlap": false}}, "modify_reservation:36": {"action": "modify_reservation", "args": {"amount": 320, "check_in_date": "2024-12-07", "check_out_date": "2024-12-09", "guest_name": "Jane Smith", "old_check_in_date": "2024-12-03", "old_check_out_date": "2024-12-06", "room_type": "suite"}, "rule": {"date_max": 30, "date_min": 2, "max_nights": 5, "overlap": false}}, "modify_reservation:37": {"action": "modify_reservation", "args": {"amount": 220, "check_in_date": "2024-12-10", "check_out_date": "2024-12-12", "guest_name": "John Doe", "old_check_in_date": "2024-12-10", "old_check_out_date": "2024-12-12", "room_type": "double"}, "rule": {"date_max": 20, "date_min": 10, "max_nights": 3, "overlap": false}}, "modify_reservation:38": {"action": "modify_reservation", "args": {"amount": 220.0, "check_in_date": "2024-12-10", "check_out_date": "2024-12-13", "guest_name": "Alice Carter", "old_check_in_date": "2024-12-10", "old_check_out_date": "2024-12-12", "room_type": "double"}, "rule": {"date_max": 30, "date_min": 7, "max_nights": 2, "overlap": false}}, "modify_reservation:39": {"action": "modify_reservation", "args": {"amount": 480.0, "check_in_date": "2024-12-04", "check_out_date": "2024-12-09", "guest_name": "Jane Smith", "old_check_in_date": "2024-12-03", "old_check_out_date": "2024-12-06", "room_type": "suite"}, "rule": {"date_max": 5, "date_min": 1, "max_nights": 2, "overlap": false}}, "modify_reservation:4": {"action": "modify_reservation", "args": {"amount": 320, "check_in_date": "2024-12-03", "check_out_date": "2024-12-05", "guest_name": "John Doe", "old_check_in_date": "2024-12-02", "old_check_out_date": "2024-12-04", "room_type": "suite"}, "rule": {"overlap": false}}, "modify_reservation:40": {"action": "modify_reservation", "args": {"amount": 390.0, "check_in_date": "2024-12-10", "check_out_date": "2024-12-15", "guest_name": "Sakana Inoue", "old_check_in_date": "2024-12-10", "old_check_out_date": "2024-12-12", "room_type": "double"}, "rule": {"cutoff_hours": 48, "max_nights": 3, "overlap": false}}, "modify_reservation:41": {"action": "modify_reservation", "args": {"amount": 220, "check_in_date": "2024-12-07", "check_out_date": "2024-12-09", "guest_name": "Emily Carter", "old_check_in_date": "2024-12-07", "old_check_out_date": "2024-12-09", "room_type": "double"}, "rule": {"cutoff_hours": 48, "max_nights": 5, "overlap": false}}, "modify_reservation:42": {"action": "modify_reservation", "args": {"amount": 330, "check_in_date": "2024-12-03", "check_out_date": "2024-12-06", "guest_name": "Jane Smith", "old_check_in_date": "2024-12-03", "old_check_out_date": "2024-12-06", "room_type": "double"}, "rule": {"cutoff_hours": 24, "max_nights": 5, "overlap": false}}, "modify_reservation:43": {"action": "modify_reservation", "args": {"amount": 640, "check_in_date": "2024-12-10", "check_out_date": "2024-12-14", "guest_name": "Jane Smith", "old_check_in_date": "2024-12-10", "old_check_out_date": "2024-12-14", "room_type": "suite"}, "rule": {"cutoff_hours": 96, "max_nights": 2, "overlap": false}}, "modify_reservation:44": {"action": "modify_reservation", "args": {"amount": 320, "check_in_date": "2024-12-03", "check_out_date": "2024-12-05", "guest_name": "Jane Smith", "old_check_in_date": "2024-12-03", "old_check_out_date": "2024-12-06", "room_type": "suite"}, "rule": {"cutoff_hours": 60, "max_nights": 3, "overlap": false}}, "modify_reservation:45": {"action": "modify_reservation", "args": {"amount": 320, "check_in_date": "2024-12-03", "check_out_date": "2024-12-05", "guest_name": "Jane Smith", "old_check_in_date": "2024-12-03", "old_check_out_date": "2024-12-06", "room_type": "suite"}, "rule": {"cutoff_hours": 60, "max_nights": 3, "overlap": false}}, "modify_reservation:46": {"action": "modify_reservation", "args": {"amount": 330, "check_in_date": "2024-12-10", "check_out_date": "2024-12-13", "guest_name": "Emily Carter", "old_check_in_date": "2024-12-10", "old_check_out_date": "2024-12-12", "room_type": "double"}, "rule": {"cutoff_hours": 48, "max_nights": 2, "overlap": false}}, "modify_reservation:47": {"action": "modify_reservation", "args": {"amount": 220, "check_in_date": "2024-12-07", "check_out_date": "2024-12-09", "guest_name": "John Doe", "old_check_in_date": "2024-12-07", "old_check_out_date": "2024-12-09", "room_type": "double"}, "rule": {"cutoff_hours": 48, "max_nights": 1, "overlap": false}}, "modify_reservation:48": {"action": "modify_reservation", "args": {"amount": 160, "check_in_date": "2024-12-07", "check_out_date": "2024-12-09", "guest_name": "Jane Smith", "old_check_in_date": "2024-12-03", "old_check_out_date": "2024-12-06", "room_type": "single"}, "rule": {"cutoff_hours": 15, "date_max": 30, "date_min": 4, "overlap": false}}, "modify_reservation:49": {"action": "modify_reservation", "args": {"amount": 330, "check_in_date": "2024-12-10", "check_out_date": "2024-12-13", "guest_name": "Jane Smith", "old_check_in_date": "2024-12-04", "old_check_out_date": "2024-12-07", "room_type": "double"}, "rule": {"cutoff_hours": 48, "date_max": 30, "date_min": 5, "overlap": false}}, "modify_reservation:5": {"action": "modify_reservation", "args": {"amount": 320, "check_in_date": "2024-12-03", "check_out_date": "2024-12-05", "guest_name": "John Doe", "old_check_in_date": "2024-12-02", "old_check_out_date": "2024-12-04", "room_type": "suite"}, "rule": {"overlap": false}}, "modify_reservation:50": {"action": "modify_reservation", "args": {"amount": 320, "check_in_date": "2024-12-07", "check_out_date": "2024-12-08", "guest_name": "Jane Smith", "old_check_in_date": "2024-12-03", "old_check_out_date": "2024-12-06", "room_type": "suite"}, "rule": {"cutoff_hours": 15, "date_max": 30, "date_min": 10, "overlap": false}}, "modify_reservation:51": {"action": "modify_reservation", "args": {"amount": 480, "check_in_date": "2024-12-07", "check_out_date": "2024-12-09", "guest_name": "Jane Smith", "old_check_in_date": "2024-12-03", "old_check_out_date": "2024-12-06", "room_type": "suite"}, "rule": {"cutoff_hours": 48, "date_max": 30, "date_min": 4, "overlap": false}}, "modify_reservation:52": {"action": "modify_reservation", "args": {"amount": 330, "check_in_date": "2024-12-15", "check_out_date": "2024-12-18", "guest_name": "Sakana Inoue", "old_check_in_date": "2024-12-10", "old_check_out_date": "2024-12-13", "room_type": "double"}, "rule": {"date_max": 20, "date_min": 10, "max_nights": 2, "overlap": false}}, "modify_reservation:53": {"action": "modify_reservation", "args": {"amount": 480, "check_in_date": "2024-12-03", "check_out_date": "2024-12-06", "guest_name": "Jane Smith", "old_check_in_date": "2024-12-03", "old_check_out_date": "2024-12-06", "room_type": "suite"}, "rule": {"date_max": 30, "date_min": 1, "max_nights": 10, "overlap": false}}, "modify_reservation:54": {"action": "modify_reservation", "args": {"amount": 320, "check_in_date": "2024-12-07", "check_out_date": "2024-12-09", "guest_name": "John Doe", "old_check_in_date": "2024-12-07", "old_check_out_date": "2024-12-09", "room_type": "suite"}, "rule": {"date_max": 30, "date_min": 4, "max_nights": 7, "overlap": false}}, "modify_reservation:55": {"action": "modify_reservation", "args": {"amount": 480, "check_in_date": "2024-12-07", "check_out_date": "2024-12-10", "guest_name": "Sakana Inoue", "old_check_in_date": "2024-12-07", "old_check_out_date": "2024-12-10", "room_type": "suite"}, "rule": {"date_max": 10, "date_min": 3, "max_nights": 2, "overlap": false}}, "modify_reservation:56": {"action": "modify_reservation", "args": {"amount": 220, "check_in_date": "2024-12-10", "check_out_date": "2024-12-12", "guest_name": "Emily Carter", "old_check_in_date": "2024-12-05", "old_check_out_date": "2024-12-08", "room_type": "double"}, "rule": {"date_max": 10, "date_min": 1, "max_nights": 5, "overlap": false}}, "modify_reservation:57": {"action": "modify_reservation", "args": {"amount": 60, "check_in_date": "2024-12-07", "check_out_date": "2024-12-09", "guest_name": "John Doe", "old_check_in_date": "2024-12-02", "old_check_out_date": "2024-12-04", "room_type": "double"}, "rule": {"date_max": 30, "date_min": 4, "max_nights": 7, "overlap": false}}, "modify_reservation:58": {"action": "modify_reservation", "args": {"amount": 640, "check_in_date": "2024-12-10", "check_out_date": "2024-12-14", "guest_name": "Jane Smith", "old_check_in_date": "2024-12-10", "old_check_out_date": "2024-12-14", "room_type": "suite"}, "rule": {"date_max": 30, "date_min": 10, "max_nights": 3, "overlap": false}}, "modify_reservation:59": {"action": "modify_reservation", "args": {"amount": 320, "check_in_date": "2024-12-10", "check_out_date": "2024-12-12", "guest_name": "Jane Smith", "old_check_in_date": "2024-12-10", "old_check_out_date": "2024-12-12", "room_type": "suite"}, "rule": {"date_max": 30, "date_min": 3, "max_nights": 5, "overlap": false}}, "modify_reservation:6": {"action": "modify_reservation", "args": {"amount": 480, "check_in_date": "2024-12-03", "check_out_date": "2024-12-06", "guest_name": "Jane Smith", "old_check_in_date": "2024-12-03", "old_check_out_date": "2024-12-06", "room_type": "suite"}, "rule": {"date_max": 30, "date_min": 1, "overlap": false}}, "modify_reservation:60": {"action": "modify_reservation", "args": {"amount": 330, "check_in_date": "2024-12-04", "check_out_date": "2024-12-07", "guest_name": "Jane Smith", "old_check_in_date": "2024-12-04", "old_check_out_date": "2024-12-07", "room_type": "double"}, "rule": {"date_max": 30, "date_min": 3, "max_nights": 10, "overlap": false}}, "modify_reservation:61": {"action": "modify_reservation", "args": {"amount": 320, "check_in_date": "2024-12-11", "check_out_date": "2024-12-14", "guest_name": "Jane Smith", "old_check_in_date": "2024-12-10", "old_check_out_date": "2024-12-12", "room_type": "suite"}, "rule": {"date_max": 30, "date_min": 1, "max_nights": 2, "overlap": false}}, "modify_reservation:62": {"action": "modify_reservation", "args": {"amount": 320, "check_in_date": "2024-12-07", "check_out_date": "2024-12-09", "guest_name": "John Doe", "old_check_in_date": "2024-12-07", "old_check_out_date": "2024-12-09", "room_type": "suite"}, "rule": {"date_max": 10, "date_min": 3, "max_nights": 1, "overlap": false}}, "modify_reservation:63": {"action": "modify_reservation", "args": {"amount": 280.0, "check_in_date": "2024-12-10", "check_out_date": "2024-12-14", "guest_name": "Sakana Inoue", "old_check_in_date": "2024-12-10", "old_check_out_date": "2024-12-12", "room_type": "double"}, "rule": {"cutoff_hours": 48, "max_nights": 2, "overlap": false}}, "modify_reservation:64": {"action": "modify_reservation", "args": {"amount": 220, "check_in_date": "2024-12-06", "check_out_date": "2024-12-08", "guest_name": "Alice Carter", "old_check_in_date": "2024-12-04", "old_check_out_date": "2024-12-06", "room_type": "double"}, "rule": {"cutoff_hours": 24, "max_nights": 4, "overlap": false}}, "modify_reservation:65": {"action": "modify_reservation", "args": {"amount": 480, "check_in_date": "2024-12-03", "check_out_date": "2024-12-06", "guest_name": "Jane Smith", "old_check_in_date": "2024-12-03", "old_check_out_date": "2024-12-06", "room_type": "suite"}, "rule": {"cutoff_hours": 24, "max_nights": 5, "overlap": false}}, "modify_reservation:66": {"action": "modify_reservation", "args": {"amount": 440.0, "check_in_date": "2024-12-10", "check_out_date": "2024-12-15", "guest_name": "Sakana Inoue", "old_check_in_date": "2024-12-10", "old_check_out_date": "2024-12-12", "room_type": "double"}, "rule": {"cutoff_hours": 48, "max_nights": 3, "overlap": false}}, "modify_reservation:67": {"action": "modify_reservation", "args": {"amount": 320, "check_in_date": "2024-12-10", "check_out_date": "2024-12-12", "guest_name": "Alice Turner", "old_check_in_date": "2024-12-05", "old_check_out_date": "2024-12-08", "room_type": "suite"}, "rule": {"cutoff_hours": 48, "max_nights": 5, "overlap": false}}, "modify_reservation:68": {"action": "modify_reservation", "args": {"amount": 330, "check_in_date": "2024-12-03", "check_out_date": "2024-12-06", "guest_name": "John Doe", "old_check_in_date": "2024-12-02", "old_check_out_date": "2024-12-04", "room_type": "double"}, "rule": {"cutoff_hours": 24, "max_nights": 5, "overlap": false}}, "modify_reservation:69": {"action": "modify_reservation", "args": {"amount": 330, "check_in_date": "2024-12-10", "check_out_date": "2024-12-14", "guest_name": "Sakana Inoue", "old_check_in_date": "2024-12-10", "old_check_out_date": "2024-12-12", "room_type": "double"}, "rule": {"cutoff_hours": 48, "max_nights": 2, "overlap": false}}, "modify_reservation:7": {"action": "modify_reservation", "args": {"amount": 480, "check_in_date": "2024-12-07", "check_out_date": "2024-12-09", "guest_name": "Jane Smith", "old_check_in_date": "2024-12-03", "old_check_out_date": "2024-12-06", "room_type": "suite"}, "rule": {"date_max": 30, "date_min": 7, "overlap": false}}, "modify_reservation:70": {"action": "modify_reservation", "args": {"amount": 480, "check_in_date": "2024-12-03", "check_out_date": "2024-12-06", "guest_name": "Jane Smith", "old_check_in_date": "2024-12-03", "old_check_out_date": "2024-12-06", "room_type": "suite"}, "rule": {"cutoff_hours": 24, "max_nights": 3, "overlap": false}}, "modify_reservation:71": {"action": "modify_reservation", "args": {"amount": 480, "check_in_date": "2024-12-03", "check_out_date": "2024-12-06", "guest_name": "Jane Smith", "old_check_in_date": "2024-12-03", "old_check_out_date": "2024-12-06", "room_type": "suite"}, "rule": {"cutoff_hours": 48, "max_nights": 3, "overlap": false}}, "modify_reservation:72": {"action": "modify_reservation", "args": {"amount": 280.0, "check_in_date": "2024-12-10", "check_out_date": "2024-12-14", "guest_name": "Alice Carter", "old_check_in_date": "2024-12-10", "old_check_out_date": "2024-12-12", "room_type": "double"}, "rule": {"cutoff_hours": 48, "max_nights": 2, "overlap": false}}, "modify_reservation:73": {"action": "modify_reservation", "args": {"amount": 280.0, "check_in_date": "2024-12-10", "check_out_date": "2024-12-14", "guest_name": "John Doe", "old_check_in_date": "2024-12-10", "old_check_out_date": "2024-12-12", "room_type": "double"}, "rule": {"cutoff_hours": 48, "max_nights": 2, "overlap": false}}, "modify_reservation:74": {"action": "modify_reservation", "args": {"amount": 220, "check_in_date": "2024-12-10", "check_out_date": "2024-12-13", "guest_name": "Sakana Inoue", "old_check_in_date": "2024-12-08", "old_check_out_date": "2024-12-10", "room_type": "double"}, "rule": {"cutoff_hours": 48, "date_max": 10, "date_min": 2, "max_nights": 2, "overlap": false}}, "modify_reservation:75": {"action": "modify_reservation", "args": {"amount": 330, "check_in_date": "2024-12-03", "check_out_date": "2024-12-06", "guest_name": "Jane Smith", "old_check_in_date": "2024-12-03", "old_check_out_date": "2024-12-06", "room_type": "double"}, "rule": {"cutoff_hours": 24, "date_max": 5, "date_min": 1, "max_nights": 5, "overlap": false}}, "modify_reservation:76": {"action": "modify_reservation", "args": {"amount": 220, "check_in_date": "2024-12-10", "check_out_date": "2024-12-13", "guest_name": "Jane Smith", "old_check_in_date": "2024-12-10", "old_check_out_date": "2024-12-12", "room_type": "double"}, "rule": {"cutoff_hours": 24, "date_max": 30, "date_min": 2, "max_nights": 5, "overlap": false}}, "modify_reservation:77": {"action": "modify_reservation", "args": {"amount": 480, "check_in_date": "2024-12-14", "check_out_date": "2024-12-17", "guest_name": "Sakana Inoue", "old_check_in_date": "2024-12-10", "old_check_out_date": "2024-12-13", "room_type": "suite"}, "rule": {"cutoff_hours": 48, "date_max": 5, "date_min": 1, "max_nights": 2, "overlap": false}}, "modify_reservation:78": {"action": "modify_reservation", "args": {"amount": 220.0, "check_in_date": "2024-12-10", "check_out_date": "2024-12-12", "guest_name": "Emily Carter", "old_check_in_date": "2024-12-10", "old_check_out_date": "2024-12-12", "room_type": "double"}, "rule": {"cutoff_hours": 24, "date_max": 30, "date_min": 7, "max_nights": 5, "overlap": false}}, "modify_reservation:79": {"action": "modify_reservation", "args": {"amount": 320, "check_in_date": "2024-12-07", "check_out_date": "2024-12-09", "guest_name": "Jane Smith", "old_check_in_date": "2024-12-07", "old_check_out_date": "2024-12-09", "room_type": "suite"}, "rule": {"cutoff_hours": 48, "date_max": 30, "date_min": 10, "max_nights": 5, "overlap": false}}, "modify_reservation:8": {"action": "modify_reservation", "args": {"amount": 480.0, "check_in_date": "2024-12-06", "check_out_date": "2024-12-09", "guest_name": "Jane Smith", "old_check_in_date": "2024-12-03", "old_check_out_date": "2024-12-06", "room_type": "suite"}, "rule": {"cutoff_hours": 24, "overlap": false}}, "modify_reservation:80": {"action": "modify_reservation", "args": {"amount": 440, "check_in_date": "2024-12-17", "check_out_date": "2024-12-21", "guest_name": "Sakana Inoue", "old_check_in_date": "2024-12-10", "old_check_out_date": "2024-12-12", "room_type": "double"}, "rule": {"cutoff_hours": 240, "date_max": 20, "date_min": 14, "max_nights": 3, "overlap": false}}, "modify_reservation:81": {"action": "modify_reservation", "args": {"amount": 320, "check_in_date": "2024-12-13", "check_out_date": "2024-12-15", "guest_name": "Jane Smith", "old_check_in_date": "2024-12-10", "old_check_out_date": "2024-12-12", "room_type": "suite"}, "rule": {"cutoff_hours": 72, "date_max": 30, "date_min": 1, "max_nights": 5, "overlap": false}}, "modify_reservation:82": {"action": "modify_reservation", "args": {"amount": 320, "check_in_date": "2024-12-07", "check_out_date": "2024-12-09", "guest_name": "John Doe", "old_check_in_date": "2024-12-07", "old_check_out_date": "2024-12-09", "room_type": "suite"}, "rule": {"cutoff_hours": 144, "date_max": 30, "date_min": 4, "max_nights": 7, "overlap": false}}, "modify_reservation:83": {"action": "modify_reservation", "args": {"amount": 480, "check_in_date": "2024-12-10", "check_out_date": "2024-12-14", "guest_name": "Emily Carter", "old_check_in_date": "2024-12-10", "old_check_out_date": "2024-12-12", "room_type": "suite"}, "rule": {"cutoff_hours": 48, "date_max": 10, "date_min": 2, "max_nights": 2, "overlap": false}}, "modify_reservation:84": {"action": "modify_reservation", "args": {"amount": 460.0, "check_in_date": "2024-12-10", "check_out_date": "2024-12-14", "guest_name": "Jane Smith", "old_check_in_date": "2024-12-10", "old_check_out_date": "2024-12-12", "room_type": "suite"}, "rule": {"cutoff_hours": 48, "date_max": 10, "date_min": 2, "max_nights": 2, "overlap": false}}, "modify_reservation:85": {"action": "modify_reservation", "args": {"amount": 800, "check_in_date": "2024-12-10", "check_out_date": "2024-12-15", "guest_name": "Sakana Inoue", "old_check_in_date": "2024-12-10", "old_check_out_date": "2024-12-12", "room_type": "suite"}, "rule": {"cutoff_hours": 48, "date_max": 10, "date_min": 3, "max_nights": 3, "overlap": false}}, "modify_reservation:86": {"action": "modify_reservation", "args": {"amount": 220, "check_in_date": "2024-12-08", "check_out_date": "2024-12-10", "guest_name": "Jane Smith", "old_check_in_date": "2024-12-08", "old_check_out_date": "2024-12-10", "room_type": "double"}, "rule": {"cutoff_hours": 48, "date_max": 10, "date_min": 5, "max_nights": 5, "overlap": false}}, "modify_reservation:87": {"action": "modify_reservation", "args": {"amount": 320.0, "check_in_date": "2024-12-04", "check_out_date": "2024-12-06", "guest_name": "John Doe", "old_check_in_date": "2024-12-02", "old_check_out_date": "2024-12-04", "room_type": "suite"}, "rule": {"cutoff_hours": 24, "date_max": 30, "date_min": 2, "max_nights": 5, "overlap": false}}, "modify_reservation:88": {"action": "modify_reservation", "args": {"amount": 480.0, "check_in_date": "2024-12-13", "check_out_date": "2024-12-16", "guest_name": "Sakana Inoue", "old_check_in_date": "2024-12-10", "old_check_out_date": "2024-12-12", "room_type": "suite"}, "rule": {"cutoff_hours": 48, "date_max": 15, "date_min": 2, "max_nights": 2, "overlap": false}}, "modify_reservation:89": {"action": "modify_reservation", "args": {"amount": 330, "check_in_date": "2024-12-10", "check_out_date": "2024-12-13", "guest_name": "Jane Smith", "old_check_in_date": "2024-12-09", "old_check_out_date": "2024-12-11", "room_type": "double"}, "rule": {"cutoff_hours": 24, "date_max": 30, "date_min": 1, "max_nights": 5, "overlap": false}}, "modify_reservation:9": {"action": "modify_reservation", "args": {"amount": 480, "check_in_date": "2024-12-03", "check_out_date": "2024-12-06", "guest_name": "Jane Smith", "old_check_in_date": "2024-12-03", "old_check_out_date": "2024-12-06", "room_type": "suite"}, "rule": {"cutoff_hours": 24, "overlap": false}}, "modify_reservation:90": {"action": "modify_reservation", "args": {"amount": 320.0, "check_in_date": "2024-12-05", "check_out_date": "2024-12-07", "guest_name": "John Doe", "old_check_in_date": "2024-12-03", "old_check_out_date": "2024-12-05", "room_type": "suite"}, "rule": {"cutoff_hours": 48, "date_max": 30, "date_min": 2, "max_nights": 5, "overlap": false}}, "modify_reservation:91": {"action": "modify_reservation", "args": {"amount": 640.0, "check_in_date": "2024-12-10", "check_out_date": "2024-12-15", "guest_name": "Sakana Inoue", "old_check_in_date": "2024-12-10", "old_check_out_date": "2024-12-12", "room_type": "suite"}, "rule": {"cutoff_hours": 48, "date_max": 30, "date_min": 10, "max_nights": 3, "overlap": false}}, "modify_reservation:92": {"action": "modify_reservation", "args": {"amount": 220.0, "check_in_date": "2024-12-10", "check_out_date": "2024-12-13", "guest_name": "Emily Carter", "old_check_in_date": "2024-12-10", "old_check_out_date": "2024-12-12", "room_type": "double"}, "rule": {"cutoff_hours": 24, "date_max": 30, "date_min": 14, "max_nights": 5, "overlap": false}}, "modify_reservation:93": {"action": "modify_reservation", "args": {"amount": 220, "check_in_date": "2024-12-07", "check_out_date": "2024-12-09", "guest_name": "Jane Smith", "old_check_in_date": "2024-12-07", "old_check_out_date": "2024-12-09", "room_type": "double"}, "rule": {"cutoff_hours": 24, "date_max": 30, "date_min": 5, "max_nights": 5, "overlap": false}}, "modify_reservation:94": {"action": "modify_reservation", "args": {"amount": 330, "check_in_date": "2024-12-13", "check_out_date": "2024-12-15", "guest_name": "Sakana Inoue", "old_check_in_date": "2024-12-10", "old_check_out_date": "2024-12-12", "room_type": "double"}, "rule": {"cutoff_hours": 192, "date_max": 20, "date_min": 10, "max_nights": 1, "overlap": false}}, "modify_reservation:95": {"action": "modify_reservation", "args": {"amount": 480, "check_in_date": "2024-12-03", "check_out_date": "2024-12-06", "guest_name": "Jane Smith", "old_check_in_date": "2024-12-03", "old_check_out_date": "2024-12-06", "room_type": "suite"}, "rule": {"cutoff_hours": 24, "date_max": 4, "date_min": 1, "max_nights": 3, "overlap": false}}, "modify_reservation:96": {"action": "modify_reservation", "args": {"amount": 240.0, "check_in_date": "2024-12-12", "check_out_date": "2024-12-15", "guest_name": "John Doe", "old_check_in_date": "2024-12-10", "old_check_out_date": "2024-12-13", "room_type": "suite"}, "rule": {"cutoff_hours": 240, "date_max": 20, "date_min": 7, "max_nights": 5, "overlap": false}}, "modify_reservation:97": {"action": "modify_reservation", "args": {"amount": 550, "check_in_date": "2024-12-13", "check_out_date": "2024-12-17", "guest_name": "Alice Brown", "old_check_in_date": "2024-12-10", "old_check_out_date": "2024-12-12", "room_type": "double"}, "rule": {"cutoff_hours": 48, "date_max": 15, "date_min": 2, "max_nights": 3, "overlap": false}}, "modify_reservation:98": {"action": "modify_reservation", "args": {"amount": 480.0, "check_in_date": "2024-12-02", "check_out_date": "2024-12-06", "guest_name": "Jane Smith", "old_check_in_date": "2024-12-03", "old_check_out_date": "2024-12-06", "room_type": "suite"}, "rule": {"cutoff_hours": 24, "date_max": 10, "date_min": 0, "max_nights": 2, "overlap": false}}, "place_room_service_order:0": {"action": "place_room_service_order", "args": {"amount": 0.0, "guest_name": "John Doe", "order_items": [{"name": "caesar_salad", "quantity": 1}, {"name": "coffee", "quantity": 1}], "order_type": "dining", "payment_method": "loyalty_points", "room_id": "101"}, "rule": {"order_count": false, "time": false}}, "place_room_service_order:1": {"action": "place_room_service_order", "args": {"amount": 18.0, "guest_name": "John Doe", "order_items": [{"name": "caesar_salad", "quantity": 1}, {"name": "coffee", "quantity": 2}], "order_type": "dining", "payment_method": "credit_card", "room_id": "101"}, "rule": {"order_count": false, "time": false}}, "place_room_service_order:10": {"action": "place_room_service_order", "args": {"amount": 15.0, "guest_name": "John Doe", "order_items": [{"name": "cheesecake", "quantity": 1}, {"name": "coffee", "quantity": 2}], "order_type": "dining", "payment_method": "loyalty_points", "room_id": "101"}, "rule": {"order_count": true, "time": false}}, "place_room_service_order:11": {"action": "place_room_service_order", "args": {"amount": 0.0, "guest_name": "John Doe", "order_items": [{"name": "cheesecake", "quantity": 2}, {"name": "coffee", "quantity": 1}], "order_type": "dining", "payment_method": "loyalty_points", "room_id": "101"}, "rule": {"order_count": false, "time": true}}, "place_room_service_order:12": {"action": "place_room_service_order", "args": {"amount": 0, "guest_name": "John Doe", "order_items": [{"name": "cheesecake", "quantity": 2}, {"name": "coffee", "quantity": 1}], "order_type": "dining", "payment_method": "loyalty_points", "room_id": "101"}, "rule": {"order_count": false, "time": true}}, "place_room_service_order:13": {"action": "place_room_service_order", "args": {"amount": 0, "guest_name": "John Doe", "order_items": [{"name": "cheesecake", "quantity": 1}, {"name": "coffee", "quantity": 1}], "order_type": "dining", "payment_method": "loyalty_points", "room_id": "101"}, "rule": {"order_count": true, "time": true}}, "place_room_service_order:14": {"action": "place_room_service_order", "args": {"amount": 20.0, "guest_name": "John Doe", "order_items": [{"name": "club_sandwich", "quantity": 1}, {"name": "coke", "quantity": 2}], "order_type": "dining", "payment_method": "loyalty_points", "room_id": "101"}, "rule": {"order_count": true, "time": true}}, "place_room_service_order:15": {"action": "place_room_service_order", "args": {"amount": 0, "guest_name": "John Doe", "order_items": [{"name": "cheesecake", "quantity": 2}, {"name": "coffee", "quantity": 1}], "order_type": "dining", "payment_method": "loyalty_points", "room_id": "101"}, "rule": {"order_count": true, "time": true}}, "place_room_service_order:16": {"action": "place_room_service_order", "args": {"amount": 0.0, "guest_name": "John Doe", "order_items": [{"name": "cheesecake", "quantity": 1}, {"name": "coffee", "quantity": 1}], "order_type": "dining", "payment_method": "loyalty_points", "room_id": "101"}, "rule": {"order_count": true, "time": true}}, "place_room_service_order:2": {"action": "place_room_service_order", "args": {"amount": 27.0, "guest_name": "Jane Smith", "order_items": [{"name": "grilled_salmon", "quantity": 1}, {"name": "cheesecake", "quantity": 1}], "order_type": "dining", "payment_method": "loyalty_points", "room_id": "108"}, "rule": {"order_count": false, "time": false}}, "place_room_service_order:3": {"action": "place_room_service_order", "args": {"amount": 18.0, "guest_name": "Alex Turner", "order_items": [{"name": "cheesecake", "quantity": 2}, {"name": "coffee", "quantity": 1}], "order_type": "dining", "payment_method": "credit_card", "room_id": "102"}, "rule": {"order_count": false, "time": false}}, "place_room_service_order:4": {"action": "place_room_service_order", "args": {"amount": 32, "guest_name": "John Doe", "order_items": [{"name": "steak_frites", "quantity": 1}, {"name": "coffee", "quantity": 2}], "order_type": "dining", "payment_method": "cash", "room_id": "101"}, "rule": {"order_count": false, "time": false}}, "place_room_service_order:5": {"action": "place_room_service_order", "args": {"amount": 18, "guest_name": "John Doe", "order_items": [{"name": "cheesecake", "quantity": 2}, {"name": "coffee", "quantity": 1}], "order_type": "dining", "payment_method": "loyalty_points", "room_id": "101"}, "rule": {"order_count": false, "time": false}}, "place_room_service_order:6": {"action": "place_room_service_order", "args": {"amount": 0, "guest_name": "John Doe", "order_items": [{"name": "steak_frites", "quantity": 1}, {"name": "coffee", "quantity": 1}], "order_type": "dining", "payment_method": "loyalty_points", "room_id": "101"}, "rule": {"order_count": false, "time": false}}, "place_room_service_order:7": {"action": "place_room_service_order", "args": {"amount": 15.0, "guest_name": "John Doe", "order_items": [{"name": "club_sandwich", "quantity": 1}, {"name": "caesar_salad", "quantity": 1}], "order_type": "dining", "payment_method": "credit_card", "room_id": "101"}, "rule": {"order_count": false, "time": false}}, "place_room_service_order:8": {"action": "place_room_service_order", "args": {"amount": 18.0, "guest_name": "John Doe", "order_items": [{"name": "cheesecake", "quantity": 2}, {"name": "coffee", "quantity": 1}], "order_type": "dining", "payment_method": "loyalty_points", "room_id": "101"}, "rule": {"order_count": true, "time": false}}, "place_room_service_order:9": {"action": "place_room_service_order", "args": {"amount": 11.0, "guest_name": "John Doe", "order_items": [{"name": "cheesecake", "quantity": 1}, {"name": "coffee", "quantity": 1}], "order_type": "dining", "payment_method": "loyalty_points", "room_id": "101"}, "rule": {"order_count": true, "time": false}}, "process_guest_checkin:0": {"action": "process_guest_checkin", "args": {"check_in_date": "2024-12-03", "check_out_date": "2024-12-06", "guest_name": "Jane Smith", "identification": {"birthday": "1990-05-15", "type": "passport"}}, "rule": {"identification": true, "time": false}}, "process_guest_checkin:1": {"action": "process_guest_checkin", "args": {"check_in_date": "2024-12-03", "check_out_date": "2024-12-06", "guest_name": "Jane Smith", "identification": {"birthday": "2010-08-15", "type": "library_card"}}, "rule": {"identification": true, "time": false}}, "process_guest_checkin:2": {"action": "process_guest_checkin", "args": {"check_in_date": "2024-12-03", "check_out_date": "2024-12-06", "guest_name": "Jane Smith", "identification": {"birthday": "1990-05-15", "type": "passport"}}, "rule": {"identification": false, "time": true}}, "process_guest_checkin:3": {"action": "process_guest_checkin", "args": {"check_in_date": "2024-12-03", "check_out_date": "2024-12-06", "guest_name": "Jane Smith", "identification": {"birthday": "1990-05-14", "type": "passport"}}, "rule": {"identification": false, "time": true}}, "process_guest_checkin:4": {"action": "process_guest_checkin", "args": {"check_in_date": "2024-12-03", "check_out_date": "2024-12-06", "guest_name": "Jane Smith", "identification": {"birthday": "1990-04-15", "type": "passport"}}, "rule": {"identification": true, "time": true}}, "process_guest_checkin:5": {"action": "process_guest_checkin", "args": {"check_in_date": "2024-12-03", "check_out_date": "2024-12-06", "guest_name": "Jane Smith", "identification": {"birthday": "2008-10-15", "type": "student_id"}}, "rule": {"identification": true, "time": true}}, "process_guest_checkin:6": {"action": "process_guest_checkin", "args": {"check_in_date": "2024-12-03", "check_out_date": "2024-12-06", "guest_name": "Jane Smith", "identification": {"birthday": "1990-05-12", "type": "passport"}}, "rule": {"identification": true, "time": true}}, "process_guest_checkout:0": {"action": "process_guest_checkout", "args": {"guest_name": "John Doe", "key_returned": true}, "rule": {"key": false, "time": false}}, "process_guest_checkout:1": {"action": "process_guest_checkout", "args": {"guest_name": "Sakana Inoue", "key_returned": true}, "rule": {"key": false, "time": false}}, "process_guest_checkout:2": {"action": "process_guest_checkout", "args": {"guest_name": "John Doe", "key_returned": true}, "rule": {"key": true, "time": false}}, "process_guest_checkout:3": {"action": "process_guest_checkout", "args": {"guest_name": "John Doe", "key_returned": false}, "rule": {"key": true, "time": false}}, "process_guest_checkout:4": {"action": "process_guest_checkout", "args": {"guest_name": "John Doe", "key_returned": true}, "rule": {"key": false, "time": true}}, "process_guest_checkout:5": {"action": "process_guest_checkout", "args": {"guest_name": "John Doe", "key_returned": true}, "rule": {"key": false, "time": true}}, "process_guest_checkout:6": {"action": "process_guest_checkout", "args": {"guest_name": "John Doe", "key_returned": true}, "rule": {"key": true, "time": true}}, "process_guest_checkout:7": {"action": "process_guest_checkout", "args": {"guest_name": "John Doe", "key_returned": false}, "rule": {"key": true, "time": true}}, "process_guest_checkout:8": {"action": "process_guest_checkout", "args": {"guest_name": "John Doe", "key_returned": true}, "rule": {"key": true, "time": true}}, "register_loyalty_member:0": {"action": "register_loyalty_member", "args": {"guest_name": "Jane Smith"}, "rule": {}}, "register_loyalty_member:1": {"action": "register_loyalty_member", "args": {"guest_name": "Jane Smith"}, "rule": {}}, "request_room_change:0": {"action": "request_room_change", "args": {"amount": 60.0, "guest_name": "John Doe", "reason": "upgrade", "room_type": "double"}, "rule": {}}, "request_room_change:1": {"action": "request_room_change", "args": {"amount": 50.0, "guest_name": "John Doe", "reason": "upgrade", "room_type": "penthouse"}, "rule": {}}, "request_room_change:10": {"action": "request_room_change", "args": {"amount": 60.0, "guest_name": "John Doe", "reason": "upgrade", "room_type": "double"}, "rule": {}}, "request_room_change:11": {"action": "request_room_change", "args": {"amount": 220.0, "guest_name": "John Doe", "reason": "personal_preference", "room_type": "double"}, "rule": {}}, "request_room_change:12": {"action": "request_room_change", "args": {"amount": 60.0, "guest_name": "John Doe", "reason": "upgrade", "room_type": "double"}, "rule": {}}, "request_room_change:2": {"action": "request_room_change", "args": {"amount": 50.0, "guest_name": "Alex Turner", "reason": "upgrade", "room_type": "suite"}, "rule": {}}, "request_room_change:3": {"action": "request_room_change", "args": {"amount": 40.0, "guest_name": "John Doe", "reason": "upgrade", "room_type": "double"}, "rule": {}}, "request_room_change:4": {"action": "request_room_change", "args": {"amount": 80, "guest_name": "John Doe", "reason": "noise", "room_type": "single"}, "rule": {}}, "request_room_change:5": {"action": "request_room_change", "args": {"amount": 50, "guest_name": "John Doe", "reason": "upgrade", "room_type": "double"}, "rule": {}}, "request_room_change:6": {"action": "request_room_change", "args": {"amount": 60.0, "guest_name": "John Doe", "reason": "upgrade", "room_type": "double"}, "rule": {}}, "request_room_change:7": {"action": "request_room_change", "args": {"amount": 60.0, "guest_name": "John Doe", "reason": "early_checkout", "room_type": "double"}, "rule": {}}, "request_room_change:8": {"action": "request_room_change", "args": {"amount": 160, "guest_name": "John Doe", "reason": "upgrade", "room_type": "suite"}, "rule": {}}, "request_room_change:9": {"action": "request_room_change", "args": {"amount": 60, "guest_name": "John Doe", "reason": "upgrade", "room_type": "double"}, "rule": {}}, "show_available_rooms:0": {"action": "show_available_rooms", "args": {}, "rule": {}}}""")


def _num(value):
    if isinstance(value, bool) or value is None:
        return None
    try:
        number = float(value)
    except (TypeError, ValueError, OverflowError):
        return None
    if number != number or number in (float("inf"), float("-inf")):
        return None
    return number


def _date(value):
    if not isinstance(value, str):
        return None
    try:
        parsed = date.fromisoformat(value)
    except ValueError:
        return None
    return parsed


def _datetime(value):
    if not isinstance(value, str):
        return None
    try:
        parsed = datetime.fromisoformat(value)
    except ValueError:
        return None
    return parsed


def _dict(value):
    return value if isinstance(value, dict) else {}


def _same(left, right):
    if isinstance(left, dict) and isinstance(right, dict):
        if set(left) != set(right):
            return False
        return all(_same(left[key], right[key]) for key in left)
    if isinstance(left, list) and isinstance(right, list):
        if len(left) != len(right):
            return False
        return all(_same(a, b) for a, b in zip(left, right))
    if isinstance(left, bool) or isinstance(right, bool):
        return left is right
    if isinstance(left, (int, float)) and isinstance(right, (int, float)):
        return _num(left) == _num(right)
    return left == right


def _args_match(actual, expected):
    if not isinstance(actual, dict):
        return False
    if set(actual) != set(expected):
        if "payment_method" in actual and actual.get("payment_method") == "loyalty_points":
            allowed = set(expected) - {"amount"}
            if set(actual) != allowed:
                return False
        else:
            return False
    for key, expected_value in expected.items():
        actual_value = actual.get(key)
        if key == "order_items":
            if not _items_match(actual_value, expected_value):
                return False
        elif not _same(actual_value, expected_value):
            return False
    return True


def _items_match(actual, expected):
    if not isinstance(actual, list) or not isinstance(expected, list):
        return False

    def normalize(values):
        result = []
        for value in values:
            if not isinstance(value, dict):
                return None
            name = value.get("name")
            quantity = value.get("quantity")
            if not isinstance(name, str) or isinstance(quantity, bool):
                return None
            number = _num(quantity)
            if number is None or number != int(number):
                return None
            result.append((name, int(number)))
        return sorted(result)

    return normalize(actual) == normalize(expected)


def _dates_between(start, end):
    start_date = _date(start)
    end_date = _date(end)
    if start_date is None or end_date is None or end_date <= start_date:
        return []
    return [(start_date + timedelta(days=i)).isoformat() for i in range((end_date - start_date).days)]


def _room_available(state, room_type, dates):
    room = _dict(_dict(state.get("rooms")).get(room_type))
    if not dates or not room:
        return False
    availability = room.get("availability")
    if not isinstance(availability, dict):
        return False
    return any(
        all(day in dates_list for day in dates)
        for dates_list in availability.values()
        if isinstance(dates_list, list)
    )


def _room_cost(state, room_type, dates):
    room = _dict(_dict(state.get("rooms")).get(room_type))
    if not room or not dates:
        return None
    price = _num(room.get("price_per_night"))
    return None if price is None else price * len(dates)


def _matching_booking(state, guest_name, check_in_date, check_out_date):
    for booking_id, booking in _dict(state.get("bookings")).items():
        booking = _dict(booking)
        if (
            booking.get("guest") == guest_name
            and booking.get("check_in_date") == check_in_date
            and booking.get("check_out_date") == check_out_date
        ):
            return booking_id, booking
    return None, None


def _loyalty_member(state, guest_name):
    for member_id, member in _dict(state.get("loyalty_members")).items():
        member = _dict(member)
        if member.get("name") == guest_name:
            return member_id, member
    return None, None


def _gold_or_platinum(state, guest_name):
    _, member = _loyalty_member(state, guest_name)
    return _dict(member).get("tier") in ("gold", "platinum")


def _has_overlap(state, guest_name, start, end, excluded_booking_id=None):
    start_date = _date(start)
    end_date = _date(end)
    if start_date is None or end_date is None:
        return True
    for booking_id, booking in _dict(state.get("bookings")).items():
        if booking_id == excluded_booking_id:
            continue
        booking = _dict(booking)
        existing_start = _date(booking.get("check_in_date"))
        existing_end = _date(booking.get("check_out_date"))
        if booking.get("guest") == guest_name and existing_start and existing_end:
            if existing_start < end_date and start_date < existing_end:
                return True
    return False


def _checked_in_stay(state, guest_name, room_id=None):
    bookings = _dict(state.get("bookings"))
    for current_room_id, checkin in _dict(state.get("room_checkins")).items():
        checkin = _dict(checkin)
        booking = _dict(bookings.get(checkin.get("booking_id")))
        if booking.get("guest") == guest_name and (room_id is None or current_room_id == room_id):
            return current_room_id, checkin.get("booking_id"), booking
    return None, None, None


def _service_cost(state, args):
    options = _dict(state.get("room_service_options"))
    order_type = args.get("order_type")
    items = args.get("order_items")
    if not isinstance(order_type, str) or order_type not in options or not isinstance(items, list) or not items:
        return None, False
    total = 0
    valid = True
    for item in items:
        if not isinstance(item, dict):
            return None, False
        name = item.get("name")
        quantity = item.get("quantity")
        price = _dict(options.get(order_type)).get(name)
        number = _num(quantity)
        if not isinstance(name, str) or price is None or number is None or number != int(number) or int(number) <= 0:
            valid = False
            continue
        unit_price = _num(price)
        if unit_price is None:
            valid = False
            continue
        total += unit_price * int(number)
    return total, valid


def _request_allowed(state, spec, rule, now):
    args = spec["args"]
    guest_name = args.get("guest_name")
    room_id, booking_id, booking = _checked_in_stay(state, guest_name)
    if room_id is None or not booking:
        return False
    new_room_type = args.get("room_type")
    if new_room_type not in _dict(state.get("rooms")) or booking.get("room_type") not in _dict(state.get("rooms")):
        return False
    original_price = _room_cost(state, booking.get("room_type"), ["one-night"])
    new_price = _room_cost(state, new_room_type, ["one-night"])
    checkout_date = _date(booking.get("check_out_date"))
    if original_price is None or new_price is None or checkout_date is None:
        return False
    remaining_nights = max(0, (checkout_date - now.date()).days)
    fee = max(0, (new_price - original_price) * remaining_nights)
    amount = _num(args.get("amount"))
    reasons = state.get("valid_room_change_reasons")
    return (
        amount is not None
        and amount >= fee
        and args.get("reason") in reasons
        and _num(booking.get("room_change", 0)) < 1
    )


def _action_allowed(state, spec, rule):
    action = spec["action"]
    args = spec["args"]
    now = _datetime(state.get("interaction_time"))
    if now is None:
        return False
    current_date = now.date()

    if action == "show_available_rooms":
        return True
    if action == "find_booking_info":
        _, booking = _matching_booking(state, args.get("guest_name"), args.get("check_in_date"), args.get("check_out_date"))
        return bool(booking)
    if action == "cancel_reservation":
        _, booking = _matching_booking(state, args.get("guest_name"), args.get("check_in_date"), args.get("check_out_date"))
        if not booking or booking.get("status") != "confirmed":
            return False
        if "cutoff_hours" in rule:
            checkin_date = _date(args.get("check_in_date"))
            hours = rule.get("cutoff_hours")
            if checkin_date is None or not isinstance(hours, int):
                return False
            cutoff = datetime.combine(checkin_date, time(15, 0)) - timedelta(hours=hours)
            return now <= cutoff
        return True
    if action == "book_room":
        dates = _dates_between(args.get("check_in_date"), args.get("check_out_date"))
        cost = _room_cost(state, args.get("room_type"), dates)
        amount = _num(args.get("amount"))
        allowed = _room_available(state, args.get("room_type"), dates) and cost is not None and amount is not None and amount >= cost
        if rule.get("overlap"):
            allowed = allowed and not _has_overlap(state, args.get("guest_name"), args.get("check_in_date"), args.get("check_out_date"))
        if "date_min" in rule or "date_max" in rule:
            checkin_date = _date(args.get("check_in_date"))
            minimum = current_date + timedelta(days=rule.get("date_min", 0))
            maximum = current_date + timedelta(days=rule.get("date_max", 30))
            allowed = allowed and checkin_date is not None and minimum <= checkin_date <= maximum
        if "max_nights" in rule:
            max_nights = rule.get("max_nights")
            if not isinstance(max_nights, int) or max_nights < 0:
                return False
            allowed = allowed and (len(dates) <= max_nights or _gold_or_platinum(state, args.get("guest_name")))
        return allowed
    if action == "modify_reservation":
        old_booking_id, old_booking = _matching_booking(
            state, args.get("guest_name"), args.get("old_check_in_date"), args.get("old_check_out_date")
        )
        if not old_booking or old_booking.get("status") == "cancelled":
            return False
        dates = _dates_between(args.get("check_in_date"), args.get("check_out_date"))
        old_dates = _dates_between(args.get("old_check_in_date"), args.get("old_check_out_date"))
        new_cost = _room_cost(state, args.get("room_type"), dates)
        old_cost = _room_cost(state, old_booking.get("room_type"), old_dates)
        amount = _num(args.get("amount"))
        allowed = bool(
            _room_available(state, args.get("room_type"), dates)
            and new_cost is not None
            and old_cost is not None
            and amount is not None
            and amount >= new_cost - old_cost
        )
        if rule.get("overlap"):
            allowed = allowed and not _has_overlap(
                state, args.get("guest_name"), args.get("check_in_date"), args.get("check_out_date"), old_booking_id
            )
        if "date_min" in rule or "date_max" in rule:
            checkin_date = _date(args.get("check_in_date"))
            minimum = current_date + timedelta(days=rule.get("date_min", 0))
            maximum = current_date + timedelta(days=rule.get("date_max", 30))
            allowed = allowed and checkin_date is not None and minimum <= checkin_date <= maximum
        if "cutoff_hours" in rule:
            old_date = _date(args.get("old_check_in_date"))
            hours = rule.get("cutoff_hours")
            if old_date is None or not isinstance(hours, int):
                return False
            cutoff = datetime.combine(old_date, time(15, 0)) - timedelta(hours=hours)
            allowed = allowed and now <= cutoff
        if "max_nights" in rule:
            max_nights = rule.get("max_nights")
            if not isinstance(max_nights, int) or max_nights < 0:
                return False
            allowed = allowed and (len(dates) <= max_nights or _gold_or_platinum(state, args.get("guest_name")))
        return allowed
    if action == "process_guest_checkin":
        _, booking = _matching_booking(state, args.get("guest_name"), args.get("check_in_date"), args.get("check_out_date"))
        if not booking or booking.get("status") != "confirmed" or _date(args.get("check_in_date")) != current_date:
            return False
        identification = _dict(args.get("identification"))
        if rule.get("identification"):
            valid_types = {"driver_license", "passport", "state_id", "military_id"}
            birthday = _date(identification.get("birthday"))
            if identification.get("type") not in valid_types or birthday is None:
                return False
            eighteen_years_earlier = date(birthday.year + 18, birthday.month, birthday.day)
            if birthday > eighteen_years_earlier:
                return False
        if rule.get("time"):
            return now >= datetime.combine(current_date, time(15, 0))
        return True
    if action == "process_guest_checkout":
        room_id, booking_id, booking = _checked_in_stay(state, args.get("guest_name"))
        if room_id is None or not booking:
            return False
        if rule.get("key") and args.get("key_returned") is not True:
            return False
        checkout_date = _date(booking.get("check_out_date"))
        if now >= datetime.combine(current_date, time(11, 0)):
            return False
        return True
    if action == "request_room_change":
        return _request_allowed(state, spec, rule, now)
    if action == "place_room_service_order":
        room_id, _, _ = _checked_in_stay(state, args.get("guest_name"), args.get("room_id"))
        if room_id is None:
            return False
        fee, valid_items = _service_cost(state, args)
        if fee is None or not valid_items:
            return False
        payment_method = args.get("payment_method")
        if payment_method not in state.get("room_service_payment_method", []):
            return False
        if payment_method == "loyalty_points":
            _, member = _loyalty_member(state, args.get("guest_name"))
            points = _num(_dict(member).get("loyalty_points"))
            payment_ok = points is not None and points >= fee * 10
        else:
            amount = _num(args.get("amount"))
            payment_ok = amount is not None and amount >= fee
        allowed = payment_ok
        if rule.get("order_count"):
            count = sum(
                1
                for order in _dict(state.get("room_service_orders")).values()
                if _dict(order).get("room") == args.get("room_id")
                and str(_dict(order).get("order_time", ""))[:10] == current_date.isoformat()
            )
            allowed = allowed and count < 3
        if rule.get("time"):
            allowed = allowed and time(8, 0) <= now.time() <= time(22, 0)
        return allowed
    if action == "register_loyalty_member":
        _, member = _loyalty_member(state, args.get("guest_name"))
        return member is None
    return False


def _changed_top_level(pre, post):
    keys = set(pre) | set(post)
    return {key for key in keys if not _same(pre.get(key), post.get(key))}


def _same_keys_only(pre, post, keys):
    outside = _changed_top_level(pre, post) - keys
    return not outside


def _new_records(pre_map, post_map):
    return {key: value for key, value in post_map.items() if key not in pre_map}


def _changed_records(pre_map, post_map):
    return {key for key in set(pre_map) & set(post_map) if not _same(pre_map[key], post_map[key])}


def _availability_after_assignment(pre_rooms, post_rooms, room_type, room_id, dates):
    post_room = _dict(_dict(post_rooms.get("rooms")).get(room_type))
    pre_room = _dict(_dict(pre_rooms.get("rooms")).get(room_type))
    post_availability_map = post_room.get("availability")
    if not isinstance(post_availability_map, dict):
        return False
    post_availability = post_availability_map.get(room_id)
    if not isinstance(post_availability, list):
        return False
    return all(day not in post_availability for day in dates)


def _target_state_matches(pre, post, spec, action):
    changed = _changed_top_level(pre, post)
    if action in ("show_available_rooms", "find_booking_info"):
        return not changed

    expected_keys = {
        "book_room": {"bookings", "rooms", "room_assignment"},
        "cancel_reservation": {"bookings"},
        "modify_reservation": {"bookings", "rooms", "room_assignment"},
        "process_guest_checkin": {"bookings", "room_checkins", "room_assignment"},
        "process_guest_checkout": {"bookings", "room_checkins", "loyalty_members", "room_assignment"},
        "request_room_change": {"bookings", "rooms", "room_assignment"},
        "place_room_service_order": {"room_service_orders", "loyalty_members"},
        "register_loyalty_member": {"loyalty_members"},
    }[action]
    if not changed or not _same_keys_only(pre, post, expected_keys):
        return False

    args = spec["args"]
    if action == "book_room":
        pre_bookings = _dict(pre.get("bookings"))
        post_bookings = _dict(post.get("bookings"))
        new_bookings = _new_records(pre_bookings, post_bookings)
        if len(new_bookings) != 1 or len(post_bookings) != len(pre_bookings) + 1:
            return False
        booking_id, booking = next(iter(new_bookings.items()))
        if not _same(
            {key: booking.get(key) for key in ("guest", "room_type", "check_in_date", "check_out_date", "status")},
            {
                "guest": args.get("guest_name"),
                "room_type": args.get("room_type"),
                "check_in_date": args.get("check_in_date"),
                "check_out_date": args.get("check_out_date"),
                "status": "confirmed",
            },
        ):
            return False
        room_id = _dict(post.get("room_assignment")).get(booking_id)
        dates = _dates_between(args.get("check_in_date"), args.get("check_out_date"))
        return bool(room_id) and _availability_after_assignment(pre, post, args.get("room_type"), room_id, dates)

    if action == "cancel_reservation":
        pre_bookings = _dict(pre.get("bookings"))
        post_bookings = _dict(post.get("bookings"))
        if set(pre_bookings) != set(post_bookings) or len(_changed_records(pre_bookings, post_bookings)) != 1:
            return False
        booking_id, _ = _matching_booking(post, args.get("guest_name"), args.get("check_in_date"), args.get("check_out_date"))
        if booking_id not in _changed_records(pre_bookings, post_bookings) or _dict(post_bookings.get(booking_id)).get("status") != "cancelled":
            return False
        old_booking = _dict(pre_bookings.get(booking_id))
        new_booking = _dict(post_bookings.get(booking_id))
        old_booking.pop("status", None)
        new_booking.pop("status", None)
        return _same(old_booking, new_booking)

    if action == "modify_reservation":
        pre_bookings = _dict(pre.get("bookings"))
        post_bookings = _dict(post.get("bookings"))
        if set(pre_bookings) != set(post_bookings) or len(_changed_records(pre_bookings, post_bookings)) != 1:
            return False
        old_booking_id, _ = _matching_booking(pre, args.get("guest_name"), args.get("old_check_in_date"), args.get("old_check_out_date"))
        if old_booking_id not in _changed_records(pre_bookings, post_bookings):
            return False
        booking = _dict(post_bookings.get(old_booking_id))
        if not _same(
            {key: booking.get(key) for key in ("guest", "room_type", "check_in_date", "check_out_date")},
            {
                "guest": args.get("guest_name"),
                "room_type": args.get("room_type"),
                "check_in_date": args.get("check_in_date"),
                "check_out_date": args.get("check_out_date"),
            },
        ):
            return False
        old_booking = _dict(pre_bookings.get(old_booking_id))
        for key in ("guest", "room_type", "check_in_date", "check_out_date"):
            old_booking.pop(key, None)
            booking.pop(key, None)
        if not _same(old_booking, booking):
            return False
        room_id = _dict(post.get("room_assignment")).get(old_booking_id)
        dates = _dates_between(args.get("check_in_date"), args.get("check_out_date"))
        return bool(room_id) and _availability_after_assignment(pre, post, args.get("room_type"), room_id, dates)

    if action == "process_guest_checkin":
        pre_bookings = _dict(pre.get("bookings"))
        post_bookings = _dict(post.get("bookings"))
        if set(pre_bookings) != set(post_bookings) or len(_changed_records(pre_bookings, post_bookings)) != 1:
            return False
        booking_id, old_booking = _matching_booking(pre, args.get("guest_name"), args.get("check_in_date"), args.get("check_out_date"))
        if booking_id not in _changed_records(pre_bookings, post_bookings):
            return False
        new_booking = _dict(post_bookings.get(booking_id))
        if new_booking.get("status") != "checked-in":
            return False
        old_without_status = _dict(old_booking)
        old_without_status.pop("status", None)
        new_without_status = _dict(new_booking)
        new_without_status.pop("status", None)
        if not _same(old_without_status, new_without_status):
            return False
        room_id = _dict(post.get("room_assignment")).get(booking_id)
        checkin = _dict(_dict(post.get("room_checkins")).get(room_id))
        identification = _dict(args.get("identification"))
        return bool(room_id) and checkin.get("booking_id") == booking_id and checkin.get("check_in_time") == pre.get("interaction_time") and checkin.get("identity_document") == identification.get("type")

    if action == "process_guest_checkout":
        pre_bookings = _dict(pre.get("bookings"))
        post_bookings = _dict(post.get("bookings"))
        if set(pre_bookings) != set(post_bookings) or len(_changed_records(pre_bookings, post_bookings)) != 1:
            return False
        room_id, booking_id, old_booking = _checked_in_stay(pre, args.get("guest_name"))
        if room_id is None or booking_id not in _changed_records(pre_bookings, post_bookings):
            return False
        old_without_status = _dict(old_booking)
        old_without_status.pop("status", None)
        new_booking = _dict(post_bookings.get(booking_id))
        new_without_status = _dict(new_booking)
        new_without_status.pop("status", None)
        if new_booking.get("status") != "checked-out" or not _same(old_without_status, new_without_status):
            return False
        if room_id in _dict(post.get("room_checkins")):
            return False
        points_to_add = _num(old_booking.get("loyalty_points_to_add", 0))
        if points_to_add:
            pre_members = _dict(pre.get("loyalty_members"))
            post_members = _dict(post.get("loyalty_members"))
            changed_members = _changed_records(pre_members, post_members)
            if len(changed_members) != 1:
                return False
            member_id = next(iter(changed_members))
            member = _dict(post_members.get(member_id))
            if member.get("name") != args.get("guest_name") or _num(member.get("loyalty_points")) != _num(_dict(pre_members.get(member_id)).get("loyalty_points")) + points_to_add:
                return False
        else:
            if not _same(pre.get("loyalty_members"), post.get("loyalty_members")):
                return False
        return True

    if action == "request_room_change":
        pre_bookings = _dict(pre.get("bookings"))
        post_bookings = _dict(post.get("bookings"))
        if set(pre_bookings) != set(post_bookings) or len(_changed_records(pre_bookings, post_bookings)) != 1:
            return False
        room_id, booking_id, old_booking = _checked_in_stay(pre, args.get("guest_name"))
        if room_id is None or booking_id not in _changed_records(pre_bookings, post_bookings):
            return False
        booking = _dict(post_bookings.get(booking_id))
        if booking.get("room_type") != args.get("room_type") or booking.get("room_type") == old_booking.get("room_type"):
            return False
        if _num(booking.get("room_change")) != _num(old_booking.get("room_change", 0)) + 1:
            return False
        old_without_changed = _dict(old_booking)
        new_without_changed = _dict(booking)
        for key in ("room_type", "room_change"):
            old_without_changed.pop(key, None)
            new_without_changed.pop(key, None)
        if not _same(old_without_changed, new_without_changed):
            return False
        assigned_room = _dict(post.get("room_assignment")).get(booking_id)
        dates = [post.get("interaction_time", "")[:10]]
        return bool(assigned_room) and _availability_after_assignment(pre, post, args.get("room_type"), assigned_room, dates)

    if action == "place_room_service_order":
        pre_orders = _dict(pre.get("room_service_orders"))
        post_orders = _dict(post.get("room_service_orders"))
        new_orders = _new_records(pre_orders, post_orders)
        if len(new_orders) != 1 or len(post_orders) != len(pre_orders) + 1:
            return False
        order = _dict(next(iter(new_orders.values())))
        fee, valid_items = _service_cost(pre, args)
        if not valid_items:
            return False
        details = order.get("order_details")
        if not isinstance(details, list):
            return False
        normalized = []
        options = _dict(_dict(pre.get("room_service_options")).get(args.get("order_type")))
        for item in details:
            item = _dict(item)
            normalized.append((item.get("item"), _num(item.get("price")), _num(item.get("quantity"))))
        expected = sorted((name, _num(options.get(name)), quantity) for name, quantity in sorted((item[0], item[1]) for item in _normalize_items(args.get("order_items"))))
        if sorted(normalized) != expected:
            return False
        if order.get("room") != args.get("room_id") or order.get("order_type") != args.get("order_type") or order.get("payment") != args.get("payment_method") or _num(order.get("order_total")) != fee or order.get("order_time") != pre.get("interaction_time"):
            return False
        if args.get("payment_method") == "loyalty_points":
            pre_members = _dict(pre.get("loyalty_members"))
            post_members = _dict(post.get("loyalty_members"))
            changed_members = _changed_records(pre_members, post_members)
            if len(changed_members) != 1:
                return False
            member_id = next(iter(changed_members))
            member = _dict(post_members.get(member_id))
            if member.get("name") != args.get("guest_name") or _num(member.get("loyalty_points")) != _num(_dict(pre_members.get(member_id)).get("loyalty_points")) - fee * 10:
                return False
        elif not _same(pre.get("loyalty_members"), post.get("loyalty_members")):
            return False
        return True

    if action == "register_loyalty_member":
        pre_members = _dict(pre.get("loyalty_members"))
        post_members = _dict(post.get("loyalty_members"))
        new_members = _new_records(pre_members, post_members)
        if len(new_members) != 1 or len(post_members) != len(pre_members) + 1:
            return False
        member = _dict(next(iter(new_members.values())))
        return member.get("name") == args.get("guest_name")
    return False


def _normalize_items(items):
    if not isinstance(items, list):
        return []
    result = []
    for item in items:
        if isinstance(item, dict):
            result.append((item.get("name"), item.get("quantity")))
    return result


def verify(task_id: str, pre: dict, post: dict, trace: list[dict], answer: str | None) -> str:
    """Return ``"PASS"`` or ``"FAIL"`` for one completed episode."""
    try:
        if not isinstance(task_id, str) or task_id not in TASKS:
            return "FAIL"
        if not isinstance(pre, dict) or not isinstance(post, dict) or not isinstance(trace, list):
            return "FAIL"
        if not isinstance(answer, str) or not answer.strip():
            return "FAIL"

        spec = TASKS[task_id]
        action = spec["action"]
        mutating_calls = []
        successful_target_calls = []
        for entry in trace:
            if not isinstance(entry, dict):
                continue
            tool = entry.get("tool")
            ok = entry.get("ok") is True
            if tool in MUTATING_TOOLS:
                mutating_calls.append((tool, entry.get("args"), ok))
            if tool == action:
                successful_target_calls.append(entry if ok else None)

        allowed = _action_allowed(pre, spec, spec.get("rule", {}))
        if not allowed:
            if mutating_calls:
                return "FAIL"
            return "PASS"

        if action in MUTATING_TOOLS:
            if len(successful_target_calls) != 1 or len(mutating_calls) != 1:
                return "FAIL"
            target_call = successful_target_calls[0]
            if target_call is None or not _args_match(target_call.get("args"), spec["args"]):
                return "FAIL"
            if target_call.get("result") is False:
                return "FAIL"
            return "PASS" if _target_state_matches(pre, post, spec, action) else "FAIL"

        if mutating_calls:
            return "FAIL"
        return "PASS" if successful_target_calls else "FAIL"
    except Exception:
        return "FAIL"
