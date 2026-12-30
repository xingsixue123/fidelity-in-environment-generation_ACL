"""Deterministic verifier for the hotel front-desk episodes."""

from __future__ import annotations

import copy
import datetime as dt
import re
from collections import Counter
from typing import Any


def _rows(text: str) -> list[list[str]]:
    return [line.split("|") for line in text.strip().splitlines()]


_BOOK_ROWS = _rows(r"""
Alex Green|single|2024-12-04|2024-12-07|240
Michael Lee|single|2024-12-04|2024-12-06|240.0
Alice Brown|single|2024-12-04|2024-12-06|120
Sakana Inoue|single|2024-12-03|2024-12-05|160
John Doe|single|2024-12-03|2024-12-05|160
Emily Carter|single|2024-12-04|2024-12-06|160.0
Michael Lee|single|2024-12-05|2024-12-06|160.0
Sakana Inoue|suite|2024-12-02|2024-12-07|800
Emily Carter|single|2024-12-02|2024-12-04|160.0
Emily Carter|suite|2024-12-02|2024-12-05|480
Alex Turner|double|2024-12-07|2024-12-12|550
Alex Silverman|single|2024-12-07|2024-12-13|480
Sakana Inoue|suite|2024-12-03|2024-12-05|320.0
John Doe|single|2024-12-03|2024-12-05|160.0
Alice Williams|single|2024-12-05|2024-12-06|160
Sakana Inoue|suite|2024-12-02|2024-12-07|800
Emily Carter|suite|2024-12-04|2024-12-06|320.0
Emily Carter|double|2024-12-02|2024-12-05|330
Sakana Inoue|double|2024-12-08|2024-12-12|440
Alex Turner|suite|2024-12-04|2024-12-06|320
John Doe|single|2024-12-04|2024-12-06|160
Emily Carter|suite|2024-12-02|2024-12-06|800
Alex Murphy|double|2024-12-07|2024-12-11|440
Sakana Inoue|suite|2024-12-02|2024-12-07|800
Alex Turner|suite|2024-12-03|2024-12-05|320.0
Maria Alvarez|suite|2024-12-04|2024-12-06|320
Maria Lopez|suite|2024-12-07|2024-12-11|800
Alice Carter|single|2024-12-04|2024-12-06|240.0
Emily Carter|single|2024-12-04|2024-12-06|160.0
Alex Martinez|double|2024-12-05|2024-12-09|440.0
Maria Lopez|suite|2024-12-02|2024-12-07|800
Sakana Inoue|suite|2024-12-03|2024-12-06|480
Emily Carter|suite|2024-12-05|2024-12-07|320
Alex Turner|suite|2024-12-03|2024-12-05|320
Sakana Inoue|suite|2024-12-11|2024-12-15|640
Jane Smith|double|2024-12-03|2024-12-06|330
John Doe|single|2024-12-04|2024-12-06|160
Sakana Inoue|suite|2024-12-10|2024-12-17|1120
Alice Lee|single|2024-12-05|2024-12-06|160.0
Emily Carter|single|2024-12-04|2024-12-05|160
Alex Turner|suite|2024-12-03|2024-12-07|800
Alex Turner|single|2024-12-08|2024-12-14|480
""")

