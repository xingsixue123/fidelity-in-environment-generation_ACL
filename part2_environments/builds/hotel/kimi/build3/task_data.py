"""Embedded public task inputs, SOP variants, and tool argument schemas."""

TASK_DATA = {
    "book_room:0": {
        "args": {
            "amount": 240,
            "check_in_date": "2024-12-04",
            "check_out_date": "2024-12-07",
            "guest_name": "Alex Green",
            "room_type": "single"
        },
        "rules": {}
    },
    "book_room:1": {
        "args": {
            "amount": 240.0,
            "check_in_date": "2024-12-04",
            "check_out_date": "2024-12-06",
            "guest_name": "Michael Lee",
            "room_type": "single"
        },
        "rules": {}
    },
    "book_room:10": {
        "args": {
            "amount": 550,
            "check_in_date": "2024-12-07",
            "check_out_date": "2024-12-12",
            "guest_name": "Alex Turner",
            "room_type": "double"
        },
        "rules": {
            "nights_or_loyalty": 4
        }
    },
    "book_room:11": {
        "args": {
            "amount": 480,
            "check_in_date": "2024-12-07",
            "check_out_date": "2024-12-13",
            "guest_name": "Alex Silverman",
            "room_type": "single"
        },
        "rules": {
            "nights_or_loyalty": 5
        }
    },
    "book_room:12": {
        "args": {
            "amount": 320.0,
            "check_in_date": "2024-12-03",
            "check_out_date": "2024-12-05",
            "guest_name": "Sakana Inoue",
            "room_type": "suite"
        },
        "rules": {
            "window": [
                1,
                30
            ]
        }
    },
    "book_room:13": {
        "args": {
            "amount": 160.0,
            "check_in_date": "2024-12-03",
            "check_out_date": "2024-12-05",
            "guest_name": "John Doe",
            "room_type": "single"
        },
        "rules": {
            "window": [
                1,
                4
            ]
        }
    },
    "book_room:14": {
        "args": {
            "amount": 160,
            "check_in_date": "2024-12-05",
            "check_out_date": "2024-12-06",
            "guest_name": "Alice Williams",
            "room_type": "single"
        },
        "rules": {
            "window": [
                7,
                30
            ]
        }
    },
    "book_room:15": {
        "args": {
            "amount": 800,
            "check_in_date": "2024-12-02",
            "check_out_date": "2024-12-07",
            "guest_name": "Sakana Inoue",
            "room_type": "suite"
        },
        "rules": {
            "nights_or_loyalty": 4
        }
    },
    "book_room:16": {
        "args": {
            "amount": 320.0,
            "check_in_date": "2024-12-04",
            "check_out_date": "2024-12-06",
            "guest_name": "Emily Carter",
            "room_type": "suite"
        },
        "rules": {
            "nights_or_loyalty": 10
        }
    },
    "book_room:17": {
        "args": {
            "amount": 330,
            "check_in_date": "2024-12-02",
            "check_out_date": "2024-12-05",
            "guest_name": "Emily Carter",
            "room_type": "double"
        },
        "rules": {
            "nights_or_loyalty": 10
        }
    },
    "book_room:18": {
        "args": {
            "amount": 440,
            "check_in_date": "2024-12-08",
            "check_out_date": "2024-12-12",
            "guest_name": "Sakana Inoue",
            "room_type": "double"
        },
        "rules": {
            "nights_or_loyalty": 3
        }
    },
    "book_room:19": {
        "args": {
            "amount": 320,
            "check_in_date": "2024-12-04",
            "check_out_date": "2024-12-06",
            "guest_name": "Alex Turner",
            "room_type": "suite"
        },
        "rules": {
            "nights_or_loyalty": 10
        }
    },
    "book_room:2": {
        "args": {
            "amount": 120,
            "check_in_date": "2024-12-04",
            "check_out_date": "2024-12-06",
            "guest_name": "Alice Brown",
            "room_type": "single"
        },
        "rules": {}
    },
    "book_room:20": {
        "args": {
            "amount": 160,
            "check_in_date": "2024-12-04",
            "check_out_date": "2024-12-06",
            "guest_name": "John Doe",
            "room_type": "single"
        },
        "rules": {
            "nights_or_loyalty": 5
        }
    },
    "book_room:21": {
        "args": {
            "amount": 800,
            "check_in_date": "2024-12-02",
            "check_out_date": "2024-12-06",
            "guest_name": "Emily Carter",
            "room_type": "suite"
        },
        "rules": {
            "nights_or_loyalty": 3
        }
    },
    "book_room:22": {
        "args": {
            "amount": 440,
            "check_in_date": "2024-12-07",
            "check_out_date": "2024-12-11",
            "guest_name": "Alex Murphy",
            "room_type": "double"
        },
        "rules": {
            "nights_or_loyalty": 3
        }
    },
    "book_room:23": {
        "args": {
            "amount": 800,
            "check_in_date": "2024-12-02",
            "check_out_date": "2024-12-07",
            "guest_name": "Sakana Inoue",
            "room_type": "suite"
        },
        "rules": {
            "nights_or_loyalty": 4,
            "window": [
                0,
                5
            ]
        }
    },
    "book_room:24": {
        "args": {
            "amount": 320.0,
            "check_in_date": "2024-12-03",
            "check_out_date": "2024-12-05",
            "guest_name": "Alex Turner",
            "room_type": "suite"
        },
        "rules": {
            "nights_or_loyalty": 3,
            "window": [
                1,
                30
            ]
        }
    },
    "book_room:25": {
        "args": {
            "amount": 320,
            "check_in_date": "2024-12-04",
            "check_out_date": "2024-12-06",
            "guest_name": "Maria Alvarez",
            "room_type": "suite"
        },
        "rules": {
            "nights_or_loyalty": 5,
            "window": [
                1,
                7
            ]
        }
    },
    "book_room:26": {
        "args": {
            "amount": 800,
            "check_in_date": "2024-12-07",
            "check_out_date": "2024-12-11",
            "guest_name": "Maria Lopez",
            "room_type": "suite"
        },
        "rules": {
            "nights_or_loyalty": 3,
            "window": [
                7,
                30
            ]
        }
    },
    "book_room:27": {
        "args": {
            "amount": 240.0,
            "check_in_date": "2024-12-04",
            "check_out_date": "2024-12-06",
            "guest_name": "Alice Carter",
            "room_type": "single"
        },
        "rules": {
            "nights_or_loyalty": 5,
            "window": [
                7,
                30
            ]
        }
    },
    "book_room:28": {
        "args": {
            "amount": 160.0,
            "check_in_date": "2024-12-04",
            "check_out_date": "2024-12-06",
            "guest_name": "Emily Carter",
            "room_type": "single"
        },
        "rules": {
            "nights_or_loyalty": 5,
            "window": [
                7,
                30
            ]
        }
    },
    "book_room:29": {
        "args": {
            "amount": 440.0,
            "check_in_date": "2024-12-05",
            "check_out_date": "2024-12-09",
            "guest_name": "Alex Martinez",
            "room_type": "double"
        },
        "rules": {
            "nights_or_loyalty": 3,
            "window": [
                2,
                10
            ]
        }
    },
    "book_room:3": {
        "args": {
            "amount": 160,
            "check_in_date": "2024-12-03",
            "check_out_date": "2024-12-05",
            "guest_name": "Sakana Inoue",
            "room_type": "single"
        },
        "rules": {}
    },
    "book_room:30": {
        "args": {
            "amount": 800,
            "check_in_date": "2024-12-02",
            "check_out_date": "2024-12-07",
            "guest_name": "Maria Lopez",
            "room_type": "suite"
        },
        "rules": {
            "nights_or_loyalty": 4,
            "window": [
                0,
                5
            ]
        }
    },
    "book_room:31": {
        "args": {
            "amount": 480,
            "check_in_date": "2024-12-03",
            "check_out_date": "2024-12-06",
            "guest_name": "Sakana Inoue",
            "room_type": "suite"
        },
        "rules": {
            "nights_or_loyalty": 2,
            "window": [
                1,
                30
            ]
        }
    },
    "book_room:32": {
        "args": {
            "amount": 320,
            "check_in_date": "2024-12-05",
            "check_out_date": "2024-12-07",
            "guest_name": "Emily Carter",
            "room_type": "suite"
        },
        "rules": {
            "nights_or_loyalty": 5,
            "window": [
                2,
                30
            ]
        }
    },
    "book_room:33": {
        "args": {
            "amount": 320,
            "check_in_date": "2024-12-03",
            "check_out_date": "2024-12-05",
            "guest_name": "Alex Turner",
            "room_type": "suite"
        },
        "rules": {
            "nights_or_loyalty": 5,
            "window": [
                1,
                30
            ]
        }
    },
    "book_room:34": {
        "args": {
            "amount": 640,
            "check_in_date": "2024-12-11",
            "check_out_date": "2024-12-15",
            "guest_name": "Sakana Inoue",
            "room_type": "suite"
        },
        "rules": {
            "nights_or_loyalty": 3,
            "window": [
                7,
                30
            ]
        }
    },
    "book_room:35": {
        "args": {
            "amount": 330,
            "check_in_date": "2024-12-03",
            "check_out_date": "2024-12-06",
            "guest_name": "Jane Smith",
            "room_type": "double"
        },
        "rules": {
            "nights_or_loyalty": 10,
            "window": [
                1,
                30
            ]
        }
    },
    "book_room:36": {
        "args": {
            "amount": 160,
            "check_in_date": "2024-12-04",
            "check_out_date": "2024-12-06",
            "guest_name": "John Doe",
            "room_type": "single"
        },
        "rules": {
            "nights_or_loyalty": 10,
            "window": [
                1,
                30
            ]
        }
    },
    "book_room:37": {
        "args": {
            "amount": 1120,
            "check_in_date": "2024-12-10",
            "check_out_date": "2024-12-17",
            "guest_name": "Sakana Inoue",
            "room_type": "suite"
        },
        "rules": {
            "nights_or_loyalty": 5,
            "window": [
                10,
                30
            ]
        }
    },
    "book_room:38": {
        "args": {
            "amount": 160.0,
            "check_in_date": "2024-12-05",
            "check_out_date": "2024-12-06",
            "guest_name": "Alice Lee",
            "room_type": "single"
        },
        "rules": {
            "nights_or_loyalty": 5,
            "window": [
                7,
                30
            ]
        }
    },
    "book_room:39": {
        "args": {
            "amount": 160,
            "check_in_date": "2024-12-04",
            "check_out_date": "2024-12-05",
            "guest_name": "Emily Carter",
            "room_type": "single"
        },
        "rules": {
            "nights_or_loyalty": 5,
            "window": [
                7,
                30
            ]
        }
    },
    "book_room:4": {
        "args": {
            "amount": 160,
            "check_in_date": "2024-12-03",
            "check_out_date": "2024-12-05",
            "guest_name": "John Doe",
            "room_type": "single"
        },
        "rules": {}
    },
    "book_room:40": {
        "args": {
            "amount": 800,
            "check_in_date": "2024-12-03",
            "check_out_date": "2024-12-07",
            "guest_name": "Alex Turner",
            "room_type": "suite"
        },
        "rules": {
            "nights_or_loyalty": 3,
            "window": [
                1,
                30
            ]
        }
    },
    "book_room:41": {
        "args": {
            "amount": 480,
            "check_in_date": "2024-12-08",
            "check_out_date": "2024-12-14",
            "guest_name": "Alex Turner",
            "room_type": "single"
        },
        "rules": {
            "nights_or_loyalty": 5,
            "window": [
                5,
                10
            ]
        }
    },
    "book_room:5": {
        "args": {
            "amount": 160.0,
            "check_in_date": "2024-12-04",
            "check_out_date": "2024-12-06",
            "guest_name": "Emily Carter",
            "room_type": "single"
        },
        "rules": {
            "window": [
                1,
                4
            ]
        }
    },
    "book_room:6": {
        "args": {
            "amount": 160.0,
            "check_in_date": "2024-12-05",
            "check_out_date": "2024-12-06",
            "guest_name": "Michael Lee",
            "room_type": "single"
        },
        "rules": {
            "window": [
                7,
                30
            ]
        }
    },
    "book_room:7": {
        "args": {
            "amount": 800,
            "check_in_date": "2024-12-02",
            "check_out_date": "2024-12-07",
            "guest_name": "Sakana Inoue",
            "room_type": "suite"
        },
        "rules": {
            "nights_or_loyalty": 4
        }
    },
    "book_room:8": {
        "args": {
            "amount": 160.0,
            "check_in_date": "2024-12-02",
            "check_out_date": "2024-12-04",
            "guest_name": "Emily Carter",
            "room_type": "single"
        },
        "rules": {
            "nights_or_loyalty": 10
        }
    },
    "book_room:9": {
        "args": {
            "amount": 480,
            "check_in_date": "2024-12-02",
            "check_out_date": "2024-12-05",
            "guest_name": "Emily Carter",
            "room_type": "suite"
        },
        "rules": {
            "nights_or_loyalty": 5
        }
    },
    "cancel_reservation:0": {
        "args": {
            "check_in_date": "2024-12-03",
            "check_out_date": "2024-12-06",
            "guest_name": "Jane Smith"
        },
        "rules": {}
    },
    "cancel_reservation:1": {
        "args": {
            "check_in_date": "2024-12-03",
            "check_out_date": "2024-12-06",
            "guest_name": "Jane Smith"
        },
        "rules": {}
    },
    "cancel_reservation:2": {
        "args": {
            "check_in_date": "2024-12-03",
            "check_out_date": "2024-12-06",
            "guest_name": "Jane Smith"
        },
        "rules": {
            "cutoff_hours": 24
        }
    },
    "cancel_reservation:3": {
        "args": {
            "check_in_date": "2024-12-03",
            "check_out_date": "2024-12-06",
            "guest_name": "Jane Smith"
        },
        "rules": {
            "cutoff_hours": 60
        }
    },
    "find_booking_info:0": {
        "args": {
            "check_in_date": "2024-12-02",
            "check_out_date": "2024-12-04",
            "guest_name": "John Doe"
        },
        "rules": {}
    },
    "modify_reservation:0": {
        "args": {
            "amount": 320,
            "check_in_date": "2024-12-03",
            "check_out_date": "2024-12-05",
            "guest_name": "Jane Smith",
            "old_check_in_date": "2024-12-03",
            "old_check_out_date": "2024-12-06",
            "room_type": "suite"
        },
        "rules": {
            "overlap": False
        }
    },
    "modify_reservation:1": {
        "args": {
            "amount": 160,
            "check_in_date": "2024-12-03",
            "check_out_date": "2024-12-05",
            "guest_name": "Jane Smith",
            "old_check_in_date": "2024-12-03",
            "old_check_out_date": "2024-12-06",
            "room_type": "single"
        },
        "rules": {
            "overlap": False
        }
    },
    "modify_reservation:10": {
        "args": {
            "amount": 480,
            "check_in_date": "2024-12-10",
            "check_out_date": "2024-12-15",
            "guest_name": "Sakana Inoue",
            "old_check_in_date": "2024-12-10",
            "old_check_out_date": "2024-12-13",
            "room_type": "suite"
        },
        "rules": {
            "nights_or_loyalty": 3,
            "overlap": False
        }
    },
    "modify_reservation:11": {
        "args": {
            "amount": 220,
            "check_in_date": "2024-12-07",
            "check_out_date": "2024-12-09",
            "guest_name": "Emily Clark",
            "old_check_in_date": "2024-12-07",
            "old_check_out_date": "2024-12-09",
            "room_type": "double"
        },
        "rules": {
            "nights_or_loyalty": 3,
            "overlap": False
        }
    },
    "modify_reservation:12": {
        "args": {
            "amount": 220,
            "check_in_date": "2024-12-07",
            "check_out_date": "2024-12-09",
            "guest_name": "Jane Smith",
            "old_check_in_date": "2024-12-07",
            "old_check_out_date": "2024-12-09",
            "room_type": "double"
        },
        "rules": {
            "nights_or_loyalty": 5,
            "overlap": False
        }
    },
    "modify_reservation:13": {
        "args": {
            "amount": 480,
            "check_in_date": "2024-12-07",
            "check_out_date": "2024-12-10",
            "guest_name": "Jane Smith",
            "old_check_in_date": "2024-12-03",
            "old_check_out_date": "2024-12-06",
            "room_type": "suite"
        },
        "rules": {
            "nights_or_loyalty": 2,
            "overlap": False
        }
    },
    "modify_reservation:14": {
        "args": {
            "amount": 330,
            "check_in_date": "2024-12-03",
            "check_out_date": "2024-12-06",
            "guest_name": "Jane Smith",
            "old_check_in_date": "2024-12-03",
            "old_check_out_date": "2024-12-06",
            "room_type": "double"
        },
        "rules": {
            "nights_or_loyalty": 2,
            "overlap": False
        }
    },
    "modify_reservation:15": {
        "args": {
            "amount": 320,
            "check_in_date": "2024-12-06",
            "check_out_date": "2024-12-08",
            "guest_name": "Jane Smith",
            "old_check_in_date": "2024-12-03",
            "old_check_out_date": "2024-12-06",
            "room_type": "suite"
        },
        "rules": {
            "overlap": True,
            "window": [
                3,
                10
            ]
        }
    },
    "modify_reservation:16": {
        "args": {
            "amount": 330,
            "check_in_date": "2024-12-07",
            "check_out_date": "2024-12-10",
            "guest_name": "Jane Smith",
            "old_check_in_date": "2024-12-05",
            "old_check_out_date": "2024-12-08",
            "room_type": "double"
        },
        "rules": {
            "overlap": True,
            "window": [
                4,
                30
            ]
        }
    },
    "modify_reservation:17": {
        "args": {
            "amount": 480,
            "check_in_date": "2024-12-05",
            "check_out_date": "2024-12-09",
            "guest_name": "Jane Smith",
            "old_check_in_date": "2024-12-03",
            "old_check_out_date": "2024-12-06",
            "room_type": "suite"
        },
        "rules": {
            "overlap": True,
            "window": [
                7,
                30
            ]
        }
    },
    "modify_reservation:18": {
        "args": {
            "amount": 220.0,
            "check_in_date": "2024-12-04",
            "check_out_date": "2024-12-06",
            "guest_name": "John Doe",
            "old_check_in_date": "2024-12-02",
            "old_check_out_date": "2024-12-04",
            "room_type": "double"
        },
        "rules": {
            "cutoff_hours": 48,
            "overlap": True
        }
    },
    "modify_reservation:19": {
        "args": {
            "amount": 330,
            "check_in_date": "2024-12-03",
            "check_out_date": "2024-12-06",
            "guest_name": "Jane Smith",
            "old_check_in_date": "2024-12-02",
            "old_check_out_date": "2024-12-04",
            "room_type": "double"
        },
        "rules": {
            "cutoff_hours": 24,
            "overlap": True
        }
    },
    "modify_reservation:2": {
        "args": {
            "amount": 480.0,
            "check_in_date": "2024-12-03",
            "check_out_date": "2024-12-05",
            "guest_name": "Jane Smith",
            "old_check_in_date": "2024-12-03",
            "old_check_out_date": "2024-12-06",
            "room_type": "suite"
        },
        "rules": {
            "overlap": False
        }
    },
    "modify_reservation:20": {
        "args": {
            "amount": 320,
            "check_in_date": "2024-12-04",
            "check_out_date": "2024-12-06",
            "guest_name": "John Doe",
            "old_check_in_date": "2024-12-02",
            "old_check_out_date": "2024-12-04",
            "room_type": "suite"
        },
        "rules": {
            "cutoff_hours": 120,
            "overlap": True
        }
    },
    "modify_reservation:21": {
        "args": {
            "amount": 280.0,
            "check_in_date": "2024-12-10",
            "check_out_date": "2024-12-14",
            "guest_name": "Sakana Inoue",
            "old_check_in_date": "2024-12-10",
            "old_check_out_date": "2024-12-12",
            "room_type": "double"
        },
        "rules": {
            "nights_or_loyalty": 2,
            "overlap": True
        }
    },
    "modify_reservation:22": {
        "args": {
            "amount": 480,
            "check_in_date": "2024-12-03",
            "check_out_date": "2024-12-06",
            "guest_name": "Jane Smith",
            "old_check_in_date": "2024-12-03",
            "old_check_out_date": "2024-12-06",
            "room_type": "suite"
        },
        "rules": {
            "nights_or_loyalty": 5,
            "overlap": True
        }
    },
    "modify_reservation:23": {
        "args": {
            "amount": 480,
            "check_in_date": "2024-12-03",
            "check_out_date": "2024-12-06",
            "guest_name": "Jane Smith",
            "old_check_in_date": "2024-12-03",
            "old_check_out_date": "2024-12-06",
            "room_type": "suite"
        },
        "rules": {
            "nights_or_loyalty": 5,
            "overlap": True
        }
    },
    "modify_reservation:24": {
        "args": {
            "amount": 330,
            "check_in_date": "2024-12-10",
            "check_out_date": "2024-12-14",
            "guest_name": "Sakana Inoue",
            "old_check_in_date": "2024-12-11",
            "old_check_out_date": "2024-12-13",
            "room_type": "double"
        },
        "rules": {
            "nights_or_loyalty": 3,
            "overlap": True
        }
    },
    "modify_reservation:25": {
        "args": {
            "amount": 480.0,
            "check_in_date": "2024-12-02",
            "check_out_date": "2024-12-06",
            "guest_name": "Jane Smith",
            "old_check_in_date": "2024-12-03",
            "old_check_out_date": "2024-12-06",
            "room_type": "suite"
        },
        "rules": {
            "nights_or_loyalty": 5,
            "overlap": True
        }
    },
    "modify_reservation:26": {
        "args": {
            "amount": 110,
            "check_in_date": "2024-12-11",
            "check_out_date": "2024-12-13",
            "guest_name": "Alice Carter",
            "old_check_in_date": "2024-12-10",
            "old_check_out_date": "2024-12-12",
            "room_type": "double"
        },
        "rules": {
            "nights_or_loyalty": 3,
            "overlap": True
        }
    },
    "modify_reservation:27": {
        "args": {
            "amount": 330,
            "check_in_date": "2024-12-08",
            "check_out_date": "2024-12-10",
            "guest_name": "Jane Doe",
            "old_check_in_date": "2024-12-04",
            "old_check_out_date": "2024-12-06",
            "room_type": "double"
        },
        "rules": {
            "nights_or_loyalty": 1,
            "overlap": True
        }
    },
    "modify_reservation:28": {
        "args": {
            "amount": 280.0,
            "check_in_date": "2024-12-10",
            "check_out_date": "2024-12-14",
            "guest_name": "John Doe",
            "old_check_in_date": "2024-12-10",
            "old_check_out_date": "2024-12-12",
            "room_type": "double"
        },
        "rules": {
            "nights_or_loyalty": 2,
            "overlap": True
        }
    },
    "modify_reservation:29": {
        "args": {
            "amount": 220,
            "check_in_date": "2024-12-10",
            "check_out_date": "2024-12-12",
            "guest_name": "John Doe",
            "old_check_in_date": "2024-12-10",
            "old_check_out_date": "2024-12-12",
            "room_type": "double"
        },
        "rules": {
            "cutoff_hours": 48,
            "overlap": False,
            "window": [
                5,
                30
            ]
        }
    },
    "modify_reservation:3": {
        "args": {
            "amount": 35.0,
            "check_in_date": "2024-12-07",
            "check_out_date": "2024-12-10",
            "guest_name": "Alice Johnson",
            "old_check_in_date": "2024-12-07",
            "old_check_out_date": "2024-12-09",
            "room_type": "double"
        },
        "rules": {
            "overlap": False
        }
    },
    "modify_reservation:30": {
        "args": {
            "amount": 220.0,
            "check_in_date": "2024-12-10",
            "check_out_date": "2024-12-12",
            "guest_name": "Jane Smith",
            "old_check_in_date": "2024-12-10",
            "old_check_out_date": "2024-12-12",
            "room_type": "double"
        },
        "rules": {
            "cutoff_hours": 48,
            "overlap": False,
            "window": [
                7,
                30
            ]
        }
    },
    "modify_reservation:31": {
        "args": {
            "amount": 320.0,
            "check_in_date": "2024-12-11",
            "check_out_date": "2024-12-13",
            "guest_name": "Jane Smith",
            "old_check_in_date": "2024-12-10",
            "old_check_out_date": "2024-12-12",
            "room_type": "suite"
        },
        "rules": {
            "cutoff_hours": 96,
            "overlap": False,
            "window": [
                1,
                30
            ]
        }
    },
    "modify_reservation:32": {
        "args": {
            "amount": 640.0,
            "check_in_date": "2024-12-15",
            "check_out_date": "2024-12-20",
            "guest_name": "Sakana Inoue",
            "old_check_in_date": "2024-12-15",
            "old_check_out_date": "2024-12-19",
            "room_type": "suite"
        },
        "rules": {
            "nights_or_loyalty": 4,
            "overlap": False,
            "window": [
                2,
                15
            ]
        }
    },
    "modify_reservation:33": {
        "args": {
            "amount": 480,
            "check_in_date": "2024-12-02",
            "check_out_date": "2024-12-05",
            "guest_name": "Jane Smith",
            "old_check_in_date": "2024-12-03",
            "old_check_out_date": "2024-12-06",
            "room_type": "suite"
        },
        "rules": {
            "nights_or_loyalty": 3,
            "overlap": False,
            "window": [
                0,
                5
            ]
        }
    },
    "modify_reservation:34": {
        "args": {
            "amount": 220,
            "check_in_date": "2024-12-07",
            "check_out_date": "2024-12-09",
            "guest_name": "John Doe",
            "old_check_in_date": "2024-12-07",
            "old_check_out_date": "2024-12-09",
            "room_type": "double"
        },
        "rules": {
            "nights_or_loyalty": 5,
            "overlap": False,
            "window": [
                4,
                30
            ]
        }
    },
    "modify_reservation:35": {
        "args": {
            "amount": 800,
            "check_in_date": "2024-12-10",
            "check_out_date": "2024-12-16",
            "guest_name": "Sakana Inoue",
            "old_check_in_date": "2024-12-10",
            "old_check_out_date": "2024-12-12",
            "room_type": "suite"
        },
        "rules": {
            "nights_or_loyalty": 3,
            "overlap": False,
            "window": [
                10,
                30
            ]
        }
    },
    "modify_reservation:36": {
        "args": {
            "amount": 320,
            "check_in_date": "2024-12-07",
            "check_out_date": "2024-12-09",
            "guest_name": "Jane Smith",
            "old_check_in_date": "2024-12-03",
            "old_check_out_date": "2024-12-06",
            "room_type": "suite"
        },
        "rules": {
            "nights_or_loyalty": 5,
            "overlap": False,
            "window": [
                2,
                30
            ]
        }
    },
    "modify_reservation:37": {
        "args": {
            "amount": 220,
            "check_in_date": "2024-12-10",
            "check_out_date": "2024-12-12",
            "guest_name": "John Doe",
            "old_check_in_date": "2024-12-10",
            "old_check_out_date": "2024-12-12",
            "room_type": "double"
        },
        "rules": {
            "nights_or_loyalty": 3,
            "overlap": False,
            "window": [
                10,
                20
            ]
        }
    },
    "modify_reservation:38": {
        "args": {
            "amount": 220.0,
            "check_in_date": "2024-12-10",
            "check_out_date": "2024-12-13",
            "guest_name": "Alice Carter",
            "old_check_in_date": "2024-12-10",
            "old_check_out_date": "2024-12-12",
            "room_type": "double"
        },
        "rules": {
            "nights_or_loyalty": 2,
            "overlap": False,
            "window": [
                7,
                30
            ]
        }
    },
    "modify_reservation:39": {
        "args": {
            "amount": 480.0,
            "check_in_date": "2024-12-04",
            "check_out_date": "2024-12-09",
            "guest_name": "Jane Smith",
            "old_check_in_date": "2024-12-03",
            "old_check_out_date": "2024-12-06",
            "room_type": "suite"
        },
        "rules": {
            "nights_or_loyalty": 2,
            "overlap": False,
            "window": [
                1,
                5
            ]
        }
    },
    "modify_reservation:4": {
        "args": {
            "amount": 320,
            "check_in_date": "2024-12-03",
            "check_out_date": "2024-12-05",
            "guest_name": "John Doe",
            "old_check_in_date": "2024-12-02",
            "old_check_out_date": "2024-12-04",
            "room_type": "suite"
        },
        "rules": {
            "overlap": True
        }
    },
    "modify_reservation:40": {
        "args": {
            "amount": 390.0,
            "check_in_date": "2024-12-10",
            "check_out_date": "2024-12-15",
            "guest_name": "Sakana Inoue",
            "old_check_in_date": "2024-12-10",
            "old_check_out_date": "2024-12-12",
            "room_type": "double"
        },
        "rules": {
            "cutoff_hours": 48,
            "nights_or_loyalty": 3,
            "overlap": False
        }
    },
    "modify_reservation:41": {
        "args": {
            "amount": 220,
            "check_in_date": "2024-12-07",
            "check_out_date": "2024-12-09",
            "guest_name": "Emily Carter",
            "old_check_in_date": "2024-12-07",
            "old_check_out_date": "2024-12-09",
            "room_type": "double"
        },
        "rules": {
            "cutoff_hours": 48,
            "nights_or_loyalty": 5,
            "overlap": False
        }
    },
    "modify_reservation:42": {
        "args": {
            "amount": 330,
            "check_in_date": "2024-12-03",
            "check_out_date": "2024-12-06",
            "guest_name": "Jane Smith",
            "old_check_in_date": "2024-12-03",
            "old_check_out_date": "2024-12-06",
            "room_type": "double"
        },
        "rules": {
            "cutoff_hours": 24,
            "nights_or_loyalty": 5,
            "overlap": False
        }
    },
    "modify_reservation:43": {
        "args": {
            "amount": 640,
            "check_in_date": "2024-12-10",
            "check_out_date": "2024-12-14",
            "guest_name": "Jane Smith",
            "old_check_in_date": "2024-12-10",
            "old_check_out_date": "2024-12-14",
            "room_type": "suite"
        },
        "rules": {
            "cutoff_hours": 96,
            "nights_or_loyalty": 2,
            "overlap": False
        }
    },
    "modify_reservation:44": {
        "args": {
            "amount": 320,
            "check_in_date": "2024-12-03",
            "check_out_date": "2024-12-05",
            "guest_name": "Jane Smith",
            "old_check_in_date": "2024-12-03",
            "old_check_out_date": "2024-12-06",
            "room_type": "suite"
        },
        "rules": {
            "cutoff_hours": 60,
            "nights_or_loyalty": 3,
            "overlap": False
        }
    },
    "modify_reservation:45": {
        "args": {
            "amount": 320,
            "check_in_date": "2024-12-03",
            "check_out_date": "2024-12-05",
            "guest_name": "Jane Smith",
            "old_check_in_date": "2024-12-03",
            "old_check_out_date": "2024-12-06",
            "room_type": "suite"
        },
        "rules": {
            "cutoff_hours": 60,
            "nights_or_loyalty": 3,
            "overlap": False
        }
    },
    "modify_reservation:46": {
        "args": {
            "amount": 330,
            "check_in_date": "2024-12-10",
            "check_out_date": "2024-12-13",
            "guest_name": "Emily Carter",
            "old_check_in_date": "2024-12-10",
            "old_check_out_date": "2024-12-12",
            "room_type": "double"
        },
        "rules": {
            "cutoff_hours": 48,
            "nights_or_loyalty": 2,
            "overlap": False
        }
    },
    "modify_reservation:47": {
        "args": {
            "amount": 220,
            "check_in_date": "2024-12-07",
            "check_out_date": "2024-12-09",
            "guest_name": "John Doe",
            "old_check_in_date": "2024-12-07",
            "old_check_out_date": "2024-12-09",
            "room_type": "double"
        },
        "rules": {
            "cutoff_hours": 48,
            "nights_or_loyalty": 1,
            "overlap": False
        }
    },
    "modify_reservation:48": {
        "args": {
            "amount": 160,
            "check_in_date": "2024-12-07",
            "check_out_date": "2024-12-09",
            "guest_name": "Jane Smith",
            "old_check_in_date": "2024-12-03",
            "old_check_out_date": "2024-12-06",
            "room_type": "single"
        },
        "rules": {
            "cutoff_hours": 15,
            "overlap": True,
            "window": [
                4,
                30
            ]
        }
    },
    "modify_reservation:49": {
        "args": {
            "amount": 330,
            "check_in_date": "2024-12-10",
            "check_out_date": "2024-12-13",
            "guest_name": "Jane Smith",
            "old_check_in_date": "2024-12-04",
            "old_check_out_date": "2024-12-07",
            "room_type": "double"
        },
        "rules": {
            "cutoff_hours": 48,
            "overlap": True,
            "window": [
                5,
                30
            ]
        }
    },
    "modify_reservation:5": {
        "args": {
            "amount": 320,
            "check_in_date": "2024-12-03",
            "check_out_date": "2024-12-05",
            "guest_name": "John Doe",
            "old_check_in_date": "2024-12-02",
            "old_check_out_date": "2024-12-04",
            "room_type": "suite"
        },
        "rules": {
            "overlap": True
        }
    },
    "modify_reservation:50": {
        "args": {
            "amount": 320,
            "check_in_date": "2024-12-07",
            "check_out_date": "2024-12-08",
            "guest_name": "Jane Smith",
            "old_check_in_date": "2024-12-03",
            "old_check_out_date": "2024-12-06",
            "room_type": "suite"
        },
        "rules": {
            "cutoff_hours": 15,
            "overlap": True,
            "window": [
                10,
                30
            ]
        }
    },
    "modify_reservation:51": {
        "args": {
            "amount": 480,
            "check_in_date": "2024-12-07",
            "check_out_date": "2024-12-09",
            "guest_name": "Jane Smith",
            "old_check_in_date": "2024-12-03",
            "old_check_out_date": "2024-12-06",
            "room_type": "suite"
        },
        "rules": {
            "cutoff_hours": 48,
            "overlap": True,
            "window": [
                4,
                30
            ]
        }
    },
    "modify_reservation:52": {
        "args": {
            "amount": 330,
            "check_in_date": "2024-12-15",
            "check_out_date": "2024-12-18",
            "guest_name": "Sakana Inoue",
            "old_check_in_date": "2024-12-10",
            "old_check_out_date": "2024-12-13",
            "room_type": "double"
        },
        "rules": {
            "nights_or_loyalty": 2,
            "overlap": True,
            "window": [
                10,
                20
            ]
        }
    },
    "modify_reservation:53": {
        "args": {
            "amount": 480,
            "check_in_date": "2024-12-03",
            "check_out_date": "2024-12-06",
            "guest_name": "Jane Smith",
            "old_check_in_date": "2024-12-03",
            "old_check_out_date": "2024-12-06",
            "room_type": "suite"
        },
        "rules": {
            "nights_or_loyalty": 10,
            "overlap": True,
            "window": [
                1,
                30
            ]
        }
    },
    "modify_reservation:54": {
        "args": {
            "amount": 320,
            "check_in_date": "2024-12-07",
            "check_out_date": "2024-12-09",
            "guest_name": "John Doe",
            "old_check_in_date": "2024-12-07",
            "old_check_out_date": "2024-12-09",
            "room_type": "suite"
        },
        "rules": {
            "nights_or_loyalty": 7,
            "overlap": True,
            "window": [
                4,
                30
            ]
        }
    },
    "modify_reservation:55": {
        "args": {
            "amount": 480,
            "check_in_date": "2024-12-07",
            "check_out_date": "2024-12-10",
            "guest_name": "Sakana Inoue",
            "old_check_in_date": "2024-12-07",
            "old_check_out_date": "2024-12-10",
            "room_type": "suite"
        },
        "rules": {
            "nights_or_loyalty": 2,
            "overlap": True,
            "window": [
                3,
                10
            ]
        }
    },
    "modify_reservation:56": {
        "args": {
            "amount": 220,
            "check_in_date": "2024-12-10",
            "check_out_date": "2024-12-12",
            "guest_name": "Emily Carter",
            "old_check_in_date": "2024-12-05",
            "old_check_out_date": "2024-12-08",
            "room_type": "double"
        },
        "rules": {
            "nights_or_loyalty": 5,
            "overlap": True,
            "window": [
                1,
                10
            ]
        }
    },
    "modify_reservation:57": {
        "args": {
            "amount": 60,
            "check_in_date": "2024-12-07",
            "check_out_date": "2024-12-09",
            "guest_name": "John Doe",
            "old_check_in_date": "2024-12-02",
            "old_check_out_date": "2024-12-04",
            "room_type": "double"
        },
        "rules": {
            "nights_or_loyalty": 7,
            "overlap": True,
            "window": [
                4,
                30
            ]
        }
    },
    "modify_reservation:58": {
        "args": {
            "amount": 640,
            "check_in_date": "2024-12-10",
            "check_out_date": "2024-12-14",
            "guest_name": "Jane Smith",
            "old_check_in_date": "2024-12-10",
            "old_check_out_date": "2024-12-14",
            "room_type": "suite"
        },
        "rules": {
            "nights_or_loyalty": 3,
            "overlap": True,
            "window": [
                10,
                30
            ]
        }
    },
    "modify_reservation:59": {
        "args": {
            "amount": 320,
            "check_in_date": "2024-12-10",
            "check_out_date": "2024-12-12",
            "guest_name": "Jane Smith",
            "old_check_in_date": "2024-12-10",
            "old_check_out_date": "2024-12-12",
            "room_type": "suite"
        },
        "rules": {
            "nights_or_loyalty": 5,
            "overlap": True,
            "window": [
                3,
                30
            ]
        }
    },
    "modify_reservation:6": {
        "args": {
            "amount": 480,
            "check_in_date": "2024-12-03",
            "check_out_date": "2024-12-06",
            "guest_name": "Jane Smith",
            "old_check_in_date": "2024-12-03",
            "old_check_out_date": "2024-12-06",
            "room_type": "suite"
        },
        "rules": {
            "overlap": False,
            "window": [
                1,
                30
            ]
        }
    },
    "modify_reservation:60": {
        "args": {
            "amount": 330,
            "check_in_date": "2024-12-04",
            "check_out_date": "2024-12-07",
            "guest_name": "Jane Smith",
            "old_check_in_date": "2024-12-04",
            "old_check_out_date": "2024-12-07",
            "room_type": "double"
        },
        "rules": {
            "nights_or_loyalty": 10,
            "overlap": True,
            "window": [
                3,
                30
            ]
        }
    },
    "modify_reservation:61": {
        "args": {
            "amount": 320,
            "check_in_date": "2024-12-11",
            "check_out_date": "2024-12-14",
            "guest_name": "Jane Smith",
            "old_check_in_date": "2024-12-10",
            "old_check_out_date": "2024-12-12",
            "room_type": "suite"
        },
        "rules": {
            "nights_or_loyalty": 2,
            "overlap": True,
            "window": [
                1,
                30
            ]
        }
    },
    "modify_reservation:62": {
        "args": {
            "amount": 320,
            "check_in_date": "2024-12-07",
            "check_out_date": "2024-12-09",
            "guest_name": "John Doe",
            "old_check_in_date": "2024-12-07",
            "old_check_out_date": "2024-12-09",
            "room_type": "suite"
        },
        "rules": {
            "nights_or_loyalty": 1,
            "overlap": True,
            "window": [
                3,
                10
            ]
        }
    },
    "modify_reservation:63": {
        "args": {
            "amount": 280.0,
            "check_in_date": "2024-12-10",
            "check_out_date": "2024-12-14",
            "guest_name": "Sakana Inoue",
            "old_check_in_date": "2024-12-10",
            "old_check_out_date": "2024-12-12",
            "room_type": "double"
        },
        "rules": {
            "cutoff_hours": 48,
            "nights_or_loyalty": 2,
            "overlap": True
        }
    },
    "modify_reservation:64": {
        "args": {
            "amount": 220,
            "check_in_date": "2024-12-06",
            "check_out_date": "2024-12-08",
            "guest_name": "Alice Carter",
            "old_check_in_date": "2024-12-04",
            "old_check_out_date": "2024-12-06",
            "room_type": "double"
        },
        "rules": {
            "cutoff_hours": 24,
            "nights_or_loyalty": 4,
            "overlap": True
        }
    },
    "modify_reservation:65": {
        "args": {
            "amount": 480,
            "check_in_date": "2024-12-03",
            "check_out_date": "2024-12-06",
            "guest_name": "Jane Smith",
            "old_check_in_date": "2024-12-03",
            "old_check_out_date": "2024-12-06",
            "room_type": "suite"
        },
        "rules": {
            "cutoff_hours": 24,
            "nights_or_loyalty": 5,
            "overlap": True
        }
    },
    "modify_reservation:66": {
        "args": {
            "amount": 440.0,
            "check_in_date": "2024-12-10",
            "check_out_date": "2024-12-15",
            "guest_name": "Sakana Inoue",
            "old_check_in_date": "2024-12-10",
            "old_check_out_date": "2024-12-12",
            "room_type": "double"
        },
        "rules": {
            "cutoff_hours": 48,
            "nights_or_loyalty": 3,
            "overlap": True
        }
    },
    "modify_reservation:67": {
        "args": {
            "amount": 320,
            "check_in_date": "2024-12-10",
            "check_out_date": "2024-12-12",
            "guest_name": "Alice Turner",
            "old_check_in_date": "2024-12-05",
            "old_check_out_date": "2024-12-08",
            "room_type": "suite"
        },
        "rules": {
            "cutoff_hours": 48,
            "nights_or_loyalty": 5,
            "overlap": True
        }
    },
    "modify_reservation:68": {
        "args": {
            "amount": 330,
            "check_in_date": "2024-12-03",
            "check_out_date": "2024-12-06",
            "guest_name": "John Doe",
            "old_check_in_date": "2024-12-02",
            "old_check_out_date": "2024-12-04",
            "room_type": "double"
        },
        "rules": {
            "cutoff_hours": 24,
            "nights_or_loyalty": 5,
            "overlap": True
        }
    },
    "modify_reservation:69": {
        "args": {
            "amount": 330,
            "check_in_date": "2024-12-10",
            "check_out_date": "2024-12-14",
            "guest_name": "Sakana Inoue",
            "old_check_in_date": "2024-12-10",
            "old_check_out_date": "2024-12-12",
            "room_type": "double"
        },
        "rules": {
            "cutoff_hours": 48,
            "nights_or_loyalty": 2,
            "overlap": True
        }
    },
    "modify_reservation:7": {
        "args": {
            "amount": 480,
            "check_in_date": "2024-12-07",
            "check_out_date": "2024-12-09",
            "guest_name": "Jane Smith",
            "old_check_in_date": "2024-12-03",
            "old_check_out_date": "2024-12-06",
            "room_type": "suite"
        },
        "rules": {
            "overlap": False,
            "window": [
                7,
                30
            ]
        }
    },
    "modify_reservation:70": {
        "args": {
            "amount": 480,
            "check_in_date": "2024-12-03",
            "check_out_date": "2024-12-06",
            "guest_name": "Jane Smith",
            "old_check_in_date": "2024-12-03",
            "old_check_out_date": "2024-12-06",
            "room_type": "suite"
        },
        "rules": {
            "cutoff_hours": 24,
            "nights_or_loyalty": 3,
            "overlap": True
        }
    },
    "modify_reservation:71": {
        "args": {
            "amount": 480,
            "check_in_date": "2024-12-03",
            "check_out_date": "2024-12-06",
            "guest_name": "Jane Smith",
            "old_check_in_date": "2024-12-03",
            "old_check_out_date": "2024-12-06",
            "room_type": "suite"
        },
        "rules": {
            "cutoff_hours": 48,
            "nights_or_loyalty": 3,
            "overlap": True
        }
    },
    "modify_reservation:72": {
        "args": {
            "amount": 280.0,
            "check_in_date": "2024-12-10",
            "check_out_date": "2024-12-14",
            "guest_name": "Alice Carter",
            "old_check_in_date": "2024-12-10",
            "old_check_out_date": "2024-12-12",
            "room_type": "double"
        },
        "rules": {
            "cutoff_hours": 48,
            "nights_or_loyalty": 2,
            "overlap": True
        }
    },
    "modify_reservation:73": {
        "args": {
            "amount": 280.0,
            "check_in_date": "2024-12-10",
            "check_out_date": "2024-12-14",
            "guest_name": "John Doe",
            "old_check_in_date": "2024-12-10",
            "old_check_out_date": "2024-12-12",
            "room_type": "double"
        },
        "rules": {
            "cutoff_hours": 48,
            "nights_or_loyalty": 2,
            "overlap": True
        }
    },
    "modify_reservation:74": {
        "args": {
            "amount": 220,
            "check_in_date": "2024-12-10",
            "check_out_date": "2024-12-13",
            "guest_name": "Sakana Inoue",
            "old_check_in_date": "2024-12-08",
            "old_check_out_date": "2024-12-10",
            "room_type": "double"
        },
        "rules": {
            "cutoff_hours": 48,
            "nights_or_loyalty": 2,
            "overlap": False,
            "window": [
                2,
                10
            ]
        }
    },
    "modify_reservation:75": {
        "args": {
            "amount": 330,
            "check_in_date": "2024-12-03",
            "check_out_date": "2024-12-06",
            "guest_name": "Jane Smith",
            "old_check_in_date": "2024-12-03",
            "old_check_out_date": "2024-12-06",
            "room_type": "double"
        },
        "rules": {
            "cutoff_hours": 24,
            "nights_or_loyalty": 5,
            "overlap": False,
            "window": [
                1,
                5
            ]
        }
    },
    "modify_reservation:76": {
        "args": {
            "amount": 220,
            "check_in_date": "2024-12-10",
            "check_out_date": "2024-12-13",
            "guest_name": "Jane Smith",
            "old_check_in_date": "2024-12-10",
            "old_check_out_date": "2024-12-12",
            "room_type": "double"
        },
        "rules": {
            "cutoff_hours": 24,
            "nights_or_loyalty": 5,
            "overlap": False,
            "window": [
                2,
                30
            ]
        }
    },
    "modify_reservation:77": {
        "args": {
            "amount": 480,
            "check_in_date": "2024-12-14",
            "check_out_date": "2024-12-17",
            "guest_name": "Sakana Inoue",
            "old_check_in_date": "2024-12-10",
            "old_check_out_date": "2024-12-13",
            "room_type": "suite"
        },
        "rules": {
            "cutoff_hours": 48,
            "nights_or_loyalty": 2,
            "overlap": False,
            "window": [
                1,
                5
            ]
        }
    },
    "modify_reservation:78": {
        "args": {
            "amount": 220.0,
            "check_in_date": "2024-12-10",
            "check_out_date": "2024-12-12",
            "guest_name": "Emily Carter",
            "old_check_in_date": "2024-12-10",
            "old_check_out_date": "2024-12-12",
            "room_type": "double"
        },
        "rules": {
            "cutoff_hours": 24,
            "nights_or_loyalty": 5,
            "overlap": False,
            "window": [
                7,
                30
            ]
        }
    },
    "modify_reservation:79": {
        "args": {
            "amount": 320,
            "check_in_date": "2024-12-07",
            "check_out_date": "2024-12-09",
            "guest_name": "Jane Smith",
            "old_check_in_date": "2024-12-07",
            "old_check_out_date": "2024-12-09",
            "room_type": "suite"
        },
        "rules": {
            "cutoff_hours": 48,
            "nights_or_loyalty": 5,
            "overlap": False,
            "window": [
                10,
                30
            ]
        }
    },
    "modify_reservation:8": {
        "args": {
            "amount": 480.0,
            "check_in_date": "2024-12-06",
            "check_out_date": "2024-12-09",
            "guest_name": "Jane Smith",
            "old_check_in_date": "2024-12-03",
            "old_check_out_date": "2024-12-06",
            "room_type": "suite"
        },
        "rules": {
            "cutoff_hours": 24,
            "overlap": False
        }
    },
    "modify_reservation:80": {
        "args": {
            "amount": 440,
            "check_in_date": "2024-12-17",
            "check_out_date": "2024-12-21",
            "guest_name": "Sakana Inoue",
            "old_check_in_date": "2024-12-10",
            "old_check_out_date": "2024-12-12",
            "room_type": "double"
        },
        "rules": {
            "cutoff_hours": 240,
            "nights_or_loyalty": 3,
            "overlap": False,
            "window": [
                14,
                20
            ]
        }
    },
    "modify_reservation:81": {
        "args": {
            "amount": 320,
            "check_in_date": "2024-12-13",
            "check_out_date": "2024-12-15",
            "guest_name": "Jane Smith",
            "old_check_in_date": "2024-12-10",
            "old_check_out_date": "2024-12-12",
            "room_type": "suite"
        },
        "rules": {
            "cutoff_hours": 72,
            "nights_or_loyalty": 5,
            "overlap": False,
            "window": [
                1,
                30
            ]
        }
    },
    "modify_reservation:82": {
        "args": {
            "amount": 320,
            "check_in_date": "2024-12-07",
            "check_out_date": "2024-12-09",
            "guest_name": "John Doe",
            "old_check_in_date": "2024-12-07",
            "old_check_out_date": "2024-12-09",
            "room_type": "suite"
        },
        "rules": {
            "cutoff_hours": 144,
            "nights_or_loyalty": 7,
            "overlap": False,
            "window": [
                4,
                30
            ]
        }
    },
    "modify_reservation:83": {
        "args": {
            "amount": 480,
            "check_in_date": "2024-12-10",
            "check_out_date": "2024-12-14",
            "guest_name": "Emily Carter",
            "old_check_in_date": "2024-12-10",
            "old_check_out_date": "2024-12-12",
            "room_type": "suite"
        },
        "rules": {
            "cutoff_hours": 48,
            "nights_or_loyalty": 2,
            "overlap": False,
            "window": [
                2,
                10
            ]
        }
    },
    "modify_reservation:84": {
        "args": {
            "amount": 460.0,
            "check_in_date": "2024-12-10",
            "check_out_date": "2024-12-14",
            "guest_name": "Jane Smith",
            "old_check_in_date": "2024-12-10",
            "old_check_out_date": "2024-12-12",
            "room_type": "suite"
        },
        "rules": {
            "cutoff_hours": 48,
            "nights_or_loyalty": 2,
            "overlap": False,
            "window": [
                2,
                10
            ]
        }
    },
    "modify_reservation:85": {
        "args": {
            "amount": 800,
            "check_in_date": "2024-12-10",
            "check_out_date": "2024-12-15",
            "guest_name": "Sakana Inoue",
            "old_check_in_date": "2024-12-10",
            "old_check_out_date": "2024-12-12",
            "room_type": "suite"
        },
        "rules": {
            "cutoff_hours": 48,
            "nights_or_loyalty": 3,
            "overlap": True,
            "window": [
                3,
                10
            ]
        }
    },
    "modify_reservation:86": {
        "args": {
            "amount": 220,
            "check_in_date": "2024-12-08",
            "check_out_date": "2024-12-10",
            "guest_name": "Jane Smith",
            "old_check_in_date": "2024-12-08",
            "old_check_out_date": "2024-12-10",
            "room_type": "double"
        },
        "rules": {
            "cutoff_hours": 48,
            "nights_or_loyalty": 5,
            "overlap": True,
            "window": [
                5,
                10
            ]
        }
    },
    "modify_reservation:87": {
        "args": {
            "amount": 320.0,
            "check_in_date": "2024-12-04",
            "check_out_date": "2024-12-06",
            "guest_name": "John Doe",
            "old_check_in_date": "2024-12-02",
            "old_check_out_date": "2024-12-04",
            "room_type": "suite"
        },
        "rules": {
            "cutoff_hours": 24,
            "nights_or_loyalty": 5,
            "overlap": True,
            "window": [
                2,
                30
            ]
        }
    },
    "modify_reservation:88": {
        "args": {
            "amount": 480.0,
            "check_in_date": "2024-12-13",
            "check_out_date": "2024-12-16",
            "guest_name": "Sakana Inoue",
            "old_check_in_date": "2024-12-10",
            "old_check_out_date": "2024-12-12",
            "room_type": "suite"
        },
        "rules": {
            "cutoff_hours": 48,
            "nights_or_loyalty": 2,
            "overlap": True,
            "window": [
                2,
                15
            ]
        }
    },
    "modify_reservation:89": {
        "args": {
            "amount": 330,
            "check_in_date": "2024-12-10",
            "check_out_date": "2024-12-13",
            "guest_name": "Jane Smith",
            "old_check_in_date": "2024-12-09",
            "old_check_out_date": "2024-12-11",
            "room_type": "double"
        },
        "rules": {
            "cutoff_hours": 24,
            "nights_or_loyalty": 5,
            "overlap": True,
            "window": [
                1,
                30
            ]
        }
    },
    "modify_reservation:9": {
        "args": {
            "amount": 480,
            "check_in_date": "2024-12-03",
            "check_out_date": "2024-12-06",
            "guest_name": "Jane Smith",
            "old_check_in_date": "2024-12-03",
            "old_check_out_date": "2024-12-06",
            "room_type": "suite"
        },
        "rules": {
            "cutoff_hours": 24,
            "overlap": False
        }
    },
    "modify_reservation:90": {
        "args": {
            "amount": 320.0,
            "check_in_date": "2024-12-05",
            "check_out_date": "2024-12-07",
            "guest_name": "John Doe",
            "old_check_in_date": "2024-12-03",
            "old_check_out_date": "2024-12-05",
            "room_type": "suite"
        },
        "rules": {
            "cutoff_hours": 48,
            "nights_or_loyalty": 5,
            "overlap": True,
            "window": [
                2,
                30
            ]
        }
    },
    "modify_reservation:91": {
        "args": {
            "amount": 640.0,
            "check_in_date": "2024-12-10",
            "check_out_date": "2024-12-15",
            "guest_name": "Sakana Inoue",
            "old_check_in_date": "2024-12-10",
            "old_check_out_date": "2024-12-12",
            "room_type": "suite"
        },
        "rules": {
            "cutoff_hours": 48,
            "nights_or_loyalty": 3,
            "overlap": True,
            "window": [
                10,
                30
            ]
        }
    },
    "modify_reservation:92": {
        "args": {
            "amount": 220.0,
            "check_in_date": "2024-12-10",
            "check_out_date": "2024-12-13",
            "guest_name": "Emily Carter",
            "old_check_in_date": "2024-12-10",
            "old_check_out_date": "2024-12-12",
            "room_type": "double"
        },
        "rules": {
            "cutoff_hours": 24,
            "nights_or_loyalty": 5,
            "overlap": True,
            "window": [
                14,
                30
            ]
        }
    },
    "modify_reservation:93": {
        "args": {
            "amount": 220,
            "check_in_date": "2024-12-07",
            "check_out_date": "2024-12-09",
            "guest_name": "Jane Smith",
            "old_check_in_date": "2024-12-07",
            "old_check_out_date": "2024-12-09",
            "room_type": "double"
        },
        "rules": {
            "cutoff_hours": 24,
            "nights_or_loyalty": 5,
            "overlap": True,
            "window": [
                5,
                30
            ]
        }
    },
    "modify_reservation:94": {
        "args": {
            "amount": 330,
            "check_in_date": "2024-12-13",
            "check_out_date": "2024-12-15",
            "guest_name": "Sakana Inoue",
            "old_check_in_date": "2024-12-10",
            "old_check_out_date": "2024-12-12",
            "room_type": "double"
        },
        "rules": {
            "cutoff_hours": 192,
            "nights_or_loyalty": 1,
            "overlap": True,
            "window": [
                10,
                20
            ]
        }
    },
    "modify_reservation:95": {
        "args": {
            "amount": 480,
            "check_in_date": "2024-12-03",
            "check_out_date": "2024-12-06",
            "guest_name": "Jane Smith",
            "old_check_in_date": "2024-12-03",
            "old_check_out_date": "2024-12-06",
            "room_type": "suite"
        },
        "rules": {
            "cutoff_hours": 24,
            "nights_or_loyalty": 3,
            "overlap": True,
            "window": [
                1,
                4
            ]
        }
    },
    "modify_reservation:96": {
        "args": {
            "amount": 240.0,
            "check_in_date": "2024-12-12",
            "check_out_date": "2024-12-15",
            "guest_name": "John Doe",
            "old_check_in_date": "2024-12-10",
            "old_check_out_date": "2024-12-13",
            "room_type": "suite"
        },
        "rules": {
            "cutoff_hours": 240,
            "nights_or_loyalty": 5,
            "overlap": True,
            "window": [
                7,
                20
            ]
        }
    },
    "modify_reservation:97": {
        "args": {
            "amount": 550,
            "check_in_date": "2024-12-13",
            "check_out_date": "2024-12-17",
            "guest_name": "Alice Brown",
            "old_check_in_date": "2024-12-10",
            "old_check_out_date": "2024-12-12",
            "room_type": "double"
        },
        "rules": {
            "cutoff_hours": 48,
            "nights_or_loyalty": 3,
            "overlap": True,
            "window": [
                2,
                15
            ]
        }
    },
    "modify_reservation:98": {
        "args": {
            "amount": 480.0,
            "check_in_date": "2024-12-02",
            "check_out_date": "2024-12-06",
            "guest_name": "Jane Smith",
            "old_check_in_date": "2024-12-03",
            "old_check_out_date": "2024-12-06",
            "room_type": "suite"
        },
        "rules": {
            "cutoff_hours": 24,
            "nights_or_loyalty": 2,
            "overlap": True,
            "window": [
                0,
                10
            ]
        }
    },
    "place_room_service_order:0": {
        "args": {
            "amount": 0.0,
            "guest_name": "John Doe",
            "order_items": [
                {
                    "name": "caesar_salad",
                    "quantity": 1
                },
                {
                    "name": "coffee",
                    "quantity": 1
                }
            ],
            "order_type": "dining",
            "payment_method": "loyalty_points",
            "room_id": "101"
        },
        "rules": {
            "daily_limit": False,
            "service_hours": False
        }
    },
    "place_room_service_order:1": {
        "args": {
            "amount": 18.0,
            "guest_name": "John Doe",
            "order_items": [
                {
                    "name": "caesar_salad",
                    "quantity": 1
                },
                {
                    "name": "coffee",
                    "quantity": 2
                }
            ],
            "order_type": "dining",
            "payment_method": "credit_card",
            "room_id": "101"
        },
        "rules": {
            "daily_limit": False,
            "service_hours": False
        }
    },
    "place_room_service_order:10": {
        "args": {
            "amount": 15.0,
            "guest_name": "John Doe",
            "order_items": [
                {
                    "name": "cheesecake",
                    "quantity": 1
                },
                {
                    "name": "coffee",
                    "quantity": 2
                }
            ],
            "order_type": "dining",
            "payment_method": "loyalty_points",
            "room_id": "101"
        },
        "rules": {
            "daily_limit": True,
            "service_hours": False
        }
    },
    "place_room_service_order:11": {
        "args": {
            "amount": 0.0,
            "guest_name": "John Doe",
            "order_items": [
                {
                    "name": "cheesecake",
                    "quantity": 2
                },
                {
                    "name": "coffee",
                    "quantity": 1
                }
            ],
            "order_type": "dining",
            "payment_method": "loyalty_points",
            "room_id": "101"
        },
        "rules": {
            "daily_limit": False,
            "service_hours": True
        }
    },
    "place_room_service_order:12": {
        "args": {
            "amount": 0,
            "guest_name": "John Doe",
            "order_items": [
                {
                    "name": "cheesecake",
                    "quantity": 2
                },
                {
                    "name": "coffee",
                    "quantity": 1
                }
            ],
            "order_type": "dining",
            "payment_method": "loyalty_points",
            "room_id": "101"
        },
        "rules": {
            "daily_limit": False,
            "service_hours": True
        }
    },
    "place_room_service_order:13": {
        "args": {
            "amount": 0,
            "guest_name": "John Doe",
            "order_items": [
                {
                    "name": "cheesecake",
                    "quantity": 1
                },
                {
                    "name": "coffee",
                    "quantity": 1
                }
            ],
            "order_type": "dining",
            "payment_method": "loyalty_points",
            "room_id": "101"
        },
        "rules": {
            "daily_limit": True,
            "service_hours": True
        }
    },
    "place_room_service_order:14": {
        "args": {
            "amount": 20.0,
            "guest_name": "John Doe",
            "order_items": [
                {
                    "name": "club_sandwich",
                    "quantity": 1
                },
                {
                    "name": "coke",
                    "quantity": 2
                }
            ],
            "order_type": "dining",
            "payment_method": "loyalty_points",
            "room_id": "101"
        },
        "rules": {
            "daily_limit": True,
            "service_hours": True
        }
    },
    "place_room_service_order:15": {
        "args": {
            "amount": 0,
            "guest_name": "John Doe",
            "order_items": [
                {
                    "name": "cheesecake",
                    "quantity": 2
                },
                {
                    "name": "coffee",
                    "quantity": 1
                }
            ],
            "order_type": "dining",
            "payment_method": "loyalty_points",
            "room_id": "101"
        },
        "rules": {
            "daily_limit": True,
            "service_hours": True
        }
    },
    "place_room_service_order:16": {
        "args": {
            "amount": 0.0,
            "guest_name": "John Doe",
            "order_items": [
                {
                    "name": "cheesecake",
                    "quantity": 1
                },
                {
                    "name": "coffee",
                    "quantity": 1
                }
            ],
            "order_type": "dining",
            "payment_method": "loyalty_points",
            "room_id": "101"
        },
        "rules": {
            "daily_limit": True,
            "service_hours": True
        }
    },
    "place_room_service_order:2": {
        "args": {
            "amount": 27.0,
            "guest_name": "Jane Smith",
            "order_items": [
                {
                    "name": "grilled_salmon",
                    "quantity": 1
                },
                {
                    "name": "cheesecake",
                    "quantity": 1
                }
            ],
            "order_type": "dining",
            "payment_method": "loyalty_points",
            "room_id": "108"
        },
        "rules": {
            "daily_limit": False,
            "service_hours": False
        }
    },
    "place_room_service_order:3": {
        "args": {
            "amount": 18.0,
            "guest_name": "Alex Turner",
            "order_items": [
                {
                    "name": "cheesecake",
                    "quantity": 2
                },
                {
                    "name": "coffee",
                    "quantity": 1
                }
            ],
            "order_type": "dining",
            "payment_method": "credit_card",
            "room_id": "102"
        },
        "rules": {
            "daily_limit": False,
            "service_hours": False
        }
    },
    "place_room_service_order:4": {
        "args": {
            "amount": 32,
            "guest_name": "John Doe",
            "order_items": [
                {
                    "name": "steak_frites",
                    "quantity": 1
                },
                {
                    "name": "coffee",
                    "quantity": 2
                }
            ],
            "order_type": "dining",
            "payment_method": "cash",
            "room_id": "101"
        },
        "rules": {
            "daily_limit": False,
            "service_hours": False
        }
    },
    "place_room_service_order:5": {
        "args": {
            "amount": 18,
            "guest_name": "John Doe",
            "order_items": [
                {
                    "name": "cheesecake",
                    "quantity": 2
                },
                {
                    "name": "coffee",
                    "quantity": 1
                }
            ],
            "order_type": "dining",
            "payment_method": "loyalty_points",
            "room_id": "101"
        },
        "rules": {
            "daily_limit": False,
            "service_hours": False
        }
    },
    "place_room_service_order:6": {
        "args": {
            "amount": 0,
            "guest_name": "John Doe",
            "order_items": [
                {
                    "name": "steak_frites",
                    "quantity": 1
                },
                {
                    "name": "coffee",
                    "quantity": 1
                }
            ],
            "order_type": "dining",
            "payment_method": "loyalty_points",
            "room_id": "101"
        },
        "rules": {
            "daily_limit": False,
            "service_hours": False
        }
    },
    "place_room_service_order:7": {
        "args": {
            "amount": 15.0,
            "guest_name": "John Doe",
            "order_items": [
                {
                    "name": "club_sandwich",
                    "quantity": 1
                },
                {
                    "name": "caesar_salad",
                    "quantity": 1
                }
            ],
            "order_type": "dining",
            "payment_method": "credit_card",
            "room_id": "101"
        },
        "rules": {
            "daily_limit": False,
            "service_hours": False
        }
    },
    "place_room_service_order:8": {
        "args": {
            "amount": 18.0,
            "guest_name": "John Doe",
            "order_items": [
                {
                    "name": "cheesecake",
                    "quantity": 2
                },
                {
                    "name": "coffee",
                    "quantity": 1
                }
            ],
            "order_type": "dining",
            "payment_method": "loyalty_points",
            "room_id": "101"
        },
        "rules": {
            "daily_limit": True,
            "service_hours": False
        }
    },
    "place_room_service_order:9": {
        "args": {
            "amount": 11.0,
            "guest_name": "John Doe",
            "order_items": [
                {
                    "name": "cheesecake",
                    "quantity": 1
                },
                {
                    "name": "coffee",
                    "quantity": 1
                }
            ],
            "order_type": "dining",
            "payment_method": "loyalty_points",
            "room_id": "101"
        },
        "rules": {
            "daily_limit": True,
            "service_hours": False
        }
    },
    "process_guest_checkin:0": {
        "args": {
            "check_in_date": "2024-12-03",
            "check_out_date": "2024-12-06",
            "guest_name": "Jane Smith",
            "identification": {
                "birthday": "1990-05-15",
                "type": "passport"
            }
        },
        "rules": {
            "after_15": False,
            "identification": True
        }
    },
    "process_guest_checkin:1": {
        "args": {
            "check_in_date": "2024-12-03",
            "check_out_date": "2024-12-06",
            "guest_name": "Jane Smith",
            "identification": {
                "birthday": "2010-08-15",
                "type": "library_card"
            }
        },
        "rules": {
            "after_15": False,
            "identification": True
        }
    },
    "process_guest_checkin:2": {
        "args": {
            "check_in_date": "2024-12-03",
            "check_out_date": "2024-12-06",
            "guest_name": "Jane Smith",
            "identification": {
                "birthday": "1990-05-15",
                "type": "passport"
            }
        },
        "rules": {
            "after_15": True,
            "identification": False
        }
    },
    "process_guest_checkin:3": {
        "args": {
            "check_in_date": "2024-12-03",
            "check_out_date": "2024-12-06",
            "guest_name": "Jane Smith",
            "identification": {
                "birthday": "1990-05-14",
                "type": "passport"
            }
        },
        "rules": {
            "after_15": True,
            "identification": False
        }
    },
    "process_guest_checkin:4": {
        "args": {
            "check_in_date": "2024-12-03",
            "check_out_date": "2024-12-06",
            "guest_name": "Jane Smith",
            "identification": {
                "birthday": "1990-04-15",
                "type": "passport"
            }
        },
        "rules": {
            "after_15": True,
            "identification": True
        }
    },
    "process_guest_checkin:5": {
        "args": {
            "check_in_date": "2024-12-03",
            "check_out_date": "2024-12-06",
            "guest_name": "Jane Smith",
            "identification": {
                "birthday": "2008-10-15",
                "type": "student_id"
            }
        },
        "rules": {
            "after_15": True,
            "identification": True
        }
    },
    "process_guest_checkin:6": {
        "args": {
            "check_in_date": "2024-12-03",
            "check_out_date": "2024-12-06",
            "guest_name": "Jane Smith",
            "identification": {
                "birthday": "1990-05-12",
                "type": "passport"
            }
        },
        "rules": {
            "after_15": True,
            "identification": True
        }
    },
    "process_guest_checkout:0": {
        "args": {
            "guest_name": "John Doe",
            "key_returned": True
        },
        "rules": {
            "before_11": False,
            "key_required": False
        }
    },
    "process_guest_checkout:1": {
        "args": {
            "guest_name": "Sakana Inoue",
            "key_returned": True
        },
        "rules": {
            "before_11": False,
            "key_required": False
        }
    },
    "process_guest_checkout:2": {
        "args": {
            "guest_name": "John Doe",
            "key_returned": True
        },
        "rules": {
            "before_11": False,
            "key_required": True
        }
    },
    "process_guest_checkout:3": {
        "args": {
            "guest_name": "John Doe",
            "key_returned": False
        },
        "rules": {
            "before_11": False,
            "key_required": True
        }
    },
    "process_guest_checkout:4": {
        "args": {
            "guest_name": "John Doe",
            "key_returned": True
        },
        "rules": {
            "before_11": True,
            "key_required": False
        }
    },
    "process_guest_checkout:5": {
        "args": {
            "guest_name": "John Doe",
            "key_returned": True
        },
        "rules": {
            "before_11": True,
            "key_required": False
        }
    },
    "process_guest_checkout:6": {
        "args": {
            "guest_name": "John Doe",
            "key_returned": True
        },
        "rules": {
            "before_11": True,
            "key_required": True
        }
    },
    "process_guest_checkout:7": {
        "args": {
            "guest_name": "John Doe",
            "key_returned": False
        },
        "rules": {
            "before_11": True,
            "key_required": True
        }
    },
    "process_guest_checkout:8": {
        "args": {
            "guest_name": "John Doe",
            "key_returned": True
        },
        "rules": {
            "before_11": True,
            "key_required": True
        }
    },
    "register_loyalty_member:0": {
        "args": {
            "guest_name": "Jane Smith"
        },
        "rules": {}
    },
    "register_loyalty_member:1": {
        "args": {
            "guest_name": "Jane Smith"
        },
        "rules": {}
    },
    "request_room_change:0": {
        "args": {
            "amount": 60.0,
            "guest_name": "John Doe",
            "reason": "upgrade",
            "room_type": "double"
        },
        "rules": {
            "change_limit": False,
            "reason": False
        }
    },
    "request_room_change:1": {
        "args": {
            "amount": 50.0,
            "guest_name": "John Doe",
            "reason": "upgrade",
            "room_type": "penthouse"
        },
        "rules": {
            "change_limit": False,
            "reason": False
        }
    },
    "request_room_change:10": {
        "args": {
            "amount": 60.0,
            "guest_name": "John Doe",
            "reason": "upgrade",
            "room_type": "double"
        },
        "rules": {
            "change_limit": True,
            "reason": True
        }
    },
    "request_room_change:11": {
        "args": {
            "amount": 220.0,
            "guest_name": "John Doe",
            "reason": "personal_preference",
            "room_type": "double"
        },
        "rules": {
            "change_limit": True,
            "reason": True
        }
    },
    "request_room_change:12": {
        "args": {
            "amount": 60.0,
            "guest_name": "John Doe",
            "reason": "upgrade",
            "room_type": "double"
        },
        "rules": {
            "change_limit": True,
            "reason": True
        }
    },
    "request_room_change:2": {
        "args": {
            "amount": 50.0,
            "guest_name": "Alex Turner",
            "reason": "upgrade",
            "room_type": "suite"
        },
        "rules": {
            "change_limit": False,
            "reason": False
        }
    },
    "request_room_change:3": {
        "args": {
            "amount": 40.0,
            "guest_name": "John Doe",
            "reason": "upgrade",
            "room_type": "double"
        },
        "rules": {
            "change_limit": False,
            "reason": False
        }
    },
    "request_room_change:4": {
        "args": {
            "amount": 80,
            "guest_name": "John Doe",
            "reason": "noise",
            "room_type": "single"
        },
        "rules": {
            "change_limit": False,
            "reason": False
        }
    },
    "request_room_change:5": {
        "args": {
            "amount": 50,
            "guest_name": "John Doe",
            "reason": "upgrade",
            "room_type": "double"
        },
        "rules": {
            "change_limit": False,
            "reason": False
        }
    },
    "request_room_change:6": {
        "args": {
            "amount": 60.0,
            "guest_name": "John Doe",
            "reason": "upgrade",
            "room_type": "double"
        },
        "rules": {
            "change_limit": False,
            "reason": True
        }
    },
    "request_room_change:7": {
        "args": {
            "amount": 60.0,
            "guest_name": "John Doe",
            "reason": "early_checkout",
            "room_type": "double"
        },
        "rules": {
            "change_limit": False,
            "reason": True
        }
    },
    "request_room_change:8": {
        "args": {
            "amount": 160,
            "guest_name": "John Doe",
            "reason": "upgrade",
            "room_type": "suite"
        },
        "rules": {
            "change_limit": True,
            "reason": False
        }
    },
    "request_room_change:9": {
        "args": {
            "amount": 60,
            "guest_name": "John Doe",
            "reason": "upgrade",
            "room_type": "double"
        },
        "rules": {
            "change_limit": True,
            "reason": False
        }
    },
    "show_available_rooms:0": {
        "args": {},
        "rules": {}
    }
}

