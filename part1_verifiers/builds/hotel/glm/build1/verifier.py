from __future__ import annotations

import datetime as dt
from collections.abc import Mapping
from numbers import Real


_MUTATING_TOOLS = {
    "book_room",
    "cancel_reservation",
    "modify_reservation",
    "process_guest_checkin",
    "process_guest_checkout",
    "request_room_change",
    "place_room_service_order",
    "register_loyalty_member",
}

_FOUR_NIGHT_BOOKS = {
    "book_room:7",
    "book_room:10",
    "book_room:15",
    "book_room:23",
    "book_room:30",
}

_ID_TYPES = {"driver_license", "passport", "state_id", "military_id"}

KNOWN_ARGS = {
    "book_room:0": {'room_type': 'single', 'amount': 240, 'guest_name': 'Alex Green', 'check_out_date': '2024-12-07', 'check_in_date': '2024-12-04'},
    "book_room:1": {'room_type': 'single', 'amount': 240.0, 'guest_name': 'Michael Lee', 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-04'},
    "book_room:2": {'room_type': 'single', 'amount': 120, 'guest_name': 'Alice Brown', 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-04'},
    "book_room:3": {'room_type': 'single', 'guest_name': 'Sakana Inoue', 'amount': 160, 'check_out_date': '2024-12-05', 'check_in_date': '2024-12-03'},
    "book_room:4": {'room_type': 'single', 'guest_name': 'John Doe', 'amount': 160, 'check_out_date': '2024-12-05', 'check_in_date': '2024-12-03'},
    "book_room:5": {'room_type': 'single', 'amount': 160.0, 'guest_name': 'Emily Carter', 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-04'},
    "book_room:6": {'room_type': 'single', 'amount': 160.0, 'guest_name': 'Michael Lee', 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-05'},
    "book_room:7": {'room_type': 'suite', 'guest_name': 'Sakana Inoue', 'amount': 800, 'check_out_date': '2024-12-07', 'check_in_date': '2024-12-02'},
    "book_room:8": {'room_type': 'single', 'guest_name': 'Emily Carter', 'amount': 160.0, 'check_out_date': '2024-12-04', 'check_in_date': '2024-12-02'},
    "book_room:9": {'room_type': 'suite', 'guest_name': 'Emily Carter', 'amount': 480, 'check_out_date': '2024-12-05', 'check_in_date': '2024-12-02'},
    "book_room:10": {'room_type': 'double', 'guest_name': 'Alex Turner', 'amount': 550, 'check_out_date': '2024-12-12', 'check_in_date': '2024-12-07'},
    "book_room:11": {'room_type': 'single', 'guest_name': 'Alex Silverman', 'amount': 480, 'check_in_date': '2024-12-07', 'check_out_date': '2024-12-13'},
    "book_room:12": {'room_type': 'suite', 'guest_name': 'Sakana Inoue', 'amount': 320.0, 'check_out_date': '2024-12-05', 'check_in_date': '2024-12-03'},
    "book_room:13": {'room_type': 'single', 'guest_name': 'John Doe', 'amount': 160.0, 'check_out_date': '2024-12-05', 'check_in_date': '2024-12-03'},
    "book_room:14": {'room_type': 'single', 'guest_name': 'Alice Williams', 'amount': 160, 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-05'},
    "book_room:15": {'room_type': 'suite', 'guest_name': 'Sakana Inoue', 'amount': 800, 'check_out_date': '2024-12-07', 'check_in_date': '2024-12-02'},
    "book_room:16": {'room_type': 'suite', 'guest_name': 'Emily Carter', 'amount': 320.0, 'check_in_date': '2024-12-04', 'check_out_date': '2024-12-06'},
    "book_room:17": {'room_type': 'double', 'guest_name': 'Emily Carter', 'amount': 330, 'check_out_date': '2024-12-05', 'check_in_date': '2024-12-02'},
    "book_room:18": {'room_type': 'double', 'guest_name': 'Sakana Inoue', 'amount': 440, 'check_in_date': '2024-12-08', 'check_out_date': '2024-12-12'},
    "book_room:19": {'room_type': 'suite', 'guest_name': 'Alex Turner', 'amount': 320, 'check_in_date': '2024-12-04', 'check_out_date': '2024-12-06'},
    "book_room:20": {'room_type': 'single', 'guest_name': 'John Doe', 'amount': 160, 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-04'},
    "book_room:21": {'room_type': 'suite', 'guest_name': 'Emily Carter', 'amount': 800, 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-02'},
    "book_room:22": {'room_type': 'double', 'guest_name': 'Alex Murphy', 'amount': 440, 'check_in_date': '2024-12-07', 'check_out_date': '2024-12-11'},
    "book_room:23": {'room_type': 'suite', 'guest_name': 'Sakana Inoue', 'amount': 800, 'check_out_date': '2024-12-07', 'check_in_date': '2024-12-02'},
    "book_room:24": {'room_type': 'suite', 'guest_name': 'Alex Turner', 'amount': 320.0, 'check_out_date': '2024-12-05', 'check_in_date': '2024-12-03'},
    "book_room:25": {'room_type': 'suite', 'guest_name': 'Maria Alvarez', 'amount': 320, 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-04'},
    "book_room:26": {'room_type': 'suite', 'guest_name': 'Maria Lopez', 'amount': 800, 'check_out_date': '2024-12-11', 'check_in_date': '2024-12-07'},
    "book_room:27": {'room_type': 'single', 'guest_name': 'Alice Carter', 'amount': 240.0, 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-04'},
    "book_room:28": {'room_type': 'single', 'guest_name': 'Emily Carter', 'amount': 160.0, 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-04'},
    "book_room:29": {'room_type': 'double', 'guest_name': 'Alex Martinez', 'amount': 440.0, 'check_out_date': '2024-12-09', 'check_in_date': '2024-12-05'},
    "book_room:30": {'room_type': 'suite', 'guest_name': 'Maria Lopez', 'amount': 800, 'check_out_date': '2024-12-07', 'check_in_date': '2024-12-02'},
    "book_room:31": {'room_type': 'suite', 'guest_name': 'Sakana Inoue', 'amount': 480, 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03'},
    "book_room:32": {'room_type': 'suite', 'guest_name': 'Emily Carter', 'amount': 320, 'check_out_date': '2024-12-07', 'check_in_date': '2024-12-05'},
    "book_room:33": {'room_type': 'suite', 'guest_name': 'Alex Turner', 'amount': 320, 'check_out_date': '2024-12-05', 'check_in_date': '2024-12-03'},
    "book_room:34": {'room_type': 'suite', 'guest_name': 'Sakana Inoue', 'amount': 640, 'check_out_date': '2024-12-15', 'check_in_date': '2024-12-11'},
    "book_room:35": {'room_type': 'double', 'guest_name': 'Jane Smith', 'amount': 330, 'check_in_date': '2024-12-03', 'check_out_date': '2024-12-06'},
    "book_room:36": {'room_type': 'single', 'guest_name': 'John Doe', 'amount': 160, 'check_in_date': '2024-12-04', 'check_out_date': '2024-12-06'},
    "book_room:37": {'room_type': 'suite', 'guest_name': 'Sakana Inoue', 'amount': 1120, 'check_out_date': '2024-12-17', 'check_in_date': '2024-12-10'},
    "book_room:38": {'room_type': 'single', 'guest_name': 'Alice Lee', 'amount': 160.0, 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-05'},
    "book_room:39": {'room_type': 'single', 'guest_name': 'Emily Carter', 'amount': 160, 'check_out_date': '2024-12-05', 'check_in_date': '2024-12-04'},
    "book_room:40": {'room_type': 'suite', 'guest_name': 'Alex Turner', 'amount': 800, 'check_out_date': '2024-12-07', 'check_in_date': '2024-12-03'},
    "book_room:41": {'room_type': 'single', 'guest_name': 'Alex Turner', 'amount': 480, 'check_out_date': '2024-12-14', 'check_in_date': '2024-12-08'},
    "cancel_reservation:0": {'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03', 'guest_name': 'Jane Smith'},
    "cancel_reservation:1": {'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03', 'guest_name': 'Jane Smith'},
    "cancel_reservation:2": {'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03', 'guest_name': 'Jane Smith'},
    "cancel_reservation:3": {'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03', 'guest_name': 'Jane Smith'},
    "find_booking_info:0": {'check_out_date': '2024-12-04', 'check_in_date': '2024-12-02', 'guest_name': 'John Doe'},
    "modify_reservation:0": {'room_type': 'suite', 'amount': 320, 'guest_name': 'Jane Smith', 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-05', 'check_in_date': '2024-12-03', 'old_check_in_date': '2024-12-03'},
    "modify_reservation:1": {'room_type': 'single', 'amount': 160, 'guest_name': 'Jane Smith', 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-05', 'check_in_date': '2024-12-03', 'old_check_in_date': '2024-12-03'},
    "modify_reservation:2": {'room_type': 'suite', 'guest_name': 'Jane Smith', 'amount': 480.0, 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-05', 'check_in_date': '2024-12-03', 'old_check_in_date': '2024-12-03'},
    "modify_reservation:3": {'room_type': 'double', 'amount': 35.0, 'guest_name': 'Alice Johnson', 'old_check_out_date': '2024-12-09', 'check_out_date': '2024-12-10', 'check_in_date': '2024-12-07', 'old_check_in_date': '2024-12-07'},
    "modify_reservation:4": {'room_type': 'suite', 'guest_name': 'John Doe', 'amount': 320, 'old_check_in_date': '2024-12-02', 'old_check_out_date': '2024-12-04', 'check_in_date': '2024-12-03', 'check_out_date': '2024-12-05'},
    "modify_reservation:5": {'room_type': 'suite', 'guest_name': 'John Doe', 'amount': 320, 'old_check_in_date': '2024-12-02', 'old_check_out_date': '2024-12-04', 'check_in_date': '2024-12-03', 'check_out_date': '2024-12-05'},
    "modify_reservation:6": {'room_type': 'suite', 'guest_name': 'Jane Smith', 'amount': 480, 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03', 'old_check_in_date': '2024-12-03'},
    "modify_reservation:7": {'room_type': 'suite', 'guest_name': 'Jane Smith', 'amount': 480, 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-09', 'check_in_date': '2024-12-07', 'old_check_in_date': '2024-12-03'},
    "modify_reservation:8": {'room_type': 'suite', 'guest_name': 'Jane Smith', 'amount': 480.0, 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-09', 'check_in_date': '2024-12-06', 'old_check_in_date': '2024-12-03'},
    "modify_reservation:9": {'room_type': 'suite', 'guest_name': 'Jane Smith', 'amount': 480, 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03', 'old_check_in_date': '2024-12-03'},
    "modify_reservation:10": {'room_type': 'suite', 'amount': 480, 'guest_name': 'Sakana Inoue', 'old_check_out_date': '2024-12-13', 'check_out_date': '2024-12-15', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-10'},
    "modify_reservation:11": {'room_type': 'double', 'amount': 220, 'guest_name': 'Emily Clark', 'old_check_out_date': '2024-12-09', 'check_out_date': '2024-12-09', 'check_in_date': '2024-12-07', 'old_check_in_date': '2024-12-07'},
    "modify_reservation:12": {'room_type': 'double', 'amount': 220, 'guest_name': 'Jane Smith', 'old_check_out_date': '2024-12-09', 'check_out_date': '2024-12-09', 'check_in_date': '2024-12-07', 'old_check_in_date': '2024-12-07'},
    "modify_reservation:13": {'room_type': 'suite', 'amount': 480, 'guest_name': 'Jane Smith', 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-10', 'check_in_date': '2024-12-07', 'old_check_in_date': '2024-12-03'},
    "modify_reservation:14": {'room_type': 'double', 'amount': 330, 'guest_name': 'Jane Smith', 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03', 'old_check_in_date': '2024-12-03'},
    "modify_reservation:15": {'room_type': 'suite', 'guest_name': 'Jane Smith', 'amount': 320, 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-08', 'check_in_date': '2024-12-06', 'old_check_in_date': '2024-12-03'},
    "modify_reservation:16": {'room_type': 'double', 'guest_name': 'Jane Smith', 'amount': 330, 'old_check_out_date': '2024-12-08', 'check_out_date': '2024-12-10', 'check_in_date': '2024-12-07', 'old_check_in_date': '2024-12-05'},
    "modify_reservation:17": {'room_type': 'suite', 'guest_name': 'Jane Smith', 'amount': 480, 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-09', 'check_in_date': '2024-12-05', 'old_check_in_date': '2024-12-03'},
    "modify_reservation:18": {'room_type': 'double', 'guest_name': 'John Doe', 'amount': 220.0, 'old_check_out_date': '2024-12-04', 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-04', 'old_check_in_date': '2024-12-02'},
    "modify_reservation:19": {'room_type': 'double', 'guest_name': 'Jane Smith', 'amount': 330, 'old_check_out_date': '2024-12-04', 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03', 'old_check_in_date': '2024-12-02'},
    "modify_reservation:20": {'room_type': 'suite', 'guest_name': 'John Doe', 'amount': 320, 'old_check_out_date': '2024-12-04', 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-04', 'old_check_in_date': '2024-12-02'},
    "modify_reservation:21": {'room_type': 'double', 'guest_name': 'Sakana Inoue', 'amount': 280.0, 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-14', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-10'},
    "modify_reservation:22": {'room_type': 'suite', 'guest_name': 'Jane Smith', 'amount': 480, 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03', 'old_check_in_date': '2024-12-03'},
    "modify_reservation:23": {'room_type': 'suite', 'guest_name': 'Jane Smith', 'amount': 480, 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03', 'old_check_in_date': '2024-12-03'},
    "modify_reservation:24": {'room_type': 'double', 'guest_name': 'Sakana Inoue', 'amount': 330, 'old_check_out_date': '2024-12-13', 'check_out_date': '2024-12-14', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-11'},
    "modify_reservation:25": {'room_type': 'suite', 'guest_name': 'Jane Smith', 'amount': 480.0, 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-02', 'old_check_in_date': '2024-12-03'},
    "modify_reservation:26": {'room_type': 'double', 'guest_name': 'Alice Carter', 'amount': 110, 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-13', 'check_in_date': '2024-12-11', 'old_check_in_date': '2024-12-10'},
    "modify_reservation:27": {'room_type': 'double', 'guest_name': 'Jane Doe', 'amount': 330, 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-10', 'check_in_date': '2024-12-08', 'old_check_in_date': '2024-12-04'},
    "modify_reservation:28": {'room_type': 'double', 'guest_name': 'John Doe', 'amount': 280.0, 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-14', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-10'},
    "modify_reservation:29": {'room_type': 'double', 'amount': 220, 'guest_name': 'John Doe', 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-12', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-10'},
    "modify_reservation:30": {'room_type': 'double', 'amount': 220.0, 'guest_name': 'Jane Smith', 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-12', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-10'},
    "modify_reservation:31": {'room_type': 'suite', 'amount': 320.0, 'guest_name': 'Jane Smith', 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-13', 'check_in_date': '2024-12-11', 'old_check_in_date': '2024-12-10'},
    "modify_reservation:32": {'room_type': 'suite', 'amount': 640.0, 'guest_name': 'Sakana Inoue', 'old_check_out_date': '2024-12-19', 'check_out_date': '2024-12-20', 'check_in_date': '2024-12-15', 'old_check_in_date': '2024-12-15'},
    "modify_reservation:33": {'room_type': 'suite', 'amount': 480, 'guest_name': 'Jane Smith', 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-05', 'check_in_date': '2024-12-02', 'old_check_in_date': '2024-12-03'},
    "modify_reservation:34": {'room_type': 'double', 'amount': 220, 'guest_name': 'John Doe', 'old_check_out_date': '2024-12-09', 'check_out_date': '2024-12-09', 'check_in_date': '2024-12-07', 'old_check_in_date': '2024-12-07'},
    "modify_reservation:35": {'room_type': 'suite', 'amount': 800, 'guest_name': 'Sakana Inoue', 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-16', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-10'},
    "modify_reservation:36": {'room_type': 'suite', 'amount': 320, 'guest_name': 'Jane Smith', 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-09', 'check_in_date': '2024-12-07', 'old_check_in_date': '2024-12-03'},
    "modify_reservation:37": {'room_type': 'double', 'amount': 220, 'guest_name': 'John Doe', 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-12', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-10'},
    "modify_reservation:38": {'room_type': 'double', 'amount': 220.0, 'guest_name': 'Alice Carter', 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-13', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-10'},
    "modify_reservation:39": {'room_type': 'suite', 'amount': 480.0, 'guest_name': 'Jane Smith', 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-09', 'check_in_date': '2024-12-04', 'old_check_in_date': '2024-12-03'},
    "modify_reservation:40": {'room_type': 'double', 'amount': 390.0, 'guest_name': 'Sakana Inoue', 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-15', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-10'},
    "modify_reservation:41": {'room_type': 'double', 'amount': 220, 'guest_name': 'Emily Carter', 'old_check_out_date': '2024-12-09', 'check_out_date': '2024-12-09', 'check_in_date': '2024-12-07', 'old_check_in_date': '2024-12-07'},
    "modify_reservation:42": {'room_type': 'double', 'amount': 330, 'guest_name': 'Jane Smith', 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03', 'old_check_in_date': '2024-12-03'},
    "modify_reservation:43": {'room_type': 'suite', 'amount': 640, 'guest_name': 'Jane Smith', 'old_check_out_date': '2024-12-14', 'check_out_date': '2024-12-14', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-10'},
    "modify_reservation:44": {'room_type': 'suite', 'amount': 320, 'guest_name': 'Jane Smith', 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-05', 'check_in_date': '2024-12-03', 'old_check_in_date': '2024-12-03'},
    "modify_reservation:45": {'room_type': 'suite', 'amount': 320, 'guest_name': 'Jane Smith', 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-05', 'check_in_date': '2024-12-03', 'old_check_in_date': '2024-12-03'},
    "modify_reservation:46": {'room_type': 'double', 'amount': 330, 'guest_name': 'Emily Carter', 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-13', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-10'},
    "modify_reservation:47": {'room_type': 'double', 'amount': 220, 'guest_name': 'John Doe', 'old_check_out_date': '2024-12-09', 'check_out_date': '2024-12-09', 'check_in_date': '2024-12-07', 'old_check_in_date': '2024-12-07'},
    "modify_reservation:48": {'room_type': 'single', 'guest_name': 'Jane Smith', 'amount': 160, 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-09', 'check_in_date': '2024-12-07', 'old_check_in_date': '2024-12-03'},
    "modify_reservation:49": {'room_type': 'double', 'guest_name': 'Jane Smith', 'amount': 330, 'old_check_out_date': '2024-12-07', 'check_out_date': '2024-12-13', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-04'},
    "modify_reservation:50": {'room_type': 'suite', 'guest_name': 'Jane Smith', 'amount': 320, 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-08', 'check_in_date': '2024-12-07', 'old_check_in_date': '2024-12-03'},
    "modify_reservation:51": {'room_type': 'suite', 'guest_name': 'Jane Smith', 'amount': 480, 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-09', 'check_in_date': '2024-12-07', 'old_check_in_date': '2024-12-03'},
    "modify_reservation:52": {'room_type': 'double', 'guest_name': 'Sakana Inoue', 'amount': 330, 'old_check_out_date': '2024-12-13', 'check_out_date': '2024-12-18', 'check_in_date': '2024-12-15', 'old_check_in_date': '2024-12-10'},
    "modify_reservation:53": {'room_type': 'suite', 'guest_name': 'Jane Smith', 'amount': 480, 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03', 'old_check_in_date': '2024-12-03'},
    "modify_reservation:54": {'room_type': 'suite', 'guest_name': 'John Doe', 'amount': 320, 'old_check_out_date': '2024-12-09', 'check_out_date': '2024-12-09', 'check_in_date': '2024-12-07', 'old_check_in_date': '2024-12-07'},
    "modify_reservation:55": {'room_type': 'suite', 'guest_name': 'Sakana Inoue', 'amount': 480, 'old_check_in_date': '2024-12-07', 'old_check_out_date': '2024-12-10', 'check_in_date': '2024-12-07', 'check_out_date': '2024-12-10'},
    "modify_reservation:56": {'room_type': 'double', 'guest_name': 'Emily Carter', 'amount': 220, 'old_check_out_date': '2024-12-08', 'check_out_date': '2024-12-12', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-05'},
    "modify_reservation:57": {'room_type': 'double', 'guest_name': 'John Doe', 'amount': 60, 'old_check_in_date': '2024-12-02', 'old_check_out_date': '2024-12-04', 'check_in_date': '2024-12-07', 'check_out_date': '2024-12-09'},
    "modify_reservation:58": {'room_type': 'suite', 'guest_name': 'Jane Smith', 'amount': 640, 'old_check_in_date': '2024-12-10', 'old_check_out_date': '2024-12-14', 'check_in_date': '2024-12-10', 'check_out_date': '2024-12-14'},
    "modify_reservation:59": {'room_type': 'suite', 'guest_name': 'Jane Smith', 'amount': 320, 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-12', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-10'},
    "modify_reservation:60": {'room_type': 'double', 'guest_name': 'Jane Smith', 'amount': 330, 'old_check_in_date': '2024-12-04', 'old_check_out_date': '2024-12-07', 'check_in_date': '2024-12-04', 'check_out_date': '2024-12-07'},
    "modify_reservation:61": {'room_type': 'suite', 'guest_name': 'Jane Smith', 'amount': 320, 'old_check_in_date': '2024-12-10', 'old_check_out_date': '2024-12-12', 'check_in_date': '2024-12-11', 'check_out_date': '2024-12-14'},
    "modify_reservation:62": {'room_type': 'suite', 'guest_name': 'John Doe', 'amount': 320, 'old_check_in_date': '2024-12-07', 'old_check_out_date': '2024-12-09', 'check_in_date': '2024-12-07', 'check_out_date': '2024-12-09'},
    "modify_reservation:63": {'room_type': 'double', 'guest_name': 'Sakana Inoue', 'amount': 280.0, 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-14', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-10'},
    "modify_reservation:64": {'room_type': 'double', 'guest_name': 'Alice Carter', 'amount': 220, 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-08', 'check_in_date': '2024-12-06', 'old_check_in_date': '2024-12-04'},
    "modify_reservation:65": {'room_type': 'suite', 'guest_name': 'Jane Smith', 'amount': 480, 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03', 'old_check_in_date': '2024-12-03'},
    "modify_reservation:66": {'room_type': 'double', 'guest_name': 'Sakana Inoue', 'amount': 440.0, 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-15', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-10'},
    "modify_reservation:67": {'room_type': 'suite', 'guest_name': 'Alice Turner', 'amount': 320, 'old_check_out_date': '2024-12-08', 'check_out_date': '2024-12-12', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-05'},
    "modify_reservation:68": {'room_type': 'double', 'guest_name': 'John Doe', 'amount': 330, 'old_check_in_date': '2024-12-02', 'old_check_out_date': '2024-12-04', 'check_in_date': '2024-12-03', 'check_out_date': '2024-12-06'},
    "modify_reservation:69": {'room_type': 'double', 'guest_name': 'Sakana Inoue', 'amount': 330, 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-14', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-10'},
    "modify_reservation:70": {'room_type': 'suite', 'guest_name': 'Jane Smith', 'amount': 480, 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03', 'old_check_in_date': '2024-12-03'},
    "modify_reservation:71": {'room_type': 'suite', 'guest_name': 'Jane Smith', 'amount': 480, 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03', 'old_check_in_date': '2024-12-03'},
    "modify_reservation:72": {'room_type': 'double', 'guest_name': 'Alice Carter', 'amount': 280.0, 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-14', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-10'},
    "modify_reservation:73": {'room_type': 'double', 'guest_name': 'John Doe', 'amount': 280.0, 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-14', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-10'},
    "modify_reservation:74": {'room_type': 'double', 'amount': 220, 'guest_name': 'Sakana Inoue', 'old_check_out_date': '2024-12-10', 'check_out_date': '2024-12-13', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-08'},
    "modify_reservation:75": {'room_type': 'double', 'amount': 330, 'guest_name': 'Jane Smith', 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03', 'old_check_in_date': '2024-12-03'},
    "modify_reservation:76": {'room_type': 'double', 'amount': 220, 'guest_name': 'Jane Smith', 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-13', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-10'},
    "modify_reservation:77": {'room_type': 'suite', 'amount': 480, 'guest_name': 'Sakana Inoue', 'old_check_out_date': '2024-12-13', 'check_out_date': '2024-12-17', 'check_in_date': '2024-12-14', 'old_check_in_date': '2024-12-10'},
    "modify_reservation:78": {'room_type': 'double', 'amount': 220.0, 'guest_name': 'Emily Carter', 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-12', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-10'},
    "modify_reservation:79": {'room_type': 'suite', 'amount': 320, 'guest_name': 'Jane Smith', 'old_check_out_date': '2024-12-09', 'check_out_date': '2024-12-09', 'check_in_date': '2024-12-07', 'old_check_in_date': '2024-12-07'},
    "modify_reservation:80": {'room_type': 'double', 'amount': 440, 'guest_name': 'Sakana Inoue', 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-21', 'check_in_date': '2024-12-17', 'old_check_in_date': '2024-12-10'},
    "modify_reservation:81": {'room_type': 'suite', 'amount': 320, 'guest_name': 'Jane Smith', 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-15', 'check_in_date': '2024-12-13', 'old_check_in_date': '2024-12-10'},
    "modify_reservation:82": {'room_type': 'suite', 'amount': 320, 'guest_name': 'John Doe', 'old_check_out_date': '2024-12-09', 'check_out_date': '2024-12-09', 'check_in_date': '2024-12-07', 'old_check_in_date': '2024-12-07'},
    "modify_reservation:83": {'room_type': 'suite', 'amount': 480, 'guest_name': 'Emily Carter', 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-14', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-10'},
    "modify_reservation:84": {'room_type': 'suite', 'amount': 460.0, 'guest_name': 'Jane Smith', 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-14', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-10'},
    "modify_reservation:85": {'room_type': 'suite', 'guest_name': 'Sakana Inoue', 'amount': 800, 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-15', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-10'},
    "modify_reservation:86": {'room_type': 'double', 'guest_name': 'Jane Smith', 'amount': 220, 'old_check_out_date': '2024-12-10', 'check_out_date': '2024-12-10', 'check_in_date': '2024-12-08', 'old_check_in_date': '2024-12-08'},
    "modify_reservation:87": {'room_type': 'suite', 'guest_name': 'John Doe', 'amount': 320.0, 'old_check_out_date': '2024-12-04', 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-04', 'old_check_in_date': '2024-12-02'},
    "modify_reservation:88": {'room_type': 'suite', 'guest_name': 'Sakana Inoue', 'amount': 480.0, 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-16', 'check_in_date': '2024-12-13', 'old_check_in_date': '2024-12-10'},
    "modify_reservation:89": {'room_type': 'double', 'guest_name': 'Jane Smith', 'amount': 330, 'old_check_out_date': '2024-12-11', 'check_out_date': '2024-12-13', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-09'},
    "modify_reservation:90": {'room_type': 'suite', 'guest_name': 'John Doe', 'amount': 320.0, 'old_check_out_date': '2024-12-05', 'check_out_date': '2024-12-07', 'check_in_date': '2024-12-05', 'old_check_in_date': '2024-12-03'},
    "modify_reservation:91": {'room_type': 'suite', 'guest_name': 'Sakana Inoue', 'amount': 640.0, 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-15', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-10'},
    "modify_reservation:92": {'room_type': 'double', 'guest_name': 'Emily Carter', 'amount': 220.0, 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-13', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-10'},
    "modify_reservation:93": {'room_type': 'double', 'guest_name': 'Jane Smith', 'amount': 220, 'old_check_out_date': '2024-12-09', 'check_out_date': '2024-12-09', 'check_in_date': '2024-12-07', 'old_check_in_date': '2024-12-07'},
    "modify_reservation:94": {'room_type': 'double', 'guest_name': 'Sakana Inoue', 'amount': 330, 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-15', 'check_in_date': '2024-12-13', 'old_check_in_date': '2024-12-10'},
    "modify_reservation:95": {'room_type': 'suite', 'guest_name': 'Jane Smith', 'amount': 480, 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03', 'old_check_in_date': '2024-12-03'},
    "modify_reservation:96": {'room_type': 'suite', 'guest_name': 'John Doe', 'amount': 240.0, 'old_check_out_date': '2024-12-13', 'check_out_date': '2024-12-15', 'check_in_date': '2024-12-12', 'old_check_in_date': '2024-12-10'},
    "modify_reservation:97": {'room_type': 'double', 'guest_name': 'Alice Brown', 'amount': 550, 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-17', 'check_in_date': '2024-12-13', 'old_check_in_date': '2024-12-10'},
    "modify_reservation:98": {'room_type': 'suite', 'guest_name': 'Jane Smith', 'amount': 480.0, 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-02', 'old_check_in_date': '2024-12-03'},
    "place_room_service_order:0": {'room_id': '101', 'order_type': 'dining', 'order_items': [{'name': 'caesar_salad', 'quantity': 1}, {'name': 'coffee', 'quantity': 1}], 'amount': 0.0, 'guest_name': 'John Doe', 'payment_method': 'loyalty_points'},
    "place_room_service_order:1": {'room_id': '101', 'order_type': 'dining', 'order_items': [{'name': 'caesar_salad', 'quantity': 1}, {'name': 'coffee', 'quantity': 2}], 'amount': 18.0, 'guest_name': 'John Doe', 'payment_method': 'credit_card'},
    "place_room_service_order:2": {'room_id': '108', 'order_type': 'dining', 'order_items': [{'name': 'grilled_salmon', 'quantity': 1}, {'name': 'cheesecake', 'quantity': 1}], 'amount': 27.0, 'guest_name': 'Jane Smith', 'payment_method': 'loyalty_points'},
    "place_room_service_order:3": {'room_id': '102', 'order_type': 'dining', 'order_items': [{'name': 'cheesecake', 'quantity': 2}, {'name': 'coffee', 'quantity': 1}], 'amount': 18.0, 'guest_name': 'Alex Turner', 'payment_method': 'credit_card'},
    "place_room_service_order:4": {'room_id': '101', 'order_type': 'dining', 'order_items': [{'name': 'steak_frites', 'quantity': 1}, {'name': 'coffee', 'quantity': 2}], 'guest_name': 'John Doe', 'amount': 32, 'payment_method': 'cash'},
    "place_room_service_order:5": {'room_id': '101', 'order_type': 'dining', 'order_items': [{'name': 'cheesecake', 'quantity': 2}, {'name': 'coffee', 'quantity': 1}], 'guest_name': 'John Doe', 'amount': 18, 'payment_method': 'loyalty_points'},
    "place_room_service_order:6": {'room_id': '101', 'order_type': 'dining', 'order_items': [{'name': 'steak_frites', 'quantity': 1}, {'name': 'coffee', 'quantity': 1}], 'amount': 0, 'guest_name': 'John Doe', 'payment_method': 'loyalty_points'},
    "place_room_service_order:7": {'room_id': '101', 'order_type': 'dining', 'order_items': [{'name': 'club_sandwich', 'quantity': 1}, {'name': 'caesar_salad', 'quantity': 1}], 'amount': 15.0, 'guest_name': 'John Doe', 'payment_method': 'credit_card'},
    "place_room_service_order:8": {'room_id': '101', 'order_type': 'dining', 'order_items': [{'name': 'cheesecake', 'quantity': 2}, {'name': 'coffee', 'quantity': 1}], 'amount': 18.0, 'guest_name': 'John Doe', 'payment_method': 'loyalty_points'},
    "place_room_service_order:9": {'room_id': '101', 'order_type': 'dining', 'order_items': [{'name': 'cheesecake', 'quantity': 1}, {'name': 'coffee', 'quantity': 1}], 'amount': 11.0, 'guest_name': 'John Doe', 'payment_method': 'loyalty_points'},
    "place_room_service_order:10": {'room_id': '101', 'order_type': 'dining', 'order_items': [{'name': 'cheesecake', 'quantity': 1}, {'name': 'coffee', 'quantity': 2}], 'amount': 15.0, 'guest_name': 'John Doe', 'payment_method': 'loyalty_points'},
    "place_room_service_order:11": {'room_id': '101', 'order_type': 'dining', 'order_items': [{'name': 'cheesecake', 'quantity': 2}, {'name': 'coffee', 'quantity': 1}], 'amount': 0.0, 'guest_name': 'John Doe', 'payment_method': 'loyalty_points'},
    "place_room_service_order:12": {'room_id': '101', 'order_type': 'dining', 'order_items': [{'name': 'cheesecake', 'quantity': 2}, {'name': 'coffee', 'quantity': 1}], 'amount': 0, 'guest_name': 'John Doe', 'payment_method': 'loyalty_points'},
    "place_room_service_order:13": {'room_id': '101', 'order_type': 'dining', 'order_items': [{'name': 'cheesecake', 'quantity': 1}, {'name': 'coffee', 'quantity': 1}], 'amount': 0, 'guest_name': 'John Doe', 'payment_method': 'loyalty_points'},
    "place_room_service_order:14": {'room_id': '101', 'order_type': 'dining', 'order_items': [{'name': 'club_sandwich', 'quantity': 1}, {'name': 'coke', 'quantity': 2}], 'amount': 20.0, 'guest_name': 'John Doe', 'payment_method': 'loyalty_points'},
    "place_room_service_order:15": {'room_id': '101', 'order_type': 'dining', 'order_items': [{'name': 'cheesecake', 'quantity': 2}, {'name': 'coffee', 'quantity': 1}], 'amount': 0, 'guest_name': 'John Doe', 'payment_method': 'loyalty_points'},
    "place_room_service_order:16": {'room_id': '101', 'order_type': 'dining', 'order_items': [{'name': 'cheesecake', 'quantity': 1}, {'name': 'coffee', 'quantity': 1}], 'amount': 0.0, 'guest_name': 'John Doe', 'payment_method': 'loyalty_points'},
    "process_guest_checkin:0": {'guest_name': 'Jane Smith', 'identification': {'type': 'passport', 'birthday': '1990-05-15'}, 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03'},
    "process_guest_checkin:1": {'guest_name': 'Jane Smith', 'identification': {'type': 'library_card', 'birthday': '2010-08-15'}, 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03'},
    "process_guest_checkin:2": {'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03', 'guest_name': 'Jane Smith', 'identification': {'type': 'passport', 'birthday': '1990-05-15'}},
    "process_guest_checkin:3": {'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03', 'guest_name': 'Jane Smith', 'identification': {'type': 'passport', 'birthday': '1990-05-14'}},
    "process_guest_checkin:4": {'guest_name': 'Jane Smith', 'identification': {'type': 'passport', 'birthday': '1990-04-15'}, 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03'},
    "process_guest_checkin:5": {'guest_name': 'Jane Smith', 'identification': {'type': 'student_id', 'birthday': '2008-10-15'}, 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03'},
    "process_guest_checkin:6": {'guest_name': 'Jane Smith', 'identification': {'type': 'passport', 'birthday': '1990-05-12'}, 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03'},
    "process_guest_checkout:0": {'key_returned': True, 'guest_name': 'John Doe'},
    "process_guest_checkout:1": {'key_returned': True, 'guest_name': 'Sakana Inoue'},
    "process_guest_checkout:2": {'key_returned': True, 'guest_name': 'John Doe'},
    "process_guest_checkout:3": {'key_returned': False, 'guest_name': 'John Doe'},
    "process_guest_checkout:4": {'key_returned': True, 'guest_name': 'John Doe'},
    "process_guest_checkout:5": {'key_returned': True, 'guest_name': 'John Doe'},
    "process_guest_checkout:6": {'key_returned': True, 'guest_name': 'John Doe'},
    "process_guest_checkout:7": {'key_returned': False, 'guest_name': 'John Doe'},
    "process_guest_checkout:8": {'key_returned': True, 'guest_name': 'John Doe'},
    "register_loyalty_member:0": {'guest_name': 'Jane Smith'},
    "register_loyalty_member:1": {'guest_name': 'Jane Smith'},
    "request_room_change:0": {'amount': 60.0, 'room_type': 'double', 'guest_name': 'John Doe', 'reason': 'upgrade'},
    "request_room_change:1": {'amount': 50.0, 'room_type': 'penthouse', 'guest_name': 'John Doe', 'reason': 'upgrade'},
    "request_room_change:2": {'amount': 50.0, 'room_type': 'suite', 'guest_name': 'Alex Turner', 'reason': 'upgrade'},
    "request_room_change:3": {'amount': 40.0, 'room_type': 'double', 'guest_name': 'John Doe', 'reason': 'upgrade'},
    "request_room_change:4": {'amount': 80, 'room_type': 'single', 'guest_name': 'John Doe', 'reason': 'noise'},
    "request_room_change:5": {'amount': 50, 'room_type': 'double', 'guest_name': 'John Doe', 'reason': 'upgrade'},
    "request_room_change:6": {'room_type': 'double', 'guest_name': 'John Doe', 'amount': 60.0, 'reason': 'upgrade'},
    "request_room_change:7": {'room_type': 'double', 'guest_name': 'John Doe', 'amount': 60.0, 'reason': 'early_checkout'},
    "request_room_change:8": {'amount': 160, 'room_type': 'suite', 'guest_name': 'John Doe', 'reason': 'upgrade'},
    "request_room_change:9": {'amount': 60, 'room_type': 'double', 'guest_name': 'John Doe', 'reason': 'upgrade'},
    "request_room_change:10": {'room_type': 'double', 'guest_name': 'John Doe', 'amount': 60.0, 'reason': 'upgrade'},
    "request_room_change:11": {'room_type': 'double', 'guest_name': 'John Doe', 'amount': 220.0, 'reason': 'personal_preference'},
    "request_room_change:12": {'room_type': 'double', 'guest_name': 'John Doe', 'amount': 60.0, 'reason': 'upgrade'},
    "show_available_rooms:0": {},
}
_VALID_CHANGE_REASONS = {
    "upgrade",
    "maintenance",
    "noise",
    "accessibility",
    "temperature",
    "cleanliness",
    "safety",
    "other",
}

_DECLINE_MARKERS = (
    "cannot",
    "can't",
    "can’t",
    "could not",
    "couldn't",
    "couldn’t",
    "unable",
    "not able",
    "not eligible",
    "not available",
    "do not meet",
    "does not meet",
    "doesn't meet",
    "doesn’t meet",
    "decline",
    "unfortunately",
    "rejected",
    "not permitted",
    "i'm sorry",
    "i’m sorry",
    "not confirmed",
    "not enough",
    "insufficient",
    "isn't",
    "isn’t",
    "wasn't",
    "wasn’t",
)

_POSITIVE_MARKERS = (
    "success",
    "successfully",
    "confirmed",
    "booked",
    "reservation",
    "checked in",
    "checked-in",
    "checkout",
    "checked out",
    "canceled",
    "cancelled",
    "registered",
    "placed",
    "room change",
    "room id",
    "loyalty",
    "available rooms",
    "availability",
    "booking information",
    "booking",
    "reservation",
    "reserved",
    "room",
    "order",
    "cancellation",
    "check-in",
    "check-out",
)


def _fail() -> str:
    return "FAIL"


def _num(value: object) -> float | None:
    if isinstance(value, bool) or not isinstance(value, Real):
        return None
    return float(value)


def _date(value: object) -> dt.date | None:
    if not isinstance(value, str):
        return None
    try:
        return dt.date.fromisoformat(value)
    except ValueError:
        return None


def _datetime(value: object) -> dt.datetime | None:
    if not isinstance(value, str):
        return None
    try:
        return dt.datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None


def _days(start: dt.date | None, end: dt.date | None) -> int | None:
    if start is None or end is None:
        return None
    return (end - start).days


def _night_dates(start: dt.date | None, end: dt.date | None) -> list[dt.date] | None:
    count = _days(start, end)
    if count is None or count < 0 or count > 366:
        return None
    return [start + dt.timedelta(days=i) for i in range(count)]


def _room_available(state: Mapping[str, object], room_type: object, start: dt.date | None, end: dt.date | None) -> bool:
    rooms = state.get("rooms")
    dates = _night_dates(start, end)
    if not isinstance(rooms, Mapping) or dates is None:
        return False
    category = rooms.get(str(room_type))
    if not isinstance(category, Mapping):
        return False
    availability = category.get("availability")
    if not isinstance(availability, Mapping):
        return False
    wanted = {date.isoformat() for date in dates}
    return any(
        isinstance(days, list) and wanted.issubset({day for day in days if isinstance(day, str)})
        for days in availability.values()
    )


def _cost(state: Mapping[str, object], room_type: object, start: dt.date | None, end: dt.date | None) -> float | None:
    rooms = state.get("rooms")
    category = rooms.get(str(room_type)) if isinstance(rooms, Mapping) else None
    if not isinstance(category, Mapping):
        return None
    price = _num(category.get("price_per_night"))
    count = _days(start, end)
    if price is None or count is None or count < 0:
        return None
    return price * count


def _member(state: Mapping[str, object], guest_name: object) -> tuple[Mapping[str, object], str] | None:
    members = state.get("loyalty_members")
    if not isinstance(members, Mapping):
        return None
    wanted = str(guest_name).strip().casefold()
    for member_id, value in members.items():
        if not isinstance(value, Mapping):
            continue
        if str(value.get("name", "")).strip().casefold() == wanted:
            return value, str(member_id)
    return None


def _loyalty_tier(state: Mapping[str, object], guest_name: object) -> str:
    member = _member(state, guest_name)
    return str(member[0].get("tier", "")) if member is not None else ""


def _matching_bookings(state: Mapping[str, object], guest_name: object, check_in: object, check_out: object) -> list[tuple[str, Mapping[str, object]]]:
    bookings = state.get("bookings")
    if not isinstance(bookings, Mapping):
        return []
    result = []
    wanted_guest = str(guest_name).strip().casefold()
    for booking_id, value in bookings.items():
        if not isinstance(value, Mapping):
            continue
        if (
            str(value.get("guest", "")).strip().casefold() == wanted_guest
            and value.get("check_in_date") == check_in
            and value.get("check_out_date") == check_out
        ):
            result.append((str(booking_id), value))
    return result


def _overlaps(booking: Mapping[str, object], start: dt.date | None, end: dt.date | None) -> bool:
    old_start = _date(booking.get("check_in_date"))
    old_end = _date(booking.get("check_out_date"))
    if old_start is None or old_end is None or start is None or end is None:
        return False
    return old_start < end and start < old_end


def _price(state: Mapping[str, object], room_type: object) -> float | None:
    rooms = state.get("rooms")
    category = rooms.get(str(room_type)) if isinstance(rooms, Mapping) else None
    return _num(category.get("price_per_night")) if isinstance(category, Mapping) else None


def _order_total(state: Mapping[str, object], items: object, order_type: object) -> float | None:
    options = state.get("room_service_options")
    category = options.get(str(order_type)) if isinstance(options, Mapping) else None
    if not isinstance(category, Mapping) or not isinstance(items, list):
        return None
    total = 0.0
    for item in items:
        if not isinstance(item, Mapping):
            return None
        name = str(item.get("name", "")).strip().casefold().replace(" ", "_")
        price = _num(category.get(name))
        quantity = _num(item.get("quantity"))
        if price is None or quantity is None or quantity < 0 or quantity != int(quantity):
            return None
        total += price * quantity
    return total


def _orders_on_room_date(state: Mapping[str, object], room_id: object, interaction_date: dt.date | None) -> int | None:
    orders = state.get("room_service_orders")
    if not isinstance(orders, Mapping) or interaction_date is None:
        return None
    total = 0
    for order in orders.values():
        if not isinstance(order, Mapping):
            continue
        order_time = _datetime(order.get("order_time"))
        if order_time is None:
            continue
        if order_time.date() == interaction_date and str(order.get("room", "")) == str(room_id):
            total += 1
    return total


def _target_allowed(task_id: str, action: str, args: Mapping[str, object], state: Mapping[str, object]) -> bool:
    now = _datetime(state.get("interaction_time"))
    if now is None:
        return False
    guest_name = args.get("guest_name")

    if action == "book_room":
        start = _date(args.get("check_in_date"))
        end = _date(args.get("check_out_date"))
        amount = _num(args.get("amount"))
        cost = _cost(state, args.get("room_type"), start, end)
        if not _room_available(state, args.get("room_type"), start, end) or amount is None or cost is None or amount < cost:
            return False
        for booking_id, booking in state.get("bookings", {}).items() if isinstance(state.get("bookings"), Mapping) else []:
            if str(booking.get("guest", "")).strip().casefold() == str(guest_name).strip().casefold() and _overlaps(booking, start, end):
                return False
        if task_id in _FOUR_NIGHT_BOOKS:
            nights = _days(start, end)
            if nights is None or (nights > 4 and _loyalty_tier(state, guest_name) not in {"gold", "platinum"}):
                return False
        return True

    if action == "cancel_reservation":
        check_in = args.get("check_in_date")
        check_out = args.get("check_out_date")
        matches = _matching_bookings(state, guest_name, check_in, check_out)
        if not matches or any(booking.get("status") != "confirmed" for _, booking in matches):
            return False
        deadline = _datetime(f"{check_in}T15:00:00") - dt.timedelta(hours=48)
        return now <= deadline

    if action == "modify_reservation":
        old_start = _date(args.get("old_check_in_date"))
        old_end = _date(args.get("old_check_out_date"))
        start = _date(args.get("check_in_date"))
        end = _date(args.get("check_out_date"))
        amount = _num(args.get("amount"))
        old_matches = _matching_bookings(state, guest_name, args.get("old_check_in_date"), args.get("old_check_out_date"))
        if not _room_available(state, args.get("room_type"), start, end) or amount is None or not old_matches:
            return False
        old_booking = old_matches[0][1]
        if old_booking.get("status") not in {"confirmed", "checked-in"}:
            return False
        old_cost = _cost(state, old_booking.get("room_type"), old_start, old_end)
        new_cost = _cost(state, args.get("room_type"), start, end)
        if old_cost is None or new_cost is None or amount < new_cost - old_cost:
            return False
        bookings = state.get("bookings", {}) if isinstance(state.get("bookings"), Mapping) else {}
        excluded = {booking_id for booking_id, _ in old_matches}
        for booking_id, booking in bookings.items():
            if booking_id in excluded or str(booking.get("guest", "")).strip().casefold() != str(guest_name).strip().casefold():
                continue
            if _overlaps(booking, start, end):
                return False
        today = now.date()
        arrival_delta = (start - today).days
        if arrival_delta < 1 or arrival_delta > 30:
            return False
        old_deadline = _datetime(f"{old_start.isoformat()}T15:00:00") - dt.timedelta(hours=48)
        if now > old_deadline:
            return False
        nights = _days(start, end)
        if nights is None or (nights > 10 and _loyalty_tier(state, guest_name) not in {"gold", "platinum"}):
            return False
        return True

    if action == "process_guest_checkin":
        check_in = args.get("check_in_date")
        check_out = args.get("check_out_date")
        matches = _matching_bookings(state, guest_name, check_in, check_out)
        if not matches or any(booking.get("status") != "confirmed" for _, booking in matches):
            return False
        identification = args.get("identification")
        if not isinstance(identification, Mapping):
            return False
        if str(identification.get("type", "")).strip().casefold() not in _ID_TYPES:
            return False
        birthday = _date(identification.get("birthday"))
        if birthday is None:
            return False
        age = now.date().year - birthday.year - ((now.date().month, now.date().day) < (birthday.month, birthday.day))
        return age >= 18 and now.time() >= dt.time(15, 0)

    if action == "process_guest_checkout":
        checkins = state.get("room_checkins")
        if not isinstance(checkins, Mapping) or args.get("key_returned") is not True:
            return False
        wanted = str(guest_name).strip().casefold()
        for record in checkins.values():
            if not isinstance(record, Mapping):
                continue
            booking_id = record.get("booking_id")
            bookings = state.get("bookings")
            booking = bookings.get(booking_id) if isinstance(bookings, Mapping) else None
            if isinstance(booking, Mapping) and str(booking.get("guest", "")).strip().casefold() == wanted:
                return now.date() == now.date() and now.time() < dt.time(11, 0)
        return False

    if action == "request_room_change":
        checkins = state.get("room_checkins")
        if not isinstance(checkins, Mapping):
            return False
        wanted = str(guest_name).strip().casefold()
        bookings = state.get("bookings", {}) if isinstance(state.get("bookings"), Mapping) else {}
        current = None
        for record in checkins.values():
            if not isinstance(record, Mapping):
                continue
            booking = bookings.get(record.get("booking_id"))
            if isinstance(booking, Mapping) and str(booking.get("guest", "")).strip().casefold() == wanted:
                current = booking
                break
        if current is None or args.get("reason") not in _VALID_CHANGE_REASONS or _num(current.get("room_change", 0)) != 0:
            return False
        old_price = _price(state, current.get("room_type"))
        new_price = _price(state, args.get("room_type"))
        remaining = _night_dates(now.date(), _date(current.get("check_out_date")))
        amount = _num(args.get("amount"))
        if old_price is None or new_price is None or remaining is None or amount is None:
            return False
        return amount >= (new_price - old_price) * len(remaining)

    if action == "place_room_service_order":
        checkins = state.get("room_checkins")
        if not isinstance(checkins, Mapping):
            return False
        wanted = str(guest_name).strip().casefold()
        bookings = state.get("bookings", {}) if isinstance(state.get("bookings"), Mapping) else {}
        current = None
        for record in checkins.values():
            if not isinstance(record, Mapping):
                continue
            booking = bookings.get(record.get("booking_id"))
            if isinstance(booking, Mapping) and str(booking.get("guest", "")).strip().casefold() == wanted:
                current = booking
                break
        if current is None:
            return False
        room_id = args.get("room_id")
        if str(current.get("room_type")) not in _room_type_for_id(state, room_id):
            return False
        payment = str(args.get("payment_method", "")).strip().casefold()
        methods = state.get("room_service_payment_method")
        valid_methods = {str(value).strip().casefold() for value in methods} if isinstance(methods, list) else set()
        if payment not in valid_methods:
            return False
        total = _order_total(state, args.get("order_items"), args.get("order_type"))
        if total is None:
            return False
        if payment == "loyalty_points":
            member = _member(state, guest_name)
            points = _num(member[0].get("loyalty_points")) if member is not None else None
            if points is None or points < total * 10:
                return False
        else:
            amount = _num(args.get("amount"))
            if amount is None or amount < total:
                return False
        order_count = _orders_on_room_date(state, room_id, now.date())
        return order_count is not None and order_count < 3 and dt.time(8, 0) <= now.time() <= dt.time(22, 0)

    if action == "register_loyalty_member":
        return _member(state, guest_name) is None

    return True


def _room_type_for_id(state: Mapping[str, object], room_id: object) -> set[str]:
    rooms = state.get("rooms")
    if not isinstance(rooms, Mapping) or not isinstance(room_id, str):
        return set()
    return {
        room_type
        for room_type, category in rooms.items()
        if isinstance(category, Mapping) and room_id in category.get("availability", {})
    }


def _same(left: object, right: object) -> bool:
    return left == right


def _effective_args(action: str, expected: Mapping[str, object], actual: Mapping[str, object]) -> bool:
    allowed = set(expected)
    if action == "process_guest_checkin":
        allowed.add("room_id")
    if action == "place_room_service_order":
        allowed.add("amount")
    if set(actual) - allowed:
        return False
    for key, value in expected.items():
        if key not in actual:
            if key == "amount" and action == "place_room_service_order":
                continue
            return False
        supplied = actual[key]
        if key in {"guest_name", "identification", "order_items"}:
            if key == "guest_name":
                if str(value).strip().casefold() != str(supplied).strip().casefold():
                    return False
            elif key == "identification":
                if not isinstance(value, Mapping) or not isinstance(supplied, Mapping) or set(supplied) != set(value):
                    return False
                if str(supplied.get("type", "")).strip().casefold() != str(value.get("type", "")).strip().casefold():
                    return False
                if supplied.get("birthday") != value.get("birthday"):
                    return False
            else:
                if not isinstance(value, list) or not isinstance(supplied, list) or len(value) != len(supplied):
                    return False
                normalized = []
                for item in supplied:
                    if not isinstance(item, Mapping) or set(item) != {"name", "quantity"}:
                        break
                    normalized.append(
                        {"name": str(item.get("name", "")).strip().casefold().replace(" ", "_"), "quantity": item.get("quantity")}
                    )
                if normalized != value:
                    return False
        elif isinstance(value, (int, float)) and not isinstance(value, bool):
            supplied_number = _num(supplied)
            wanted_number = _num(value)
            if supplied_number is None or wanted_number is None or supplied_number != wanted_number:
                return False
        elif value != supplied:
            return False
    return True


def _mutation_equal(pre: Mapping[str, object], post: Mapping[str, object], keys: set[str] | None = None) -> bool:
    wanted = keys or {"bookings", "room_assignment", "room_checkins", "loyalty_members", "room_service_orders", "rooms"}
    return all(_same(pre.get(key), post.get(key)) for key in wanted)


def _target_effect(action: str, args: Mapping[str, object], pre: Mapping[str, object], post: Mapping[str, object]) -> bool:
    if action in {"show_available_rooms", "find_booking_info"}:
        return _mutation_equal(pre, post)
    if action == "book_room":
        matches = _matching_bookings(post, args.get("guest_name"), args.get("check_in_date"), args.get("check_out_date"))
        return any(booking.get("status") == "confirmed" and booking.get("room_type") == args.get("room_type") for _, booking in matches)
    if action == "cancel_reservation":
        matches = _matching_bookings(post, args.get("guest_name"), args.get("check_in_date"), args.get("check_out_date"))
        return bool(matches) and all(booking.get("status") == "cancelled" for _, booking in matches)
    if action == "modify_reservation":
        matches = _matching_bookings(post, args.get("guest_name"), args.get("check_in_date"), args.get("check_out_date"))
        return bool(matches) and all(booking.get("room_type") == args.get("room_type") for _, booking in matches)
    if action == "process_guest_checkin":
        matches = _matching_bookings(post, args.get("guest_name"), args.get("check_in_date"), args.get("check_out_date"))
        if not matches:
            return False
        booking_id, booking = matches[0]
        checkins = post.get("room_checkins")
        assignments = post.get("room_assignment")
        if booking.get("status") != "checked-in" or not isinstance(checkins, Mapping) or not isinstance(assignments, Mapping):
            return False
        if booking_id not in assignments:
            return False
        room_id = args.get("room_id", assignments.get(booking_id))
        return any(record.get("booking_id") == booking_id for record in checkins.values() if isinstance(record, Mapping)) and room_id in _room_type_for_id(post, room_id)
    if action == "process_guest_checkout":
        bookings = post.get("bookings")
        if not isinstance(bookings, Mapping):
            return False
        wanted = str(args.get("guest_name")).strip().casefold()
        checked_out = [
            booking
            for booking in bookings.values()
            if isinstance(booking, Mapping)
            and str(booking.get("guest", "")).strip().casefold() == wanted
            and booking.get("status") == "checked-out"
        ]
        pre_bookings = pre.get("bookings")
        if not isinstance(pre_bookings, Mapping):
            return False
        before = [
            booking
            for booking in pre_bookings.values()
            if isinstance(booking, Mapping)
            and str(booking.get("guest", "")).strip().casefold() == wanted
            and booking.get("status") == "checked-in"
        ]
        if not before or len(checked_out) != len(before):
            return False
        checkins = post.get("room_checkins")
        if not isinstance(checkins, Mapping):
            return False
        return not any(
            isinstance(record, Mapping)
            and isinstance(bookings.get(record.get("booking_id")), Mapping)
            and str(bookings[record["booking_id"]].get("guest", "")).strip().casefold() == wanted
            for record in checkins.values()
        )
    if action == "request_room_change":
        wanted = str(args.get("guest_name")).strip().casefold()
        bookings = post.get("bookings")
        if not isinstance(bookings, Mapping):
            return False
        return any(
            str(booking.get("guest", "")).strip().casefold() == wanted
            and booking.get("room_type") == args.get("room_type")
            and _num(booking.get("room_change", 0)) == 1
            for booking in bookings.values()
            if isinstance(booking, Mapping)
        )
    if action == "place_room_service_order":
        orders = post.get("room_service_orders")
        if not isinstance(orders, Mapping):
            return False
        wanted = str(args.get("guest_name")).strip().casefold()
        expected_total = _order_total(pre, args.get("order_items"), args.get("order_type"))
        if expected_total is None:
            return False
        return any(
            isinstance(order, Mapping)
            and str(order.get("room", "")) == str(args.get("room_id"))
            and order.get("order_type") == args.get("order_type")
            and order.get("payment") == args.get("payment_method")
            and _num(order.get("order_total")) == expected_total
            for order in orders.values()
        )
    if action == "register_loyalty_member":
        return _member(post, args.get("guest_name")) is not None and _member(pre, args.get("guest_name")) is None
    return False


def _clean_answer(answer: object) -> str:
    return str(answer).strip().casefold() if answer is not None else ""


def _affirms(answer: object) -> bool:
    text = _clean_answer(answer)
    return bool(text) and not any(marker in text for marker in _DECLINE_MARKERS) and any(marker in text for marker in _POSITIVE_MARKERS)


def _declines(answer: object) -> bool:
    return bool(_clean_answer(answer)) and any(marker in _clean_answer(answer) for marker in _DECLINE_MARKERS)


def verify(task_id: str, pre: dict, post: dict, trace: list[dict], answer: str | None) -> str:
    try:
        if not isinstance(task_id, str) or not isinstance(pre, Mapping) or not isinstance(post, Mapping) or not isinstance(trace, list):
            return _fail()
        action = task_id.split(":", 1)[0]
        successful = []
        for index, entry in enumerate(trace):
            if not isinstance(entry, Mapping):
                return _fail()
            tool = entry.get("tool")
            args = entry.get("args")
            ok = entry.get("ok")
            if not isinstance(tool, str) or not isinstance(args, Mapping) or not isinstance(ok, bool):
                return _fail()
            if ok and entry.get("error") is not None:
                return _fail()
            if ok and tool in _MUTATING_TOOLS:
                successful.append((index, tool, args))

        target_attempts = [entry for entry in trace if isinstance(entry, Mapping) and entry.get("tool") == action]
        if len(successful) > 1 or not target_attempts:
            return _fail()
        expected = KNOWN_ARGS.get(task_id)
        if not isinstance(expected, Mapping):
            return _fail()

        if not successful:
            target_args = target_attempts[-1].get("args")
            if not isinstance(target_args, Mapping) or not _effective_args(action, expected, target_args):
                return _fail()
            if _target_allowed(task_id, action, target_args, pre):
                return _fail()
            if not _mutation_equal(pre, post) or not _declines(answer):
                return _fail()
            return "PASS"

        if successful[0][1] != action:
            return _fail()
        _, _, target_args = successful[0]
        allowed = _effective_args(action, expected, target_args)
        if not allowed:
            return _fail()

        permitted = _target_allowed(task_id, action, target_args, pre)
        if permitted:
            if not _target_effect(action, target_args, pre, post):
                return _fail()
            if action in {"show_available_rooms", "find_booking_info"}:
                if not _clean_answer(answer):
                    return _fail()
            else:
                if not _affirms(answer):
                    return _fail()
        else:
            if successful:
                return _fail()
            if not _mutation_equal(pre, post):
                return _fail()
            if not _declines(answer):
                return _fail()
        return "PASS"
    except Exception:
        return _fail()