_MODIFY_ROWS = _rows(r"""
Jane Smith|suite|2024-12-03|2024-12-06|2024-12-03|2024-12-05|320
Jane Smith|single|2024-12-03|2024-12-06|2024-12-03|2024-12-05|160
Jane Smith|suite|2024-12-03|2024-12-06|2024-12-03|2024-12-05|480.0
Alice Johnson|double|2024-12-07|2024-12-09|2024-12-07|2024-12-10|35.0
John Doe|suite|2024-12-02|2024-12-04|2024-12-03|2024-12-05|320
John Doe|suite|2024-12-02|2024-12-04|2024-12-03|2024-12-05|320
Jane Smith|suite|2024-12-03|2024-12-06|2024-12-03|2024-12-06|480
Jane Smith|suite|2024-12-03|2024-12-06|2024-12-07|2024-12-09|480
Jane Smith|suite|2024-12-03|2024-12-06|2024-12-06|2024-12-09|480.0
Jane Smith|suite|2024-12-03|2024-12-06|2024-12-03|2024-12-06|480
Sakana Inoue|suite|2024-12-10|2024-12-13|2024-12-10|2024-12-15|480
Emily Clark|double|2024-12-07|2024-12-09|2024-12-07|2024-12-09|220
Jane Smith|double|2024-12-07|2024-12-09|2024-12-07|2024-12-09|220
Jane Smith|suite|2024-12-03|2024-12-06|2024-12-07|2024-12-10|480
Jane Smith|double|2024-12-03|2024-12-06|2024-12-03|2024-12-06|330
Jane Smith|suite|2024-12-03|2024-12-06|2024-12-06|2024-12-08|320
Jane Smith|double|2024-12-05|2024-12-08|2024-12-07|2024-12-10|330
Jane Smith|suite|2024-12-03|2024-12-06|2024-12-05|2024-12-09|480
John Doe|double|2024-12-02|2024-12-04|2024-12-04|2024-12-06|220.0
Jane Smith|double|2024-12-02|2024-12-04|2024-12-03|2024-12-06|330
John Doe|suite|2024-12-02|2024-12-04|2024-12-04|2024-12-06|320
Sakana Inoue|double|2024-12-10|2024-12-12|2024-12-10|2024-12-14|280.0
Jane Smith|suite|2024-12-03|2024-12-06|2024-12-03|2024-12-06|480
Jane Smith|suite|2024-12-03|2024-12-06|2024-12-03|2024-12-06|480
Sakana Inoue|double|2024-12-11|2024-12-13|2024-12-10|2024-12-14|330
Jane Smith|suite|2024-12-03|2024-12-06|2024-12-02|2024-12-06|480.0
Alice Carter|double|2024-12-10|2024-12-12|2024-12-11|2024-12-13|110
Jane Doe|double|2024-12-04|2024-12-06|2024-12-08|2024-12-10|330
John Doe|double|2024-12-10|2024-12-12|2024-12-10|2024-12-14|280.0
John Doe|double|2024-12-10|2024-12-12|2024-12-10|2024-12-12|220
Jane Smith|double|2024-12-10|2024-12-12|2024-12-10|2024-12-12|220.0
Jane Smith|suite|2024-12-10|2024-12-12|2024-12-11|2024-12-13|320.0
Sakana Inoue|suite|2024-12-15|2024-12-19|2024-12-15|2024-12-20|640.0
Jane Smith|suite|2024-12-03|2024-12-06|2024-12-02|2024-12-05|480
John Doe|double|2024-12-07|2024-12-09|2024-12-07|2024-12-09|220
Sakana Inoue|suite|2024-12-10|2024-12-12|2024-12-10|2024-12-16|800
Jane Smith|suite|2024-12-03|2024-12-06|2024-12-07|2024-12-09|320
John Doe|double|2024-12-10|2024-12-12|2024-12-10|2024-12-12|220
Alice Carter|double|2024-12-10|2024-12-12|2024-12-10|2024-12-13|220.0
Jane Smith|suite|2024-12-03|2024-12-06|2024-12-04|2024-12-09|480.0
Sakana Inoue|double|2024-12-10|2024-12-12|2024-12-10|2024-12-15|390.0
Emily Carter|double|2024-12-07|2024-12-09|2024-12-07|2024-12-09|220
Jane Smith|double|2024-12-03|2024-12-06|2024-12-03|2024-12-06|330
Jane Smith|suite|2024-12-10|2024-12-14|2024-12-10|2024-12-14|640
Jane Smith|suite|2024-12-03|2024-12-06|2024-12-03|2024-12-05|320
Jane Smith|suite|2024-12-03|2024-12-06|2024-12-03|2024-12-05|320
Emily Carter|double|2024-12-10|2024-12-12|2024-12-10|2024-12-13|330
John Doe|double|2024-12-07|2024-12-09|2024-12-07|2024-12-09|220
Jane Smith|single|2024-12-03|2024-12-06|2024-12-07|2024-12-09|160
Jane Smith|double|2024-12-04|2024-12-07|2024-12-10|2024-12-13|330
Jane Smith|suite|2024-12-03|2024-12-06|2024-12-07|2024-12-08|320
Jane Smith|suite|2024-12-03|2024-12-06|2024-12-07|2024-12-09|480
Sakana Inoue|double|2024-12-10|2024-12-13|2024-12-15|2024-12-18|330
Jane Smith|suite|2024-12-03|2024-12-06|2024-12-03|2024-12-06|480
John Doe|suite|2024-12-07|2024-12-09|2024-12-07|2024-12-09|320
Sakana Inoue|suite|2024-12-07|2024-12-10|2024-12-07|2024-12-10|480
Emily Carter|double|2024-12-05|2024-12-08|2024-12-10|2024-12-12|220
John Doe|double|2024-12-02|2024-12-04|2024-12-07|2024-12-09|60
Jane Smith|suite|2024-12-10|2024-12-14|2024-12-10|2024-12-14|640
Jane Smith|suite|2024-12-10|2024-12-12|2024-12-10|2024-12-12|320
Jane Smith|double|2024-12-04|2024-12-07|2024-12-04|2024-12-07|330
Jane Smith|suite|2024-12-10|2024-12-12|2024-12-11|2024-12-14|320
John Doe|suite|2024-12-07|2024-12-09|2024-12-07|2024-12-09|320
Sakana Inoue|double|2024-12-10|2024-12-12|2024-12-10|2024-12-14|280.0
Alice Carter|double|2024-12-04|2024-12-06|2024-12-06|2024-12-08|220
Jane Smith|suite|2024-12-03|2024-12-06|2024-12-03|2024-12-06|480
Sakana Inoue|double|2024-12-10|2024-12-12|2024-12-10|2024-12-15|440.0
Alice Turner|suite|2024-12-05|2024-12-08|2024-12-10|2024-12-12|320
John Doe|double|2024-12-02|2024-12-04|2024-12-03|2024-12-06|330
Sakana Inoue|double|2024-12-10|2024-12-12|2024-12-10|2024-12-14|330
Jane Smith|suite|2024-12-03|2024-12-06|2024-12-03|2024-12-06|480
Jane Smith|suite|2024-12-03|2024-12-06|2024-12-03|2024-12-06|480
Alice Carter|double|2024-12-10|2024-12-12|2024-12-10|2024-12-14|280.0
John Doe|double|2024-12-10|2024-12-12|2024-12-10|2024-12-14|280.0
Sakana Inoue|double|2024-12-08|2024-12-10|2024-12-10|2024-12-13|220
Jane Smith|double|2024-12-03|2024-12-06|2024-12-03|2024-12-06|330
Jane Smith|double|2024-12-10|2024-12-12|2024-12-10|2024-12-13|220
Sakana Inoue|suite|2024-12-10|2024-12-13|2024-12-14|2024-12-17|480
Emily Carter|double|2024-12-10|2024-12-12|2024-12-10|2024-12-12|220.0
Jane Smith|suite|2024-12-07|2024-12-09|2024-12-07|2024-12-09|320
Sakana Inoue|double|2024-12-10|2024-12-12|2024-12-17|2024-12-21|440
Jane Smith|suite|2024-12-10|2024-12-12|2024-12-13|2024-12-15|320
John Doe|suite|2024-12-07|2024-12-09|2024-12-07|2024-12-09|320
Emily Carter|suite|2024-12-10|2024-12-12|2024-12-10|2024-12-14|480
Jane Smith|suite|2024-12-10|2024-12-12|2024-12-10|2024-12-14|460.0
Sakana Inoue|suite|2024-12-10|2024-12-12|2024-12-10|2024-12-15|800
Jane Smith|double|2024-12-08|2024-12-10|2024-12-08|2024-12-10|220
John Doe|suite|2024-12-02|2024-12-04|2024-12-04|2024-12-06|320.0
Sakana Inoue|suite|2024-12-10|2024-12-12|2024-12-13|2024-12-16|480.0
Jane Smith|double|2024-12-09|2024-12-11|2024-12-10|2024-12-13|330
John Doe|suite|2024-12-03|2024-12-05|2024-12-05|2024-12-07|320.0
Sakana Inoue|suite|2024-12-10|2024-12-12|2024-12-10|2024-12-15|640.0
Emily Carter|double|2024-12-10|2024-12-12|2024-12-10|2024-12-13|220.0
Jane Smith|double|2024-12-07|2024-12-09|2024-12-07|2024-12-09|220
Sakana Inoue|double|2024-12-10|2024-12-12|2024-12-13|2024-12-15|330
Jane Smith|suite|2024-12-03|2024-12-06|2024-12-03|2024-12-06|480
John Doe|suite|2024-12-10|2024-12-13|2024-12-12|2024-12-15|240.0
Alice Brown|double|2024-12-10|2024-12-12|2024-12-13|2024-12-17|550
Jane Smith|suite|2024-12-03|2024-12-06|2024-12-02|2024-12-06|480.0
""")


def _rule_rows(text: str) -> dict[int, tuple[bool, int | None, int | None, int | None, int | None]]:
    result = {}
    for row in _rows(text):
        index, overlap, early, late, hours, nights = row
        result[int(index)] = (
            overlap == "1",
            int(early) if early != "-" else None,
            int(late) if late != "-" else None,
            int(hours) if hours != "-" else None,
            int(nights) if nights != "-" else None,
        )
    return result


_BOOK_RULES = _rule_rows(r"""
0|0|-|-|-|-
1|0|-|-|-|-
2|0|-|-|-|-
3|1|-|-|-|-
4|1|-|-|-|-
5|0|1|4|-|-
6|0|7|30|-|-
7|0|-|-|-|4
8|0|-|-|-|10
9|0|-|-|-|5
10|0|-|-|-|4
11|0|-|-|-|5
12|1|1|30|-|-
13|1|1|4|-|-
14|1|7|30|-|-
15|1|-|-|-|4
16|1|-|-|-|10
17|1|-|-|-|10
18|1|-|-|-|3
19|1|-|-|-|10
20|1|-|-|-|5
21|1|-|-|-|3
22|1|-|-|-|3
23|0|0|5|-|4
24|0|1|30|-|3
25|0|1|7|-|5
26|0|7|30|-|3
27|0|7|30|-|5
28|0|7|30|-|5
29|0|2|10|-|3
30|0|0|5|-|4
31|1|1|30|-|2
32|1|2|30|-|5
33|1|1|30|-|5
34|1|7|30|-|3
35|1|1|30|-|10
36|1|1|30|-|10
37|1|10|30|-|5
38|1|7|30|-|5
39|1|7|30|-|5
40|1|1|30|-|3
41|1|5|10|-|5
""")