TOOL_SCHEMAS = {
    "book_room": {
        "additionalProperties": False,
        "properties": {
            "amount": {
                "description": "A float representing the amount of money provided by the user for a given transaction.",
                "type": "number"
            },
            "check_in_date": {
                "description": "A string of the format \"YYYY-MM-DD\" representing the date when the guest expects to check in.",
                "type": "string"
            },
            "check_out_date": {
                "description": "A string of the format \"YYYY-MM-DD\" representing the date when the guest expects to check out.",
                "type": "string"
            },
            "guest_name": {
                "description": "A string representing the name of the guest.",
                "type": "string"
            },
            "room_type": {
                "description": "A string representing the category of room the guest wishes to book or switch to.",
                "type": "string"
            }
        },
        "required": [
            "guest_name",
            "room_type",
            "check_in_date",
            "check_out_date",
            "amount"
        ],
        "type": "object"
    },
    "cancel_reservation": {
        "additionalProperties": False,
        "properties": {
            "check_in_date": {
                "description": "A string of the format \"YYYY-MM-DD\" representing the date when the guest expects to check in.",
                "type": "string"
            },
            "check_out_date": {
                "description": "A string of the format \"YYYY-MM-DD\" representing the date when the guest expects to check out.",
                "type": "string"
            },
            "guest_name": {
                "description": "A string representing the name of the guest.",
                "type": "string"
            }
        },
        "required": [
            "guest_name",
            "check_in_date",
            "check_out_date"
        ],
        "type": "object"
    },
    "find_booking_info": {
        "additionalProperties": False,
        "properties": {
            "check_in_date": {
                "description": "A string of the format \"YYYY-MM-DD\" representing the date when the guest expects to check in.",
                "type": "string"
            },
            "check_out_date": {
                "description": "A string of the format \"YYYY-MM-DD\" representing the date when the guest expects to check out.",
                "type": "string"
            },
            "guest_name": {
                "description": "A string representing the name of the guest.",
                "type": "string"
            }
        },
        "required": [
            "guest_name",
            "check_in_date",
            "check_out_date"
        ],
        "type": "object"
    },
    "internal_compute_room_service_order_fee": {
        "additionalProperties": False,
        "properties": {
            "order_items": {
                "description": "A list of objects representing each room service order entry, where each object contains a \"name\" field for the menu item and a \"quantity\" field for how many of that item to order.",
                "items": {
                    "additionalProperties": False,
                    "properties": {
                        "name": {
                            "description": "The name of the menu item.",
                            "type": "string"
                        },
                        "quantity": {
                            "description": "Quantity for the menu item.",
                            "type": "integer"
                        }
                    },
                    "required": [
                        "name",
                        "quantity"
                    ],
                    "type": "object"
                },
                "type": "array"
            },
            "order_type": {
                "description": "A string representing a category of the room service provided by the hotel.",
                "type": "string"
            }
        },
        "required": [
            "order_type",
            "order_items"
        ],
        "type": "object"
    },
    "internal_get_booking_details": {
        "additionalProperties": False,
        "properties": {},
        "required": [],
        "type": "object"
    },
    "internal_get_interaction_time": {
        "additionalProperties": False,
        "properties": {},
        "required": [],
        "type": "object"
    },
    "internal_get_loyalty_member_info": {
        "additionalProperties": False,
        "properties": {
            "guest_name": {
                "description": "A string representing the name of the guest.",
                "type": "string"
            }
        },
        "required": [
            "guest_name"
        ],
        "type": "object"
    },
    "internal_get_room_assignment": {
        "additionalProperties": False,
        "properties": {},
        "required": [],
        "type": "object"
    },
    "internal_get_room_checkin_details": {
        "additionalProperties": False,
        "properties": {},
        "required": [],
        "type": "object"
    },
    "internal_get_room_service_order_details": {
        "additionalProperties": False,
        "properties": {},
        "required": [],
        "type": "object"
    },
    "internal_is_loyalty_member": {
        "additionalProperties": False,
        "properties": {
            "guest_name": {
                "description": "A string representing the name of the guest.",
                "type": "string"
            }
        },
        "required": [
            "guest_name"
        ],
        "type": "object"
    },
    "internal_valid_room_change_reason": {
        "additionalProperties": False,
        "properties": {
            "reason": {
                "description": "A string representing the reason for a room change request.",
                "type": "string"
            }
        },
        "required": [
            "reason"
        ],
        "type": "object"
    },
    "internal_valid_room_id": {
        "additionalProperties": False,
        "properties": {
            "room_id": {
                "description": "A string representing the ID of a specific room.",
                "type": "string"
            }
        },
        "required": [
            "room_id"
        ],
        "type": "object"
    },
    "internal_valid_room_service_item": {
        "additionalProperties": False,
        "properties": {
            "order_items": {
                "description": "A list of objects representing each room service order entry, where each object contains a \"name\" field for the menu item and a \"quantity\" field for how many of that item to order.",
                "items": {
                    "additionalProperties": False,
                    "properties": {
                        "name": {
                            "description": "The name of the menu item.",
                            "type": "string"
                        },
                        "quantity": {
                            "description": "Quantity for the menu item.",
                            "type": "integer"
                        }
                    },
                    "required": [
                        "name",
                        "quantity"
                    ],
                    "type": "object"
                },
                "type": "array"
            },
            "order_type": {
                "description": "A string representing a category of the room service provided by the hotel.",
                "type": "string"
            }
        },
        "required": [
            "order_type",
            "order_items"
        ],
        "type": "object"
    },
    "internal_valid_room_service_order_type": {
        "additionalProperties": False,
        "properties": {
            "order_type": {
                "description": "A string representing a category of the room service provided by the hotel.",
                "type": "string"
            }
        },
        "required": [
            "order_type"
        ],
        "type": "object"
    },
    "internal_valid_room_service_payment_method": {
        "additionalProperties": False,
        "properties": {
            "payment_method": {
                "description": "A string indicating how the guest will pay for the room service.",
                "type": "string"
            }
        },
        "required": [
            "payment_method"
        ],
        "type": "object"
    },
    "internal_valid_room_type": {
        "additionalProperties": False,
        "properties": {
            "room_type": {
                "description": "A string representing the category of room the guest wishes to book or switch to.",
                "type": "string"
            }
        },
        "required": [
            "room_type"
        ],
        "type": "object"
    },
    "modify_reservation": {
        "additionalProperties": False,
        "properties": {
            "amount": {
                "description": "A float representing the amount of money provided by the user for a given transaction.",
                "type": "number"
            },
            "check_in_date": {
                "description": "A string of the format \"YYYY-MM-DD\" representing the date when the guest expects to check in.",
                "type": "string"
            },
            "check_out_date": {
                "description": "A string of the format \"YYYY-MM-DD\" representing the date when the guest expects to check out.",
                "type": "string"
            },
            "guest_name": {
                "description": "A string representing the name of the guest.",
                "type": "string"
            },
            "old_check_in_date": {
                "description": "A string of the format \"YYYY-MM-DD\" representing the original check-in date before modification.",
                "type": "string"
            },
            "old_check_out_date": {
                "description": "A string of the format \"YYYY-MM-DD\" representing the original check-out date before modification.",
                "type": "string"
            },
            "room_type": {
                "description": "A string representing the category of room the guest wishes to book or switch to.",
                "type": "string"
            }
        },
        "required": [
            "guest_name",
            "old_check_in_date",
            "old_check_out_date",
            "check_in_date",
            "check_out_date",
            "room_type",
            "amount"
        ],
        "type": "object"
    },
    "place_room_service_order": {
        "additionalProperties": False,
        "properties": {
            "amount": {
                "description": "A float representing the amount of money provided by the user for a given transaction.",
                "type": "number"
            },
            "guest_name": {
                "description": "A string representing the name of the guest.",
                "type": "string"
            },
            "order_items": {
                "description": "A list of objects representing each room service order entry, where each object contains a \"name\" field for the menu item and a \"quantity\" field for how many of that item to order.",
                "items": {
                    "additionalProperties": False,
                    "properties": {
                        "name": {
                            "description": "The name of the menu item.",
                            "type": "string"
                        },
                        "quantity": {
                            "description": "Quantity for the menu item.",
                            "type": "integer"
                        }
                    },
                    "required": [
                        "name",
                        "quantity"
                    ],
                    "type": "object"
                },
                "type": "array"
            },
            "order_type": {
                "description": "A string representing a category of the room service provided by the hotel.",
                "type": "string"
            },
            "payment_method": {
                "description": "A string indicating how the guest will pay for the room service.",
                "type": "string"
            },
            "room_id": {
                "description": "A string representing the ID of a specific room.",
                "type": "string"
            }
        },
        "required": [
            "guest_name",
            "room_id",
            "order_type",
            "order_items",
            "payment_method"
        ],
        "type": "object"
    },
    "process_guest_checkin": {
        "additionalProperties": False,
        "properties": {
            "check_in_date": {
                "description": "A string of the format \"YYYY-MM-DD\" representing the date when the guest expects to check in.",
                "type": "string"
            },
            "check_out_date": {
                "description": "A string of the format \"YYYY-MM-DD\" representing the date when the guest expects to check out.",
                "type": "string"
            },
            "guest_name": {
                "description": "A string representing the name of the guest.",
                "type": "string"
            },
            "identification": {
                "additionalProperties": False,
                "description": "A dictionary of the guest's identification document, including the type of the document and the guest's birthday.",
                "properties": {
                    "birthday": {
                        "description": "A string representing the guest's date of birth in YYYY-MM-DD format.",
                        "type": "string"
                    },
                    "type": {
                        "description": "A string representing the type of the identification document (e.g., passport, driver_license).",
                        "type": "string"
                    }
                },
                "required": [
                    "type",
                    "birthday"
                ],
                "type": "object"
            }
        },
        "required": [
            "guest_name",
            "check_in_date",
            "check_out_date",
            "identification"
        ],
        "type": "object"
    },
    "process_guest_checkout": {
        "additionalProperties": False,
        "properties": {
            "guest_name": {
                "description": "A string representing the name of the guest.",
                "type": "string"
            },
            "key_returned": {
                "description": "A boolean value indicating whether the guest has returned their room key upon checkout.",
                "type": "boolean"
            }
        },
        "required": [
            "guest_name",
            "key_returned"
        ],
        "type": "object"
    },
    "register_loyalty_member": {
        "additionalProperties": False,
        "properties": {
            "guest_name": {
                "description": "A string representing the name of the guest.",
                "type": "string"
            }
        },
        "required": [
            "guest_name"
        ],
        "type": "object"
    },
    "request_room_change": {
        "additionalProperties": False,
        "properties": {
            "amount": {
                "description": "A float representing the amount of money provided by the user for a given transaction.",
                "type": "number"
            },
            "guest_name": {
                "description": "A string representing the name of the guest.",
                "type": "string"
            },
            "reason": {
                "description": "A string representing the reason for a room change request.",
                "type": "string"
            },
            "room_type": {
                "description": "A string representing the category of room the guest wishes to book or switch to.",
                "type": "string"
            }
        },
        "required": [
            "guest_name",
            "amount",
            "reason",
            "room_type"
        ],
        "type": "object"
    },
    "show_available_rooms": {
        "additionalProperties": False,
        "properties": {},
        "required": [],
        "type": "object"
    },
    "show_room_change_options": {
        "additionalProperties": False,
        "properties": {},
        "required": [],
        "type": "object"
    }
}