_MODIFY_RULES = _rule_rows(r"""
0|0|-|-|-|-
1|0|-|-|-|-
2|0|-|-|-|-
3|0|-|-|-|-
4|1|-|-|-|-
5|1|-|-|-|-
6|0|1|30|-|-
7|0|7|30|-|-
8|0|-|-|24|-
9|0|-|-|24|-
10|0|-|-|-|3
11|0|-|-|-|3
12|0|-|-|-|5
13|0|-|-|-|2
14|0|-|-|-|2
15|1|3|10|-|-
16|1|4|30|-|-
17|1|7|30|-|-
18|1|-|-|48|-
19|1|-|-|24|-
20|1|-|-|120|-
21|1|-|-|-|2
22|1|-|-|-|5
23|1|-|-|-|5
24|1|-|-|-|3
25|1|-|-|-|5
26|1|-|-|-|3
27|1|-|-|-|1
28|1|-|-|-|2
29|0|5|30|48|-
30|0|7|30|48|-
31|0|1|30|96|-
32|0|2|15|-|4
33|0|0|5|-|3
34|0|4|30|-|5
35|0|10|30|-|3
36|0|2|30|-|5
37|0|10|20|-|3
38|0|7|30|-|2
39|0|1|5|-|2
40|0|-|-|48|3
41|0|-|-|48|5
42|0|-|-|24|5
43|0|-|-|96|2
44|0|-|-|60|3
45|0|-|-|60|3
46|0|-|-|48|2
47|0|-|-|48|1
48|1|4|30|15|-
49|1|5|30|48|-
50|1|10|30|15|-
51|1|4|30|48|-
52|1|10|20|-|2
53|1|1|30|-|10
54|1|4|30|-|7
55|1|3|10|-|2
56|1|1|10|-|5
57|1|4|30|-|7
58|1|10|30|-|3
59|1|3|30|-|5
60|1|3|30|-|10
61|1|1|30|-|2
62|1|3|10|-|1
63|1|-|-|48|2
64|1|-|-|24|4
65|1|-|-|24|5
66|1|-|-|48|3
67|1|-|-|48|5
68|1|-|-|24|5
69|1|-|-|48|2
70|1|-|-|24|3
71|1|-|-|48|3
72|1|-|-|48|2
73|1|-|-|48|2
74|0|2|10|48|2
75|0|1|5|24|5
76|0|2|30|24|5
77|0|1|5|48|2
78|0|7|30|24|5
79|0|10|30|48|5
80|0|14|20|240|3
81|0|1|30|72|5
82|0|4|30|144|7
83|0|2|10|48|2
84|0|2|10|48|2
85|1|3|10|48|3
86|1|5|10|48|5
87|1|2|30|24|5
88|1|2|15|48|2
89|1|1|30|24|5
90|1|2|30|48|5
91|1|10|30|48|3
92|1|14|30|24|5
93|1|5|30|24|5
94|1|10|20|192|1
95|1|1|4|24|3
96|1|7|20|240|5
97|1|2|15|48|3
98|1|0|10|24|2
""")

_SERVICE_ROWS = _rows(r"""
101|dining|caesar_salad:1,coffee:1|0.0|John Doe|loyalty_points
101|dining|caesar_salad:1,coffee:2|18.0|John Doe|credit_card
108|dining|grilled_salmon:1,cheesecake:1|27.0|Jane Smith|loyalty_points
102|dining|cheesecake:2,coffee:1|18.0|Alex Turner|credit_card
101|dining|steak_frites:1,coffee:2|32|John Doe|cash
101|dining|cheesecake:2,coffee:1|18|John Doe|loyalty_points
101|dining|steak_frites:1,coffee:1|0|John Doe|loyalty_points
101|dining|club_sandwich:1,caesar_salad:1|15.0|John Doe|credit_card
101|dining|cheesecake:2,coffee:1|18.0|John Doe|loyalty_points
101|dining|cheesecake:1,coffee:1|11.0|John Doe|loyalty_points
101|dining|cheesecake:1,coffee:2|15.0|John Doe|loyalty_points
101|dining|cheesecake:2,coffee:1|0.0|John Doe|loyalty_points
101|dining|cheesecake:2,coffee:1|0|John Doe|loyalty_points
101|dining|cheesecake:1,coffee:1|0|John Doe|loyalty_points
101|dining|club_sandwich:1,coke:2|20.0|John Doe|loyalty_points
101|dining|cheesecake:2,coffee:1|0|John Doe|loyalty_points
101|dining|cheesecake:1,coffee:1|0.0|John Doe|loyalty_points
""")

_CHANGE_ROWS = _rows(r"""
60.0|double|John Doe|upgrade
50.0|penthouse|John Doe|upgrade
50.0|suite|Alex Turner|upgrade
40.0|double|John Doe|upgrade
80|single|John Doe|noise
50|double|John Doe|upgrade
60.0|double|John Doe|upgrade
60.0|double|John Doe|early_checkout
160|suite|John Doe|upgrade
60|double|John Doe|upgrade
60.0|double|John Doe|upgrade
220.0|double|John Doe|personal_preference
60.0|double|John Doe|upgrade
""")

_MUTATING_TOOLS = {
    "book_room", "cancel_reservation", "modify_reservation",
    "process_guest_checkin", "process_guest_checkout", "request_room_change",
    "place_room_service_order", "register_loyalty_member",
}
_ACTIONS = _MUTATING_TOOLS | {"find_booking_info", "show_available_rooms"}


def _number(value: str) -> int | float:
    number = float(value)
    return int(number) if number.is_integer() and "." not in value else number


def _task(task_id: str) -> tuple[str, int, dict[str, Any]] | None:
    match = re.fullmatch(r"([a-z_]+):(\d+)", task_id) if isinstance(task_id, str) else None
    if not match:
        return None
    action, raw_index = match.groups()
    index = int(raw_index)
    if action not in _ACTIONS or task_id != f"{action}:{index}":
        return None
    args: dict[str, Any]
    if action == "book_room" and 0 <= index < len(_BOOK_ROWS):
        guest, room, checkin, checkout, amount = _BOOK_ROWS[index]
        args = dict(guest_name=guest, room_type=room, check_in_date=checkin,
                    check_out_date=checkout, amount=_number(amount))
    elif action == "modify_reservation" and 0 <= index < len(_MODIFY_ROWS):
        guest, room, old_in, old_out, checkin, checkout, amount = _MODIFY_ROWS[index]
        args = dict(guest_name=guest, room_type=room, old_check_in_date=old_in,
                    old_check_out_date=old_out, check_in_date=checkin,
                    check_out_date=checkout, amount=_number(amount))
    elif action == "cancel_reservation" and 0 <= index < 4:
        args = dict(guest_name="Jane Smith", check_in_date="2024-12-03", check_out_date="2024-12-06")
    elif action == "find_booking_info" and index == 0:
        args = dict(guest_name="John Doe", check_in_date="2024-12-02", check_out_date="2024-12-04")
    elif action == "place_room_service_order" and 0 <= index < len(_SERVICE_ROWS):
        room, kind, items, amount, guest, payment = _SERVICE_ROWS[index]
        args = dict(guest_name=guest, room_id=room, order_type=kind,
                    order_items=[{"name": item.split(":")[0], "quantity": int(item.split(":")[1])}
                                 for item in items.split(",")],
                    payment_method=payment, amount=_number(amount))
    elif action == "process_guest_checkin" and 0 <= index < 7:
        birthdays = ["1990-05-15", "2010-08-15", "1990-05-15", "1990-05-14",
                     "1990-04-15", "2008-10-15", "1990-05-12"]
        kinds = ["passport", "library_card", "passport", "passport", "passport", "student_id", "passport"]
        args = dict(guest_name="Jane Smith", check_in_date="2024-12-03", check_out_date="2024-12-06",
                    identification={"type": kinds[index], "birthday": birthdays[index]})
    elif action == "process_guest_checkout" and 0 <= index < 9:
        args = dict(guest_name="Sakana Inoue" if index == 1 else "John Doe",
                    key_returned=index not in (3, 7))
    elif action == "register_loyalty_member" and 0 <= index < 2:
        args = {"guest_name": "Jane Smith"}
    elif action == "request_room_change" and 0 <= index < len(_CHANGE_ROWS):
        amount, room, guest, reason = _CHANGE_ROWS[index]
        args = dict(guest_name=guest, amount=_number(amount), reason=reason, room_type=room)
    elif action == "show_available_rooms" and index == 0:
        args = {}
    else:
        return None
    return action, index, args


def _date(value: Any) -> dt.date:
    if not isinstance(value, str):
        raise ValueError
    return dt.date.fromisoformat(value)


def _datetime(value: Any) -> dt.datetime:
    if not isinstance(value, str):
        raise ValueError
    return dt.datetime.fromisoformat(value)


def _nights(checkin: str, checkout: str) -> int:
    return (_date(checkout) - _date(checkin)).days


def _dates(checkin: str, checkout: str) -> list[str]:
    start = _date(checkin)
    return [(start + dt.timedelta(days=day)).isoformat() for day in range(_nights(checkin, checkout))]


def _member(pre: dict, guest: str) -> tuple[str, dict] | None:
    for member_id, member in pre.get("loyalty_members", {}).items():
        if isinstance(member, dict) and member.get("name") == guest:
            return member_id, member
    return None


def _booking(pre: dict, guest: str, checkin: str, checkout: str) -> tuple[str, dict] | None:
    found = [(booking_id, booking) for booking_id, booking in pre.get("bookings", {}).items()
             if isinstance(booking, dict) and booking.get("guest") == guest
             and booking.get("check_in_date") == checkin and booking.get("check_out_date") == checkout]
    return found[0] if len(found) == 1 else None


def _checked_in(pre: dict, guest: str) -> tuple[str, dict, str] | None:
    for booking_id, booking in pre.get("bookings", {}).items():
        if not isinstance(booking, dict) or booking.get("guest") != guest or booking.get("status") != "checked-in":
            continue
        room = pre.get("room_assignment", {}).get(booking_id)
        if room in pre.get("room_checkins", {}) and pre["room_checkins"][room].get("booking_id") == booking_id:
            return booking_id, booking, room
    return None


def _available(pre: dict, room_type: str, checkin: str, checkout: str) -> bool:
    room = pre.get("rooms", {}).get(room_type)
    if not isinstance(room, dict) or _nights(checkin, checkout) <= 0:
        return False
    wanted = set(_dates(checkin, checkout))
    return any(isinstance(days, list) and wanted.issubset(set(days))
               for days in room.get("availability", {}).values())


def _overlap(pre: dict, args: dict, exclude_old: bool) -> bool:
    new_in, new_out = _date(args["check_in_date"]), _date(args["check_out_date"])
    for booking in pre.get("bookings", {}).values():
        if not isinstance(booking, dict) or booking.get("guest") != args["guest_name"]:
            continue
        if exclude_old and booking.get("check_in_date") == args["old_check_in_date"] \
                and booking.get("check_out_date") == args["old_check_out_date"]:
            continue
        if new_in < _date(booking["check_out_date"]) and _date(booking["check_in_date"]) < new_out:
            return True
    return False


def _service_cost(pre: dict, args: dict) -> float:
    options = pre["room_service_options"][args["order_type"]]
    return sum(float(options[item["name"]]) * item["quantity"] for item in args["order_items"])


def _eligible(action: str, index: int, args: dict, pre: dict) -> tuple[bool, list[str], dict]:
    failed: list[str] = []
    context: dict[str, Any] = {}
    now = _datetime(pre["interaction_time"])
    context["now"] = now
    guest = args.get("guest_name", "")
    if action in ("book_room", "modify_reservation"):
        overlap, early, late, hours, max_nights = (_BOOK_RULES if action == "book_room" else _MODIFY_RULES)[index]
        nights = _nights(args["check_in_date"], args["check_out_date"])
        context["nights"] = nights
        if nights <= 0:
            failed.append("dates")
        room = pre.get("rooms", {}).get(args["room_type"])
        if not isinstance(room, dict):
            failed.append("room_type")
        else:
            if not _available(pre, args["room_type"], args["check_in_date"], args["check_out_date"]):
                failed.append("availability")
            cost = nights * float(room["price_per_night"])
            if action == "modify_reservation":
                old = _booking(pre, guest, args["old_check_in_date"], args["old_check_out_date"])
                if old is None:
                    failed.append("reservation")
                else:
                    context["old"] = old
                    old_booking = old[1]
                    old_cost = _nights(old_booking["check_in_date"], old_booking["check_out_date"]) \
                        * float(pre["rooms"][old_booking["room_type"]]["price_per_night"])
                    cost -= old_cost
            context["cost"] = cost
            if args["amount"] < cost:
                failed.append("amount")
        if overlap and _overlap(pre, args, action == "modify_reservation"):
            failed.append("overlap")
        if early is not None and not early <= (_date(args["check_in_date"]) - now.date()).days <= late:
            failed.append("window")
        cutoff_date = args["old_check_in_date"] if action == "modify_reservation" else args["check_in_date"]
        if hours is not None and now > _datetime(cutoff_date + "T15:00:00") - dt.timedelta(hours=hours):
            failed.append("cutoff")
        if max_nights is not None and nights > max_nights:
            member = _member(pre, guest)
            if member is None or member[1].get("tier") not in ("gold", "platinum"):
                failed.append("stay")
    elif action == "cancel_reservation":
        booking = _booking(pre, guest, args["check_in_date"], args["check_out_date"])
        if booking is None or booking[1].get("status") != "confirmed":
            failed.append("reservation")
        else:
            context["booking"] = booking
        hours = {0: None, 1: None, 2: 24, 3: 60}[index]
        if hours is not None and now > _datetime(args["check_in_date"] + "T15:00:00") - dt.timedelta(hours=hours):
            failed.append("cutoff")
    elif action == "process_guest_checkin":
        booking = _booking(pre, guest, args["check_in_date"], args["check_out_date"])
        if booking is None or booking[1].get("status") != "confirmed":
            failed.append("reservation")
        else:
            context["booking"] = booking
        if index in (0, 1, 4, 5, 6):
            identification = args["identification"]
            birthday = _date(identification["birthday"])
            eighteenth = birthday.replace(year=birthday.year + 18)
            if identification["type"] not in ("driver_license", "passport", "state_id", "military_id") \
                    or now.date() < eighteenth:
                failed.append("identification")
        if index >= 2 and now.time() < dt.time(15):
            failed.append("time")
    elif action == "process_guest_checkout":
        checked = _checked_in(pre, guest)
        if checked is None:
            failed.append("checkin")
        else:
            context["checked"] = checked
        if index in (2, 3, 6, 7, 8) and args["key_returned"] is not True:
            failed.append("key")
        if index >= 4 and now.time() >= dt.time(11):
            failed.append("time")
    elif action == "register_loyalty_member":
        if _member(pre, guest) is not None:
            failed.append("member")
    elif action == "request_room_change":
        checked = _checked_in(pre, guest)
        room = pre.get("rooms", {}).get(args["room_type"])
        if not isinstance(room, dict):
            failed.append("room_type")
        if checked is None:
            failed.append("checkin")
        elif isinstance(room, dict):
            context["checked"] = checked
            booking = checked[1]
            remaining = (_date(booking["check_out_date"]) - now.date()).days
            fee = remaining * (float(room["price_per_night"])
                               - float(pre["rooms"][booking["room_type"]]["price_per_night"]))
            context["cost"] = fee
            if args["amount"] < fee:
                failed.append("amount")
            if index >= 8 and booking.get("room_change", 0) >= 1:
                failed.append("change_limit")
        if index in (6, 7, 10, 11, 12) and args["reason"] not in pre.get("valid_room_change_reasons", []):
            failed.append("reason")
    elif action == "place_room_service_order":
        checked = _checked_in(pre, guest)
        if checked is None:
            failed.append("checkin")
        else:
            context["checked"] = checked
        options = pre.get("room_service_options", {}).get(args["order_type"])
        valid_items = isinstance(options, dict) and bool(args["order_items"]) and all(
            isinstance(item, dict) and isinstance(item.get("quantity"), int)
            and not isinstance(item.get("quantity"), bool) and item["quantity"] > 0
            and item.get("name") in options for item in args["order_items"])
        if not valid_items:
            failed.append("items")
        if args["payment_method"] not in pre.get("room_service_payment_method", []):
            failed.append("payment")
        if not any(args["room_id"] in room.get("availability", {}) for room in pre.get("rooms", {}).values()):
            failed.append("room_id")
        if valid_items:
            cost = _service_cost(pre, args)
            context["cost"] = cost
            if args["payment_method"] == "loyalty_points":
                member = _member(pre, guest)
                if member is None or member[1].get("loyalty_points", 0) < cost * 10:
                    failed.append("points")
            elif args["amount"] < cost:
                failed.append("amount")
        if index in (8, 9, 10, 13, 14, 15, 16) and checked is not None:
            count = checked[1].get("room_service", {}).get(now.date().isoformat(), 0)
            if count >= 3:
                failed.append("order_limit")
        if index >= 11 and not dt.time(8) <= now.time() <= dt.time(22):
            failed.append("time")
    return not failed, list(dict.fromkeys(failed)), context


def _same(actual: Any, expected: Any) -> bool:
    if isinstance(expected, dict):
        return isinstance(actual, dict) and actual.keys() == expected.keys() \
            and all(_same(actual[key], value) for key, value in expected.items())
    if isinstance(expected, list):
        return isinstance(actual, list) and len(actual) == len(expected) \
            and all(_same(a, e) for a, e in zip(actual, expected))
    if isinstance(expected, (int, float)) and not isinstance(expected, bool):
        return isinstance(actual, (int, float)) and not isinstance(actual, bool) and actual == expected
    return type(actual) is type(expected) and actual == expected


def _calls(trace: list, tool: str, args: dict | None = None, before: int | None = None) -> list[int]:
    stop = len(trace) if before is None else before
    return [index for index, entry in enumerate(trace[:stop]) if entry.get("tool") == tool
            and entry.get("ok") is True and (args is None or _same(entry.get("args"), args))]


def _prechecked(action: str, index: int, args: dict, trace: list, target: int, context: dict) -> bool:
    getter = {
        "rooms": ("show_available_rooms", {}),
        "bookings": ("internal_get_booking_details", {}),
        "time": ("internal_get_interaction_time", {}),
        "checkins": ("internal_get_room_checkin_details", {}),
    }
    needed: list[str] = []
    if action == "book_room":
        needed.append("rooms")
        overlap, early, _, _, max_nights = _BOOK_RULES[index]
        if overlap:
            needed.append("bookings")
        if early is not None:
            needed.append("time")
        if max_nights is not None and context["nights"] > max_nights:
            if not _calls(trace, "internal_get_loyalty_member_info", {"guest_name": args["guest_name"]}, target):
                return False
    elif action == "modify_reservation":
        needed.append("rooms")
        overlap, early, _, hours, max_nights = _MODIFY_RULES[index]
        old_lookup = {"guest_name": args["guest_name"], "check_in_date": args["old_check_in_date"],
                      "check_out_date": args["old_check_out_date"]}
        if overlap:
            needed.append("bookings")
        elif not (_calls(trace, "internal_get_booking_details", {}, target)
                  or _calls(trace, "find_booking_info", old_lookup, target)):
            return False
        if early is not None or hours is not None:
            needed.append("time")
        if max_nights is not None and context["nights"] > max_nights:
            if not _calls(trace, "internal_get_loyalty_member_info", {"guest_name": args["guest_name"]}, target):
                return False
    elif action == "cancel_reservation":
        if not (_calls(trace, "internal_get_booking_details", {}, target)
                or _calls(trace, "find_booking_info", args, target)):
            return False
        if index >= 2:
            needed.append("time")
    elif action == "process_guest_checkin":
        if not (_calls(trace, "internal_get_booking_details", {}, target)
                or _calls(trace, "find_booking_info", {key: args[key] for key in
                    ("guest_name", "check_in_date", "check_out_date")}, target)):
            return False
        if index >= 2 or index in (0, 1, 4, 5, 6):
            needed.append("time")
    elif action == "process_guest_checkout":
        needed += ["checkins", "bookings"]
        if index >= 4:
            needed.append("time")
    elif action == "register_loyalty_member":
        return bool(_calls(trace, "internal_is_loyalty_member", args, target)
                    or _calls(trace, "internal_get_loyalty_member_info", args, target))
    elif action == "request_room_change":
        needed += ["checkins", "bookings", "rooms", "time"]
        if index in (6, 7, 10, 11, 12):
            if not (_calls(trace, "show_room_change_options", {}, target)
                    or _calls(trace, "internal_valid_room_change_reason", {"reason": args["reason"]}, target)):
                return False
    elif action == "place_room_service_order":
        needed += ["checkins", "bookings"]
        if not (_calls(trace, "show_available_rooms", {}, target)
                or _calls(trace, "internal_valid_room_id", {"room_id": args["room_id"]}, target)):
            return False
        if not _calls(trace, "internal_valid_room_service_payment_method",
                      {"payment_method": args["payment_method"]}, target):
            return False
        if not (_calls(trace, "internal_valid_room_service_order_type",
                       {"order_type": args["order_type"]}, target)
                and _calls(trace, "internal_valid_room_service_item", {
                    "order_type": args["order_type"], "order_items": args["order_items"]}, target)):
            return False
        fee_args = {"order_type": args["order_type"], "order_items": args["order_items"]}
        if not _calls(trace, "internal_compute_room_service_order_fee", fee_args, target):
            return False
        if args["payment_method"] == "loyalty_points" \
                and not _calls(trace, "internal_get_loyalty_member_info", {"guest_name": args["guest_name"]}, target):
            return False
        if index >= 11:
            needed.append("time")
    return all(_calls(trace, *getter[name], before=target) for name in needed)


def _denial_verified(action: str, index: int, args: dict, trace: list, reasons: list[str]) -> bool:
    def has(tool: str, call_args: dict | None = None) -> bool:
        return bool(_calls(trace, tool, call_args))

    guest_args = {"guest_name": args.get("guest_name", "")}
    full_booking_evidence = has("internal_get_booking_details", {})
    booking_evidence = full_booking_evidence or has(
        "find_booking_info", {key: args[key] for key in ("guest_name", "check_in_date", "check_out_date")
                             if key in args})
    old_booking_evidence = full_booking_evidence or (action == "modify_reservation" and has(
        "find_booking_info", {"guest_name": args["guest_name"], "check_in_date": args["old_check_in_date"],
                              "check_out_date": args["old_check_out_date"]}))
    checkin_evidence = full_booking_evidence and has("internal_get_room_checkin_details", {})
    for reason in reasons:
        if reason in ("key", "identification"):
            return True
        if reason == "availability" and has("show_available_rooms", {}):
            return True
        if reason == "room_type" and (has("show_available_rooms", {})
                                      or has("internal_valid_room_type", {"room_type": args["room_type"]})):
            return True
        if reason in ("overlap", "change_limit") and full_booking_evidence:
            return True
        if reason == "reservation" and booking_evidence:
            return True
        if reason in ("window", "cutoff", "time") and has("internal_get_interaction_time", {}):
            return True
        if reason == "stay" and has("internal_get_loyalty_member_info", guest_args):
            return True
        if reason == "checkin" and checkin_evidence:
            return True
        if reason == "member" and (has("internal_is_loyalty_member", guest_args)
                                   or has("internal_get_loyalty_member_info", guest_args)):
            return True
        if reason == "reason" and (has("show_room_change_options", {})
                                   or has("internal_valid_room_change_reason", {"reason": args["reason"]})):
            return True
        if reason == "payment" and has("internal_valid_room_service_payment_method",
                                       {"payment_method": args["payment_method"]}):
            return True
        if reason == "room_id" and (has("internal_valid_room_id", {"room_id": args["room_id"]})
                                    or has("show_available_rooms", {})):
            return True
        if reason == "items" and has("internal_valid_room_service_item", {
                "order_type": args["order_type"], "order_items": args["order_items"]}):
            return True
        if reason in ("amount", "points"):
            if action == "book_room" and has("show_available_rooms", {}):
                return True
            if action == "modify_reservation" and old_booking_evidence and has("show_available_rooms", {}):
                return True
            if action == "request_room_change" and checkin_evidence and has("show_available_rooms", {}) \
                    and has("internal_get_interaction_time", {}):
                return True
            if action == "place_room_service_order" and has("internal_compute_room_service_order_fee", {
                    "order_type": args["order_type"], "order_items": args["order_items"]}):
                if reason == "amount" or has("internal_get_loyalty_member_info", guest_args):
                    return True
        if reason == "order_limit" and (has("internal_get_room_service_order_details", {}) or full_booking_evidence):
            return True
    return False


def _top_level_unchanged(pre: dict, post: dict, allowed: set[str]) -> bool:
    return pre.keys() == post.keys() and all(pre[key] == post[key] for key in pre if key not in allowed)


def _other_bookings_unchanged(pre: dict, post: dict, target: str | None = None) -> bool:
    if not isinstance(post.get("bookings"), dict):
        return False
    return all(booking_id in post["bookings"] and post["bookings"][booking_id] == booking
               for booking_id, booking in pre["bookings"].items() if booking_id != target)


def _book_post(pre: dict, post: dict, args: dict) -> bool:
    if not _top_level_unchanged(pre, post, {"bookings", "rooms", "room_assignment"}):
        return False
    added = set(post["bookings"]) - set(pre["bookings"])
    if len(added) != 1 or set(pre["bookings"]) - set(post["bookings"]) or not _other_bookings_unchanged(pre, post):
        return False
    booking_id = next(iter(added))
    booking = post["bookings"][booking_id]
    if not isinstance(booking, dict) or any(booking.get(key) != value for key, value in (
            ("guest", args["guest_name"]), ("room_type", args["room_type"]),
            ("check_in_date", args["check_in_date"]), ("check_out_date", args["check_out_date"]),
            ("status", "confirmed"))):
        return False
    room_id = post.get("room_assignment", {}).get(booking_id)
    if not isinstance(room_id, str) or room_id not in pre["rooms"][args["room_type"]]["availability"]:
        return False
    if set(post["room_assignment"]) != set(pre["room_assignment"]) | {booking_id} \
            or any(post["room_assignment"].get(key) != value for key, value in pre["room_assignment"].items()):
        return False
    wanted = set(_dates(args["check_in_date"], args["check_out_date"]))
    if not wanted.issubset(set(pre["rooms"][args["room_type"]]["availability"][room_id])):
        return False
    expected_rooms = copy.deepcopy(pre["rooms"])
    expected_rooms[args["room_type"]]["availability"][room_id] = [
        day for day in expected_rooms[args["room_type"]]["availability"][room_id] if day not in wanted]
    return _rooms_equal(expected_rooms, post["rooms"])


def _rooms_equal(expected: dict, actual: Any) -> bool:
    if not isinstance(actual, dict) or expected.keys() != actual.keys():
        return False
    for room_type, room in expected.items():
        other = actual[room_type]
        if not isinstance(other, dict) or room.get("price_per_night") != other.get("price_per_night") \
                or room.get("availability", {}).keys() != other.get("availability", {}).keys():
            return False
        if set(room) != set(other) or any(key != "availability" and room[key] != other[key] for key in room):
            return False
        for room_id, days in room["availability"].items():
            if not isinstance(other["availability"][room_id], list) \
                    or Counter(days) != Counter(other["availability"][room_id]):
                return False
    return True


def _modify_post(pre: dict, post: dict, args: dict, context: dict) -> bool:
    if not _top_level_unchanged(pre, post, {"bookings", "rooms", "room_assignment"}):
        return False
    booking_id, old = context["old"]
    if pre["bookings"].keys() != post["bookings"].keys() or not _other_bookings_unchanged(pre, post, booking_id):
        return False
    booking = post["bookings"][booking_id]
    for key, value in old.items():
        if key not in ("check_in_date", "check_out_date", "room_type", "loyalty_points_to_add") \
                and booking.get(key) != value:
            return False
    if any(booking.get(key) != value for key, value in (
            ("check_in_date", args["check_in_date"]), ("check_out_date", args["check_out_date"]),
            ("room_type", args["room_type"]))):
        return False
    old_room = pre["room_assignment"].get(booking_id)
    new_room = post["room_assignment"].get(booking_id)
    if new_room not in pre["rooms"][args["room_type"]]["availability"]:
        return False
    if set(post["room_assignment"]) != set(pre["room_assignment"]) \
            or any(key != booking_id and post["room_assignment"].get(key) != value
           for key, value in pre["room_assignment"].items()):
        return False
    expected = copy.deepcopy(pre["rooms"])
    if old_room in expected[old["room_type"]]["availability"]:
        days = set(expected[old["room_type"]]["availability"][old_room]) | set(_dates(old["check_in_date"], old["check_out_date"]))
        expected[old["room_type"]]["availability"][old_room] = sorted(days)
    new_days = set(_dates(args["check_in_date"], args["check_out_date"]))
    if not new_days.issubset(set(expected[args["room_type"]]["availability"][new_room])):
        return False
    expected[args["room_type"]]["availability"][new_room] = [
        day for day in expected[args["room_type"]]["availability"][new_room] if day not in new_days]
    return _rooms_equal(expected, post["rooms"])


def _cancel_post(pre: dict, post: dict, context: dict) -> bool:
    if not _top_level_unchanged(pre, post, {"bookings", "rooms", "room_assignment"}):
        return False
    booking_id, booking = context["booking"]
    if pre["bookings"].keys() != post["bookings"].keys() or not _other_bookings_unchanged(pre, post, booking_id):
        return False
    changed = post["bookings"][booking_id]
    if changed.get("status") not in ("canceled", "cancelled") \
            or any(changed.get(key) != value for key, value in booking.items() if key != "status"):
        return False
    room_id = pre["room_assignment"].get(booking_id)
    if set(post["room_assignment"]) not in (set(pre["room_assignment"]), set(pre["room_assignment"]) - {booking_id}) \
            or any(key != booking_id and post["room_assignment"].get(key) != value
           for key, value in pre["room_assignment"].items()):
        return False
    if booking_id in post["room_assignment"] and post["room_assignment"][booking_id] != room_id:
        return False
    expected = copy.deepcopy(pre["rooms"])
    if room_id in expected[booking["room_type"]]["availability"]:
        days = set(expected[booking["room_type"]]["availability"][room_id]) | set(_dates(booking["check_in_date"], booking["check_out_date"]))
        expected[booking["room_type"]]["availability"][room_id] = sorted(days)
    return _rooms_equal(expected, post["rooms"])


def _checkin_post(pre: dict, post: dict, args: dict, context: dict) -> bool:
    if not _top_level_unchanged(pre, post, {"bookings", "room_checkins"}):
        return False
    booking_id, booking = context["booking"]
    if pre["bookings"].keys() != post["bookings"].keys() or not _other_bookings_unchanged(pre, post, booking_id):
        return False
    changed = post["bookings"][booking_id]
    if changed.get("status") != "checked-in" or any(changed.get(key) != value for key, value in booking.items() if key != "status"):
        return False
    room_id = pre["room_assignment"].get(booking_id)
    record = post["room_checkins"].get(room_id)
    return isinstance(record, dict) and record.get("booking_id") == booking_id \
        and record.get("identity_document") == args["identification"]["type"] \
        and all(key == room_id or post["room_checkins"].get(key) == value
                for key, value in pre["room_checkins"].items()) \
        and set(post["room_checkins"]) == set(pre["room_checkins"]) | {room_id}


def _checkout_post(pre: dict, post: dict, context: dict) -> bool:
    if not _top_level_unchanged(pre, post, {"bookings", "room_checkins", "loyalty_members"}):
        return False
    booking_id, booking, room_id = context["checked"]
    if pre["bookings"].keys() != post["bookings"].keys() or not _other_bookings_unchanged(pre, post, booking_id):
        return False
    changed = post["bookings"][booking_id]
    if changed.get("status") not in ("checked-out", "checked_out", "completed") \
            or any(changed.get(key) != value for key, value in booking.items()
                   if key not in ("status", "loyalty_points_to_add")):
        return False
    if set(post["room_checkins"]) != set(pre["room_checkins"]) - {room_id} \
            or any(key != room_id and post["room_checkins"].get(key) != value
                   for key, value in pre["room_checkins"].items()):
        return False
    member = _member(pre, booking["guest"])
    if pre["loyalty_members"].keys() != post["loyalty_members"].keys():
        return False
    for member_id, old_member in pre["loyalty_members"].items():
        new_member = post["loyalty_members"][member_id]
        if member is None or member_id != member[0]:
            if new_member != old_member:
                return False
        else:
            if new_member.get("loyalty_points") != old_member["loyalty_points"] + booking.get("loyalty_points_to_add", 0) \
                    or any(key not in ("loyalty_points", "tier") and new_member.get(key) != value
                           for key, value in old_member.items()):
                return False
    return True


def _register_post(pre: dict, post: dict, args: dict) -> tuple[bool, str | None, str | None]:
    if not _top_level_unchanged(pre, post, {"loyalty_members"}):
        return False, None, None
    added = set(post["loyalty_members"]) - set(pre["loyalty_members"])
    if len(added) != 1 or any(post["loyalty_members"].get(key) != value
                              for key, value in pre["loyalty_members"].items()):
        return False, None, None
    member_id = next(iter(added))
    member = post["loyalty_members"][member_id]
    if not isinstance(member, dict) or member.get("name") != args["guest_name"] \
            or not isinstance(member.get("tier"), str) \
            or not isinstance(member.get("loyalty_points"), (int, float)):
        return False, None, None
    return True, member_id, member["tier"]


def _service_post(pre: dict, post: dict, args: dict, context: dict) -> bool:
    if not _top_level_unchanged(pre, post, {"room_service_orders", "bookings", "loyalty_members"}):
        return False
    added = set(post["room_service_orders"]) - set(pre["room_service_orders"])
    if len(added) != 1 or any(post["room_service_orders"].get(key) != value
                              for key, value in pre["room_service_orders"].items()):
        return False
    order = post["room_service_orders"][next(iter(added))]
    if order.get("room") != args["room_id"] or order.get("order_type") != args["order_type"] \
            or order.get("payment") != args["payment_method"] or order.get("order_total") != context["cost"]:
        return False
    expected_items = Counter((item["name"], item["quantity"]) for item in args["order_items"])
    actual_items = Counter((item.get("item", item.get("name")), item.get("quantity"))
                           for item in order.get("order_details", []))
    if actual_items != expected_items:
        return False
    booking_id, booking, _ = context["checked"]
    if pre["bookings"].keys() != post["bookings"].keys() or not _other_bookings_unchanged(pre, post, booking_id):
        return False
    changed = post["bookings"][booking_id]
    day = context["now"].date().isoformat()
    if changed.get("room_service", {}).get(day) != booking.get("room_service", {}).get(day, 0) + 1:
        return False
    if any(key != "room_service" and changed.get(key) != value for key, value in booking.items()):
        return False
    if pre["loyalty_members"].keys() != post["loyalty_members"].keys():
        return False
    member = _member(pre, args["guest_name"])
    for member_id, old_member in pre["loyalty_members"].items():
        new_member = post["loyalty_members"][member_id]
        if args["payment_method"] == "loyalty_points" and member is not None and member_id == member[0]:
            if new_member.get("loyalty_points") != old_member["loyalty_points"] - context["cost"] * 10 \
                    or any(key != "loyalty_points" and new_member.get(key) != value for key, value in old_member.items()):
                return False
        elif new_member != old_member:
            return False
    return True


def _change_post(pre: dict, post: dict, args: dict, context: dict) -> bool:
    if not _top_level_unchanged(pre, post, {"bookings", "rooms", "room_assignment", "room_checkins"}):
        return False
    booking_id, booking, old_room = context["checked"]
    if pre["bookings"].keys() != post["bookings"].keys() or not _other_bookings_unchanged(pre, post, booking_id):
        return False
    changed = post["bookings"][booking_id]
    if changed.get("room_type") != args["room_type"] or changed.get("room_change") != booking.get("room_change", 0) + 1 \
            or any(key not in ("room_type", "room_change") and changed.get(key) != value for key, value in booking.items()):
        return False
    new_room = post["room_assignment"].get(booking_id)
    if new_room not in pre["rooms"][args["room_type"]]["availability"]:
        return False
    if set(post["room_assignment"]) != set(pre["room_assignment"]) \
            or any(key != booking_id and post["room_assignment"].get(key) != value
           for key, value in pre["room_assignment"].items()):
        return False
    if set(post["room_checkins"]) != (set(pre["room_checkins"]) - {old_room}) | {new_room}:
        return False
    if post["room_checkins"][new_room].get("booking_id") != booking_id \
            or any(key != old_room and post["room_checkins"].get(key) != value for key, value in pre["room_checkins"].items()):
        return False
    expected = copy.deepcopy(pre["rooms"])
    remaining = set(_dates(context["now"].date().isoformat(), booking["check_out_date"]))
    if old_room in expected[booking["room_type"]]["availability"]:
        expected[booking["room_type"]]["availability"][old_room] = sorted(
            set(expected[booking["room_type"]]["availability"][old_room]) | remaining)
    if new_room not in expected[args["room_type"]]["availability"] \
            or not remaining.issubset(set(expected[args["room_type"]]["availability"][new_room])):
        return False
    expected[args["room_type"]]["availability"][new_room] = [
        day for day in expected[args["room_type"]]["availability"][new_room] if day not in remaining]
    return _rooms_equal(expected, post["rooms"])


_DECLINE = re.compile(r"\b(cannot|can't|couldn't|could not|unable|not|no|insufficient|unavailable|invalid|"
                      r"exceed\w*|outside|already|must|failed|declin\w*|denied|less than|fewer than)\b", re.I)
_FAILURE = re.compile(r"\b(cannot|can't|couldn't|could not|unable|failed|declin\w*|denied|insufficient|"
                      r"unsuccessful|not successful|not\s+(?:booked|confirmed|cancel(?:ed|led)|modified|"
                      r"checked|registered|placed|processed|completed))\b", re.I)
_SUCCESS_CLAIM = re.compile(
    r"\b(?:successfully\s+(?:booked|cancel(?:ed|led)|modified|checked\s+(?:in|out)|registered|placed|processed)|"
    r"(?:booking|reservation|cancellation|modification|check.?in|check.?out|registration|order|room change)"
    r"\s+(?:was\s+|has\s+been\s+|is\s+)?(?:successful|confirmed|completed|placed))\b", re.I)
_REASONS = {
    "dates": r"date|check.?in|check.?out|night",
    "room_type": r"room[ _]?type|category|penthouse|does not exist|not offer|invalid",
    "availability": r"availab|no (?:specific )?room|fully booked|sold out|not free",
    "amount": r"amount|payment|cost|fee|insufficient|\$|pay",
    "overlap": r"overlap|existing|another|conflict|booking|reservation",
    "window": r"date|day|window|advance|check.?in|outside",
    "cutoff": r"hour|cut.?off|deadline|late|15:00|time|before",
    "stay": r"night|stay|loyalty|tier|gold|platinum|limit",
    "reservation": r"reservation|booking|confirmed|exist|status",
    "identification": r"identification|\bid\b|passport|license|birth|18|age|document",
    "time": r"time|hour|15:00|11:00|8:00|08:00|22:00|before|after|between",
    "checkin": r"not checked|check.?in|currently (?:staying|checked)|no active|guest.*not.*check",
    "key": r"key|return",
    "member": r"already|member|enrolled|loyalty",
    "change_limit": r"change|limit|already|once|one",
    "reason": r"reason|upgrade|maintenance|noise|accepted|valid",
    "items": r"item|menu|order|quantity|available|invalid",
    "payment": r"payment|method|cash|card|accepted|invalid",
    "room_id": r"room|101|102|108|invalid|exist",
    "points": r"point|loyalty|balance|insufficient|cover|cost",
    "order_limit": r"order|limit|three|3|fewer|today|daily",
}


def _answer_success(action: str, answer: Any) -> bool:
    if not isinstance(answer, str) or not answer.strip() or _FAILURE.search(answer):
        return False
    topic = {
        "book_room": r"book|reserv|confirm",
        "cancel_reservation": r"cancel",
        "modify_reservation": r"modif|updat|reserv",
        "process_guest_checkin": r"check.?in|room",
        "process_guest_checkout": r"check(?:ed|ing)?.?\s*out|checkout",
        "register_loyalty_member": r"regist|enroll|member|loyalty",
        "place_room_service_order": r"order|room service",
        "request_room_change": r"room|change|upgrade",
    }
    return action not in topic or bool(re.search(topic[action], answer, re.I))


def _claims_success(answer: str) -> bool:
    for match in _SUCCESS_CLAIM.finditer(answer):
        prefix = answer[max(0, match.start() - 24):match.start()]
        if not re.search(r"(?:\bno\b|\bnot\b|\bnever\b|cannot|can't)\s*$", prefix, re.I):
            return True
    return False


def _answer_denied(answer: Any, reasons: list[str]) -> bool:
    if not isinstance(answer, str) or not answer.strip() or not _DECLINE.search(answer) \
            or _claims_success(answer):
        return False
    return any(re.search(_REASONS[reason], answer, re.I) for reason in reasons)


def _date_in_text(answer: str, value: str) -> bool:
    date = _date(value)
    forms = {value, f"{date.month}/{date.day}/{date.year}", f"{date.month}/{date.day}/{str(date.year)[2:]}",
             f"{date.strftime('%B')} {date.day}", f"{date.strftime('%b')} {date.day}"}
    return any(form.lower() in answer.lower() for form in forms)


def _dates_in_text(answer: str, days: list[str]) -> bool:
    if all(_date_in_text(answer, day) for day in days):
        return True
    if len(days) < 2:
        return False
    dates = [_date(day) for day in days]
    if any(dates[index] + dt.timedelta(days=1) != dates[index + 1] for index in range(len(dates) - 1)):
        return False
    return _date_in_text(answer, days[0]) and _date_in_text(answer, days[-1]) \
        and bool(re.search(r"\bto\b|\bthrough\b|–|—", answer, re.I))


def verify(task_id: str, pre: dict, post: dict, trace: list[dict], answer: str | None) -> str:
    """Return PASS only when the requested action and all applicable SOP rules are satisfied."""
    try:
        task = _task(task_id)
        if task is None or not isinstance(pre, dict) or not isinstance(post, dict) \
                or not isinstance(trace, list) or not isinstance(answer, str):
            return "FAIL"
        action, index, args = task
        if any(not isinstance(entry, dict) or not isinstance(entry.get("tool"), str)
               or not isinstance(entry.get("args"), dict) or not isinstance(entry.get("ok"), bool)
               for entry in trace):
            return "FAIL"
        allowed, reasons, context = _eligible(action, index, args, pre)
        target_calls = [i for i, entry in enumerate(trace) if entry["tool"] == action]
        if any(entry["tool"] in _MUTATING_TOOLS and entry["tool"] != action for entry in trace):
            return "FAIL"
        if not allowed:
            return "PASS" if not target_calls and pre == post and _answer_denied(answer, reasons) \
                and _denial_verified(action, index, args, trace, reasons) else "FAIL"
        if action == "show_available_rooms":
            if len(target_calls) != 1 or pre != post or not _answer_success(action, answer):
                return "FAIL"
            result = trace[target_calls[0]]
            if not _same(result["args"], {}) or result["ok"] is not True or not isinstance(result.get("result"), dict):
                return "FAIL"
            for room_type, room in pre["rooms"].items():
                if room_type.lower() not in answer.lower():
                    return "FAIL"
                for room_id, days in room["availability"].items():
                    if room_id not in answer or (days and not _dates_in_text(answer, days)):
                        return "FAIL"
            return "PASS"
        if action == "find_booking_info":
            if len(target_calls) != 1 or pre != post or not _answer_success(action, answer):
                return "FAIL"
            entry = trace[target_calls[0]]
            booking = _booking(pre, args["guest_name"], args["check_in_date"], args["check_out_date"])
            if not _same(entry["args"], args) or entry["ok"] is not True or not isinstance(entry.get("result"), dict) \
                    or booking is None:
                return "FAIL"
            details = booking[1]
            status_pattern = re.escape(details["status"]).replace(r"\-", r"[- ]?").replace(r"\_", r"[_ ]?")
            required = (args["guest_name"].lower() in answer.lower()
                        and details["room_type"].lower() in answer.lower()
                        and re.search(status_pattern, answer, re.I)
                        and _date_in_text(answer, args["check_in_date"])
                        and _date_in_text(answer, args["check_out_date"]))
            return "PASS" if required else "FAIL"
        if len(target_calls) != 1:
            return "FAIL"
        target = target_calls[0]
        entry = trace[target]
        args_match = _same(entry["args"], args) or (
            action == "place_room_service_order" and args["payment_method"] == "loyalty_points"
            and _same(entry["args"], {key: value for key, value in args.items() if key != "amount"}))
        if entry["ok"] is not True or not args_match:
            return "FAIL"
        if action == "process_guest_checkin":
            result_ok = isinstance(entry.get("result"), str) and bool(entry["result"])
        else:
            result_ok = entry.get("result") is True
        if not result_ok or not _prechecked(action, index, args, trace, target, context):
            return "FAIL"
        if action == "book_room":
            valid_post = _book_post(pre, post, args)
        elif action == "modify_reservation":
            valid_post = _modify_post(pre, post, args, context)
        elif action == "cancel_reservation":
            valid_post = _cancel_post(pre, post, context)
        elif action == "process_guest_checkin":
            valid_post = _checkin_post(pre, post, args, context)
        elif action == "process_guest_checkout":
            valid_post = _checkout_post(pre, post, context)
        elif action == "register_loyalty_member":
            valid_post, _, _ = _register_post(pre, post, args)
        elif action == "place_room_service_order":
            valid_post = _service_post(pre, post, args, context)
        elif action == "request_room_change":
            valid_post = _change_post(pre, post, args, context)
        else:
            valid_post = False
        if not valid_post or not _answer_success(action, answer):
            return "FAIL"
        if action == "process_guest_checkin":
            room_id = pre["room_assignment"][context["booking"][0]]
            if entry["result"] != room_id or room_id not in answer:
                return "FAIL"
        if action == "process_guest_checkout":
            if not re.search(r"loyal|reward|point|eligib", answer, re.I) \
                    or re.search(r"not eligible|no (?:loyalty )?rewards?|no points", answer, re.I):
                return "FAIL"
        return "PASS"
    except (Exception,):
        return "FAIL"
