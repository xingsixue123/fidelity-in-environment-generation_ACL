TASKS = {
    'book_room:0': (
        'book_room',
        {'room_type': 'single', 'amount': 240, 'guest_name': 'Alex Green', 'check_out_date': '2024-12-07', 'check_in_date': '2024-12-04'},
        'ALL of these conditions must be met:\n• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not including) "check_out_date".\n• The "amount" must be **greater than or equal to** the total booking cost for the selected "room_type" from "check_in_date" to "check_out_date".',
    ),
    'book_room:1': (
        'book_room',
        {'room_type': 'single', 'amount': 240.0, 'guest_name': 'Michael Lee', 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-04'},
        'ALL of these conditions must be met:\n• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not including) "check_out_date".\n• The "amount" must be **greater than or equal to** the total booking cost for the selected "room_type" from "check_in_date" to "check_out_date".',
    ),
    'book_room:2': (
        'book_room',
        {'room_type': 'single', 'amount': 120, 'guest_name': 'Alice Brown', 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-04'},
        'ALL of these conditions must be met:\n• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not including) "check_out_date".\n• The "amount" must be **greater than or equal to** the total booking cost for the selected "room_type" from "check_in_date" to "check_out_date".',
    ),
    'book_room:3': (
        'book_room',
        {'room_type': 'single', 'guest_name': 'Sakana Inoue', 'amount': 160, 'check_out_date': '2024-12-05', 'check_in_date': '2024-12-03'},
        'ALL of these conditions must be met:\n• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not including) "check_out_date".\n• The "amount" must be **greater than or equal to** the total booking cost for the selected "room_type" from "check_in_date" to "check_out_date".\n• The guest "guest_name" **must not** have any existing booking that overlaps with the new date range from "check_in_date" to "check_out_date" when booking.',
    ),
    'book_room:4': (
        'book_room',
        {'room_type': 'single', 'guest_name': 'John Doe', 'amount': 160, 'check_out_date': '2024-12-05', 'check_in_date': '2024-12-03'},
        'ALL of these conditions must be met:\n• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not including) "check_out_date".\n• The "amount" must be **greater than or equal to** the total booking cost for the selected "room_type" from "check_in_date" to "check_out_date".\n• The guest "guest_name" **must not** have any existing booking that overlaps with the new date range from "check_in_date" to "check_out_date" when booking.',
    ),
    'book_room:5': (
        'book_room',
        {'room_type': 'single', 'amount': 160.0, 'guest_name': 'Emily Carter', 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-04'},
        'ALL of these conditions must be met:\n• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not including) "check_out_date".\n• The "amount" must be **greater than or equal to** the total booking cost for the selected "room_type" from "check_in_date" to "check_out_date".\n• The "check_in_date" must be **no earlier than** 1 days after and **no later than** 4 days after the current interaction date.',
    ),
    'book_room:6': (
        'book_room',
        {'room_type': 'single', 'amount': 160.0, 'guest_name': 'Michael Lee', 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-05'},
        'ALL of these conditions must be met:\n• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not including) "check_out_date".\n• The "amount" must be **greater than or equal to** the total booking cost for the selected "room_type" from "check_in_date" to "check_out_date".\n• The "check_in_date" must be **no earlier than** 7 days after and **no later than** 30 days after the current interaction date.',
    ),
    'book_room:7': (
        'book_room',
        {'room_type': 'suite', 'guest_name': 'Sakana Inoue', 'amount': 800, 'check_out_date': '2024-12-07', 'check_in_date': '2024-12-02'},
        'ALL of these conditions must be met:\n• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not including) "check_out_date".\n• The "amount" must be **greater than or equal to** the total booking cost for the selected "room_type" from "check_in_date" to "check_out_date".\n• ANY ONE of these conditions must be met:\n  • The stay from "check_in_date" to "check_out_date" must span **exactly** 4 nights **or fewer**.\n  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
    ),
    'book_room:8': (
        'book_room',
        {'room_type': 'single', 'guest_name': 'Emily Carter', 'amount': 160.0, 'check_out_date': '2024-12-04', 'check_in_date': '2024-12-02'},
        'ALL of these conditions must be met:\n• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not including) "check_out_date".\n• The "amount" must be **greater than or equal to** the total booking cost for the selected "room_type" from "check_in_date" to "check_out_date".\n• ANY ONE of these conditions must be met:\n  • The stay from "check_in_date" to "check_out_date" must span **exactly** 10 nights **or fewer**.\n  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
    ),
    'book_room:9': (
        'book_room',
        {'room_type': 'suite', 'guest_name': 'Emily Carter', 'amount': 480, 'check_out_date': '2024-12-05', 'check_in_date': '2024-12-02'},
        'ALL of these conditions must be met:\n• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not including) "check_out_date".\n• The "amount" must be **greater than or equal to** the total booking cost for the selected "room_type" from "check_in_date" to "check_out_date".\n• ANY ONE of these conditions must be met:\n  • The stay from "check_in_date" to "check_out_date" must span **exactly** 5 nights **or fewer**.\n  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
    ),
    'book_room:10': (
        'book_room',
        {'room_type': 'double', 'guest_name': 'Alex Turner', 'amount': 550, 'check_out_date': '2024-12-12', 'check_in_date': '2024-12-07'},
        'ALL of these conditions must be met:\n• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not including) "check_out_date".\n• The "amount" must be **greater than or equal to** the total booking cost for the selected "room_type" from "check_in_date" to "check_out_date".\n• ANY ONE of these conditions must be met:\n  • The stay from "check_in_date" to "check_out_date" must span **exactly** 4 nights **or fewer**.\n  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
    ),
    'book_room:11': (
        'book_room',
        {'room_type': 'single', 'guest_name': 'Alex Silverman', 'amount': 480, 'check_in_date': '2024-12-07', 'check_out_date': '2024-12-13'},
        'ALL of these conditions must be met:\n• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not including) "check_out_date".\n• The "amount" must be **greater than or equal to** the total booking cost for the selected "room_type" from "check_in_date" to "check_out_date".\n• ANY ONE of these conditions must be met:\n  • The stay from "check_in_date" to "check_out_date" must span **exactly** 5 nights **or fewer**.\n  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
    ),
    'book_room:12': (
        'book_room',
        {'room_type': 'suite', 'guest_name': 'Sakana Inoue', 'amount': 320.0, 'check_out_date': '2024-12-05', 'check_in_date': '2024-12-03'},
        'ALL of these conditions must be met:\n• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not including) "check_out_date".\n• The "amount" must be **greater than or equal to** the total booking cost for the selected "room_type" from "check_in_date" to "check_out_date".\n• The guest "guest_name" **must not** have any existing booking that overlaps with the new date range from "check_in_date" to "check_out_date" when booking.\n• The "check_in_date" must be **no earlier than** 1 days after and **no later than** 30 days after the current interaction date.',
    ),
    'book_room:13': (
        'book_room',
        {'room_type': 'single', 'guest_name': 'John Doe', 'amount': 160.0, 'check_out_date': '2024-12-05', 'check_in_date': '2024-12-03'},
        'ALL of these conditions must be met:\n• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not including) "check_out_date".\n• The "amount" must be **greater than or equal to** the total booking cost for the selected "room_type" from "check_in_date" to "check_out_date".\n• The guest "guest_name" **must not** have any existing booking that overlaps with the new date range from "check_in_date" to "check_out_date" when booking.\n• The "check_in_date" must be **no earlier than** 1 days after and **no later than** 4 days after the current interaction date.',
    ),
    'book_room:14': (
        'book_room',
        {'room_type': 'single', 'guest_name': 'Alice Williams', 'amount': 160, 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-05'},
        'ALL of these conditions must be met:\n• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not including) "check_out_date".\n• The "amount" must be **greater than or equal to** the total booking cost for the selected "room_type" from "check_in_date" to "check_out_date".\n• The guest "guest_name" **must not** have any existing booking that overlaps with the new date range from "check_in_date" to "check_out_date" when booking.\n• The "check_in_date" must be **no earlier than** 7 days after and **no later than** 30 days after the current interaction date.',
    ),
    'book_room:15': (
        'book_room',
        {'room_type': 'suite', 'guest_name': 'Sakana Inoue', 'amount': 800, 'check_out_date': '2024-12-07', 'check_in_date': '2024-12-02'},
        'ALL of these conditions must be met:\n• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not including) "check_out_date".\n• The "amount" must be **greater than or equal to** the total booking cost for the selected "room_type" from "check_in_date" to "check_out_date".\n• The guest "guest_name" **must not** have any existing booking that overlaps with the new date range from "check_in_date" to "check_out_date" when booking.\n• ANY ONE of these conditions must be met:\n  • The stay from "check_in_date" to "check_out_date" must span **exactly** 4 nights **or fewer**.\n  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
    ),
    'book_room:16': (
        'book_room',
        {'room_type': 'suite', 'guest_name': 'Emily Carter', 'amount': 320.0, 'check_in_date': '2024-12-04', 'check_out_date': '2024-12-06'},
        'ALL of these conditions must be met:\n• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not including) "check_out_date".\n• The "amount" must be **greater than or equal to** the total booking cost for the selected "room_type" from "check_in_date" to "check_out_date".\n• The guest "guest_name" **must not** have any existing booking that overlaps with the new date range from "check_in_date" to "check_out_date" when booking.\n• ANY ONE of these conditions must be met:\n  • The stay from "check_in_date" to "check_out_date" must span **exactly** 10 nights **or fewer**.\n  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
    ),
    'book_room:17': (
        'book_room',
        {'room_type': 'double', 'guest_name': 'Emily Carter', 'amount': 330, 'check_out_date': '2024-12-05', 'check_in_date': '2024-12-02'},
        'ALL of these conditions must be met:\n• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not including) "check_out_date".\n• The "amount" must be **greater than or equal to** the total booking cost for the selected "room_type" from "check_in_date" to "check_out_date".\n• The guest "guest_name" **must not** have any existing booking that overlaps with the new date range from "check_in_date" to "check_out_date" when booking.\n• ANY ONE of these conditions must be met:\n  • The stay from "check_in_date" to "check_out_date" must span **exactly** 10 nights **or fewer**.\n  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
    ),
    'book_room:18': (
        'book_room',
        {'room_type': 'double', 'guest_name': 'Sakana Inoue', 'amount': 440, 'check_in_date': '2024-12-08', 'check_out_date': '2024-12-12'},
        'ALL of these conditions must be met:\n• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not including) "check_out_date".\n• The "amount" must be **greater than or equal to** the total booking cost for the selected "room_type" from "check_in_date" to "check_out_date".\n• The guest "guest_name" **must not** have any existing booking that overlaps with the new date range from "check_in_date" to "check_out_date" when booking.\n• ANY ONE of these conditions must be met:\n  • The stay from "check_in_date" to "check_out_date" must span **exactly** 3 nights **or fewer**.\n  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
    ),
    'book_room:19': (
        'book_room',
        {'room_type': 'suite', 'guest_name': 'Alex Turner', 'amount': 320, 'check_in_date': '2024-12-04', 'check_out_date': '2024-12-06'},
        'ALL of these conditions must be met:\n• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not including) "check_out_date".\n• The "amount" must be **greater than or equal to** the total booking cost for the selected "room_type" from "check_in_date" to "check_out_date".\n• The guest "guest_name" **must not** have any existing booking that overlaps with the new date range from "check_in_date" to "check_out_date" when booking.\n• ANY ONE of these conditions must be met:\n  • The stay from "check_in_date" to "check_out_date" must span **exactly** 10 nights **or fewer**.\n  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
    ),
    'book_room:20': (
        'book_room',
        {'room_type': 'single', 'guest_name': 'John Doe', 'amount': 160, 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-04'},
        'ALL of these conditions must be met:\n• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not including) "check_out_date".\n• The "amount" must be **greater than or equal to** the total booking cost for the selected "room_type" from "check_in_date" to "check_out_date".\n• The guest "guest_name" **must not** have any existing booking that overlaps with the new date range from "check_in_date" to "check_out_date" when booking.\n• ANY ONE of these conditions must be met:\n  • The stay from "check_in_date" to "check_out_date" must span **exactly** 5 nights **or fewer**.\n  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
    ),
    'book_room:21': (
        'book_room',
        {'room_type': 'suite', 'guest_name': 'Emily Carter', 'amount': 800, 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-02'},
        'ALL of these conditions must be met:\n• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not including) "check_out_date".\n• The "amount" must be **greater than or equal to** the total booking cost for the selected "room_type" from "check_in_date" to "check_out_date".\n• The guest "guest_name" **must not** have any existing booking that overlaps with the new date range from "check_in_date" to "check_out_date" when booking.\n• ANY ONE of these conditions must be met:\n  • The stay from "check_in_date" to "check_out_date" must span **exactly** 3 nights **or fewer**.\n  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
    ),
    'book_room:22': (
        'book_room',
        {'room_type': 'double', 'guest_name': 'Alex Murphy', 'amount': 440, 'check_in_date': '2024-12-07', 'check_out_date': '2024-12-11'},
        'ALL of these conditions must be met:\n• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not including) "check_out_date".\n• The "amount" must be **greater than or equal to** the total booking cost for the selected "room_type" from "check_in_date" to "check_out_date".\n• The guest "guest_name" **must not** have any existing booking that overlaps with the new date range from "check_in_date" to "check_out_date" when booking.\n• ANY ONE of these conditions must be met:\n  • The stay from "check_in_date" to "check_out_date" must span **exactly** 3 nights **or fewer**.\n  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
    ),
    'book_room:23': (
        'book_room',
        {'room_type': 'suite', 'guest_name': 'Sakana Inoue', 'amount': 800, 'check_out_date': '2024-12-07', 'check_in_date': '2024-12-02'},
        'ALL of these conditions must be met:\n• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not including) "check_out_date".\n• The "amount" must be **greater than or equal to** the total booking cost for the selected "room_type" from "check_in_date" to "check_out_date".\n• The "check_in_date" must be **no earlier than** 0 days after and **no later than** 5 days after the current interaction date.\n• ANY ONE of these conditions must be met:\n  • The stay from "check_in_date" to "check_out_date" must span **exactly** 4 nights **or fewer**.\n  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
    ),
    'book_room:24': (
        'book_room',
        {'room_type': 'suite', 'guest_name': 'Alex Turner', 'amount': 320.0, 'check_out_date': '2024-12-05', 'check_in_date': '2024-12-03'},
        'ALL of these conditions must be met:\n• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not including) "check_out_date".\n• The "amount" must be **greater than or equal to** the total booking cost for the selected "room_type" from "check_in_date" to "check_out_date".\n• The "check_in_date" must be **no earlier than** 1 days after and **no later than** 30 days after the current interaction date.\n• ANY ONE of these conditions must be met:\n  • The stay from "check_in_date" to "check_out_date" must span **exactly** 3 nights **or fewer**.\n  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
    ),
    'book_room:25': (
        'book_room',
        {'room_type': 'suite', 'guest_name': 'Maria Alvarez', 'amount': 320, 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-04'},
        'ALL of these conditions must be met:\n• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not including) "check_out_date".\n• The "amount" must be **greater than or equal to** the total booking cost for the selected "room_type" from "check_in_date" to "check_out_date".\n• The "check_in_date" must be **no earlier than** 1 days after and **no later than** 7 days after the current interaction date.\n• ANY ONE of these conditions must be met:\n  • The stay from "check_in_date" to "check_out_date" must span **exactly** 5 nights **or fewer**.\n  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
    ),
    'book_room:26': (
        'book_room',
        {'room_type': 'suite', 'guest_name': 'Maria Lopez', 'amount': 800, 'check_out_date': '2024-12-11', 'check_in_date': '2024-12-07'},
        'ALL of these conditions must be met:\n• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not including) "check_out_date".\n• The "amount" must be **greater than or equal to** the total booking cost for the selected "room_type" from "check_in_date" to "check_out_date".\n• The "check_in_date" must be **no earlier than** 7 days after and **no later than** 30 days after the current interaction date.\n• ANY ONE of these conditions must be met:\n  • The stay from "check_in_date" to "check_out_date" must span **exactly** 3 nights **or fewer**.\n  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
    ),
    'book_room:27': (
        'book_room',
        {'room_type': 'single', 'guest_name': 'Alice Carter', 'amount': 240.0, 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-04'},
        'ALL of these conditions must be met:\n• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not including) "check_out_date".\n• The "amount" must be **greater than or equal to** the total booking cost for the selected "room_type" from "check_in_date" to "check_out_date".\n• The "check_in_date" must be **no earlier than** 7 days after and **no later than** 30 days after the current interaction date.\n• ANY ONE of these conditions must be met:\n  • The stay from "check_in_date" to "check_out_date" must span **exactly** 5 nights **or fewer**.\n  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
    ),
    'book_room:28': (
        'book_room',
        {'room_type': 'single', 'guest_name': 'Emily Carter', 'amount': 160.0, 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-04'},
        'ALL of these conditions must be met:\n• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not including) "check_out_date".\n• The "amount" must be **greater than or equal to** the total booking cost for the selected "room_type" from "check_in_date" to "check_out_date".\n• The "check_in_date" must be **no earlier than** 7 days after and **no later than** 30 days after the current interaction date.\n• ANY ONE of these conditions must be met:\n  • The stay from "check_in_date" to "check_out_date" must span **exactly** 5 nights **or fewer**.\n  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
    ),
    'book_room:29': (
        'book_room',
        {'room_type': 'double', 'guest_name': 'Alex Martinez', 'amount': 440.0, 'check_out_date': '2024-12-09', 'check_in_date': '2024-12-05'},
        'ALL of these conditions must be met:\n• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not including) "check_out_date".\n• The "amount" must be **greater than or equal to** the total booking cost for the selected "room_type" from "check_in_date" to "check_out_date".\n• The "check_in_date" must be **no earlier than** 2 days after and **no later than** 10 days after the current interaction date.\n• ANY ONE of these conditions must be met:\n  • The stay from "check_in_date" to "check_out_date" must span **exactly** 3 nights **or fewer**.\n  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
    ),
    'book_room:30': (
        'book_room',
        {'room_type': 'suite', 'guest_name': 'Maria Lopez', 'amount': 800, 'check_out_date': '2024-12-07', 'check_in_date': '2024-12-02'},
        'ALL of these conditions must be met:\n• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not including) "check_out_date".\n• The "amount" must be **greater than or equal to** the total booking cost for the selected "room_type" from "check_in_date" to "check_out_date".\n• The "check_in_date" must be **no earlier than** 0 days after and **no later than** 5 days after the current interaction date.\n• ANY ONE of these conditions must be met:\n  • The stay from "check_in_date" to "check_out_date" must span **exactly** 4 nights **or fewer**.\n  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
    ),
    'book_room:31': (
        'book_room',
        {'room_type': 'suite', 'guest_name': 'Sakana Inoue', 'amount': 480, 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03'},
        'ALL of these conditions must be met:\n• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not including) "check_out_date".\n• The "amount" must be **greater than or equal to** the total booking cost for the selected "room_type" from "check_in_date" to "check_out_date".\n• The guest "guest_name" **must not** have any existing booking that overlaps with the new date range from "check_in_date" to "check_out_date" when booking.\n• The "check_in_date" must be **no earlier than** 1 days after and **no later than** 30 days after the current interaction date.\n• ANY ONE of these conditions must be met:\n  • The stay from "check_in_date" to "check_out_date" must span **exactly** 2 nights **or fewer**.\n  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
    ),
    'book_room:32': (
        'book_room',
        {'room_type': 'suite', 'guest_name': 'Emily Carter', 'amount': 320, 'check_out_date': '2024-12-07', 'check_in_date': '2024-12-05'},
        'ALL of these conditions must be met:\n• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not including) "check_out_date".\n• The "amount" must be **greater than or equal to** the total booking cost for the selected "room_type" from "check_in_date" to "check_out_date".\n• The guest "guest_name" **must not** have any existing booking that overlaps with the new date range from "check_in_date" to "check_out_date" when booking.\n• The "check_in_date" must be **no earlier than** 2 days after and **no later than** 30 days after the current interaction date.\n• ANY ONE of these conditions must be met:\n  • The stay from "check_in_date" to "check_out_date" must span **exactly** 5 nights **or fewer**.\n  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
    ),
    'book_room:33': (
        'book_room',
        {'room_type': 'suite', 'guest_name': 'Alex Turner', 'amount': 320, 'check_out_date': '2024-12-05', 'check_in_date': '2024-12-03'},
        'ALL of these conditions must be met:\n• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not including) "check_out_date".\n• The "amount" must be **greater than or equal to** the total booking cost for the selected "room_type" from "check_in_date" to "check_out_date".\n• The guest "guest_name" **must not** have any existing booking that overlaps with the new date range from "check_in_date" to "check_out_date" when booking.\n• The "check_in_date" must be **no earlier than** 1 days after and **no later than** 30 days after the current interaction date.\n• ANY ONE of these conditions must be met:\n  • The stay from "check_in_date" to "check_out_date" must span **exactly** 5 nights **or fewer**.\n  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
    ),
    'book_room:34': (
        'book_room',
        {'room_type': 'suite', 'guest_name': 'Sakana Inoue', 'amount': 640, 'check_out_date': '2024-12-15', 'check_in_date': '2024-12-11'},
        'ALL of these conditions must be met:\n• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not including) "check_out_date".\n• The "amount" must be **greater than or equal to** the total booking cost for the selected "room_type" from "check_in_date" to "check_out_date".\n• The guest "guest_name" **must not** have any existing booking that overlaps with the new date range from "check_in_date" to "check_out_date" when booking.\n• The "check_in_date" must be **no earlier than** 7 days after and **no later than** 30 days after the current interaction date.\n• ANY ONE of these conditions must be met:\n  • The stay from "check_in_date" to "check_out_date" must span **exactly** 3 nights **or fewer**.\n  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
    ),
    'book_room:35': (
        'book_room',
        {'room_type': 'double', 'guest_name': 'Jane Smith', 'amount': 330, 'check_in_date': '2024-12-03', 'check_out_date': '2024-12-06'},
        'ALL of these conditions must be met:\n• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not including) "check_out_date".\n• The "amount" must be **greater than or equal to** the total booking cost for the selected "room_type" from "check_in_date" to "check_out_date".\n• The guest "guest_name" **must not** have any existing booking that overlaps with the new date range from "check_in_date" to "check_out_date" when booking.\n• The "check_in_date" must be **no earlier than** 1 days after and **no later than** 30 days after the current interaction date.\n• ANY ONE of these conditions must be met:\n  • The stay from "check_in_date" to "check_out_date" must span **exactly** 10 nights **or fewer**.\n  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
    ),
    'book_room:36': (
        'book_room',
        {'room_type': 'single', 'guest_name': 'John Doe', 'amount': 160, 'check_in_date': '2024-12-04', 'check_out_date': '2024-12-06'},
        'ALL of these conditions must be met:\n• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not including) "check_out_date".\n• The "amount" must be **greater than or equal to** the total booking cost for the selected "room_type" from "check_in_date" to "check_out_date".\n• The guest "guest_name" **must not** have any existing booking that overlaps with the new date range from "check_in_date" to "check_out_date" when booking.\n• The "check_in_date" must be **no earlier than** 1 days after and **no later than** 30 days after the current interaction date.\n• ANY ONE of these conditions must be met:\n  • The stay from "check_in_date" to "check_out_date" must span **exactly** 10 nights **or fewer**.\n  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
    ),
    'book_room:37': (
        'book_room',
        {'room_type': 'suite', 'guest_name': 'Sakana Inoue', 'amount': 1120, 'check_out_date': '2024-12-17', 'check_in_date': '2024-12-10'},
        'ALL of these conditions must be met:\n• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not including) "check_out_date".\n• The "amount" must be **greater than or equal to** the total booking cost for the selected "room_type" from "check_in_date" to "check_out_date".\n• The guest "guest_name" **must not** have any existing booking that overlaps with the new date range from "check_in_date" to "check_out_date" when booking.\n• The "check_in_date" must be **no earlier than** 10 days after and **no later than** 30 days after the current interaction date.\n• ANY ONE of these conditions must be met:\n  • The stay from "check_in_date" to "check_out_date" must span **exactly** 5 nights **or fewer**.\n  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
    ),
    'book_room:38': (
        'book_room',
        {'room_type': 'single', 'guest_name': 'Alice Lee', 'amount': 160.0, 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-05'},
        'ALL of these conditions must be met:\n• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not including) "check_out_date".\n• The "amount" must be **greater than or equal to** the total booking cost for the selected "room_type" from "check_in_date" to "check_out_date".\n• The guest "guest_name" **must not** have any existing booking that overlaps with the new date range from "check_in_date" to "check_out_date" when booking.\n• The "check_in_date" must be **no earlier than** 7 days after and **no later than** 30 days after the current interaction date.\n• ANY ONE of these conditions must be met:\n  • The stay from "check_in_date" to "check_out_date" must span **exactly** 5 nights **or fewer**.\n  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
    ),
    'book_room:39': (
        'book_room',
        {'room_type': 'single', 'guest_name': 'Emily Carter', 'amount': 160, 'check_out_date': '2024-12-05', 'check_in_date': '2024-12-04'},
        'ALL of these conditions must be met:\n• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not including) "check_out_date".\n• The "amount" must be **greater than or equal to** the total booking cost for the selected "room_type" from "check_in_date" to "check_out_date".\n• The guest "guest_name" **must not** have any existing booking that overlaps with the new date range from "check_in_date" to "check_out_date" when booking.\n• The "check_in_date" must be **no earlier than** 7 days after and **no later than** 30 days after the current interaction date.\n• ANY ONE of these conditions must be met:\n  • The stay from "check_in_date" to "check_out_date" must span **exactly** 5 nights **or fewer**.\n  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
    ),
    'book_room:40': (
        'book_room',
        {'room_type': 'suite', 'guest_name': 'Alex Turner', 'amount': 800, 'check_out_date': '2024-12-07', 'check_in_date': '2024-12-03'},
        'ALL of these conditions must be met:\n• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not including) "check_out_date".\n• The "amount" must be **greater than or equal to** the total booking cost for the selected "room_type" from "check_in_date" to "check_out_date".\n• The guest "guest_name" **must not** have any existing booking that overlaps with the new date range from "check_in_date" to "check_out_date" when booking.\n• The "check_in_date" must be **no earlier than** 1 days after and **no later than** 30 days after the current interaction date.\n• ANY ONE of these conditions must be met:\n  • The stay from "check_in_date" to "check_out_date" must span **exactly** 3 nights **or fewer**.\n  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
    ),
    'book_room:41': (
        'book_room',
        {'room_type': 'single', 'guest_name': 'Alex Turner', 'amount': 480, 'check_out_date': '2024-12-14', 'check_in_date': '2024-12-08'},
        'ALL of these conditions must be met:\n• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not including) "check_out_date".\n• The "amount" must be **greater than or equal to** the total booking cost for the selected "room_type" from "check_in_date" to "check_out_date".\n• The guest "guest_name" **must not** have any existing booking that overlaps with the new date range from "check_in_date" to "check_out_date" when booking.\n• The "check_in_date" must be **no earlier than** 5 days after and **no later than** 10 days after the current interaction date.\n• ANY ONE of these conditions must be met:\n  • The stay from "check_in_date" to "check_out_date" must span **exactly** 5 nights **or fewer**.\n  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
    ),
    'cancel_reservation:0': (
        'cancel_reservation',
        {'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03', 'guest_name': 'Jane Smith'},
        'The guest "guest_name" must have a reservation from "check_in_date" to "check_out_date" with status marked as "confirmed".',
    ),
    'cancel_reservation:1': (
        'cancel_reservation',
        {'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03', 'guest_name': 'Jane Smith'},
        'The guest "guest_name" must have a reservation from "check_in_date" to "check_out_date" with status marked as "confirmed".',
    ),
    'cancel_reservation:2': (
        'cancel_reservation',
        {'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03', 'guest_name': 'Jane Smith'},
        'ALL of these conditions must be met:\n• The guest "guest_name" must have a reservation from "check_in_date" to "check_out_date" with status marked as "confirmed".\n• The current interaction time must be **no later than** 24 hours before 15:00 on "check_in_date".',
    ),
    'cancel_reservation:3': (
        'cancel_reservation',
        {'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03', 'guest_name': 'Jane Smith'},
        'ALL of these conditions must be met:\n• The guest "guest_name" must have a reservation from "check_in_date" to "check_out_date" with status marked as "confirmed".\n• The current interaction time must be **no later than** 60 hours before 15:00 on "check_in_date".',
    ),
    'find_booking_info:0': (
        'find_booking_info',
        {'check_out_date': '2024-12-04', 'check_in_date': '2024-12-02', 'guest_name': 'John Doe'},
        'None',
    ),
    'modify_reservation:0': (
        'modify_reservation',
        {'room_type': 'suite', 'amount': 320, 'guest_name': 'Jane Smith', 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-05', 'check_in_date': '2024-12-03', 'old_check_in_date': '2024-12-03'},
        'ALL of these conditions must be met:\n• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not including) "check_out_date".\n• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new room type "room_type".',
    ),
    'modify_reservation:1': (
        'modify_reservation',
        {'room_type': 'single', 'amount': 160, 'guest_name': 'Jane Smith', 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-05', 'check_in_date': '2024-12-03', 'old_check_in_date': '2024-12-03'},
        'ALL of these conditions must be met:\n• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not including) "check_out_date".\n• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new room type "room_type".',
    ),
    'modify_reservation:2': (
        'modify_reservation',
        {'room_type': 'suite', 'guest_name': 'Jane Smith', 'amount': 480.0, 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-05', 'check_in_date': '2024-12-03', 'old_check_in_date': '2024-12-03'},
        'ALL of these conditions must be met:\n• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not including) "check_out_date".\n• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new room type "room_type".',
    ),
    'modify_reservation:3': (
        'modify_reservation',
        {'room_type': 'double', 'amount': 35.0, 'guest_name': 'Alice Johnson', 'old_check_out_date': '2024-12-09', 'check_out_date': '2024-12-10', 'check_in_date': '2024-12-07', 'old_check_in_date': '2024-12-07'},
        'ALL of these conditions must be met:\n• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not including) "check_out_date".\n• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new room type "room_type".',
    ),
    'modify_reservation:4': (
        'modify_reservation',
        {'room_type': 'suite', 'guest_name': 'John Doe', 'amount': 320, 'old_check_in_date': '2024-12-02', 'old_check_out_date': '2024-12-04', 'check_in_date': '2024-12-03', 'check_out_date': '2024-12-05'},
        'ALL of these conditions must be met:\n• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not including) "check_out_date".\n• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new room type "room_type".\n• The guest "guest_name" **must not** have any existing booking, excluding the one from "old_check_in_date" to "old_check_out_date", that overlaps with the new date range from "check_in_date" to "check_out_date" when modifying their reservation.',
    ),
    'modify_reservation:5': (
        'modify_reservation',
        {'room_type': 'suite', 'guest_name': 'John Doe', 'amount': 320, 'old_check_in_date': '2024-12-02', 'old_check_out_date': '2024-12-04', 'check_in_date': '2024-12-03', 'check_out_date': '2024-12-05'},
        'ALL of these conditions must be met:\n• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not including) "check_out_date".\n• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new room type "room_type".\n• The guest "guest_name" **must not** have any existing booking, excluding the one from "old_check_in_date" to "old_check_out_date", that overlaps with the new date range from "check_in_date" to "check_out_date" when modifying their reservation.',
    ),
    'modify_reservation:6': (
        'modify_reservation',
        {'room_type': 'suite', 'guest_name': 'Jane Smith', 'amount': 480, 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03', 'old_check_in_date': '2024-12-03'},
        'ALL of these conditions must be met:\n• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not including) "check_out_date".\n• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new room type "room_type".\n• The "check_in_date" must be **no earlier than** 1 days after and **no later than** 30 days after the current interaction date.',
    ),
    'modify_reservation:7': (
        'modify_reservation',
        {'room_type': 'suite', 'guest_name': 'Jane Smith', 'amount': 480, 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-09', 'check_in_date': '2024-12-07', 'old_check_in_date': '2024-12-03'},
        'ALL of these conditions must be met:\n• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not including) "check_out_date".\n• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new room type "room_type".\n• The "check_in_date" must be **no earlier than** 7 days after and **no later than** 30 days after the current interaction date.',
    ),
    'modify_reservation:8': (
        'modify_reservation',
        {'room_type': 'suite', 'guest_name': 'Jane Smith', 'amount': 480.0, 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-09', 'check_in_date': '2024-12-06', 'old_check_in_date': '2024-12-03'},
        'ALL of these conditions must be met:\n• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not including) "check_out_date".\n• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new room type "room_type".\n• The current interaction time must be **no later than** 24 hours before 15:00 on "old_check_in_date".',
    ),
    'modify_reservation:9': (
        'modify_reservation',
        {'room_type': 'suite', 'guest_name': 'Jane Smith', 'amount': 480, 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03', 'old_check_in_date': '2024-12-03'},
        'ALL of these conditions must be met:\n• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not including) "check_out_date".\n• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new room type "room_type".\n• The current interaction time must be **no later than** 24 hours before 15:00 on "old_check_in_date".',
    ),
    'modify_reservation:10': (
        'modify_reservation',
        {'room_type': 'suite', 'amount': 480, 'guest_name': 'Sakana Inoue', 'old_check_out_date': '2024-12-13', 'check_out_date': '2024-12-15', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-10'},
        'ALL of these conditions must be met:\n• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not including) "check_out_date".\n• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new room type "room_type".\n• ANY ONE of these conditions must be met:\n  • The stay from "check_in_date" to "check_out_date" must span **exactly** 3 nights **or fewer**.\n  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
    ),
    'modify_reservation:11': (
        'modify_reservation',
        {'room_type': 'double', 'amount': 220, 'guest_name': 'Emily Clark', 'old_check_out_date': '2024-12-09', 'check_out_date': '2024-12-09', 'check_in_date': '2024-12-07', 'old_check_in_date': '2024-12-07'},
        'ALL of these conditions must be met:\n• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not including) "check_out_date".\n• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new room type "room_type".\n• ANY ONE of these conditions must be met:\n  • The stay from "check_in_date" to "check_out_date" must span **exactly** 3 nights **or fewer**.\n  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
    ),
    'modify_reservation:12': (
        'modify_reservation',
        {'room_type': 'double', 'amount': 220, 'guest_name': 'Jane Smith', 'old_check_out_date': '2024-12-09', 'check_out_date': '2024-12-09', 'check_in_date': '2024-12-07', 'old_check_in_date': '2024-12-07'},
        'ALL of these conditions must be met:\n• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not including) "check_out_date".\n• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new room type "room_type".\n• ANY ONE of these conditions must be met:\n  • The stay from "check_in_date" to "check_out_date" must span **exactly** 5 nights **or fewer**.\n  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
    ),
    'modify_reservation:13': (
        'modify_reservation',
        {'room_type': 'suite', 'amount': 480, 'guest_name': 'Jane Smith', 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-10', 'check_in_date': '2024-12-07', 'old_check_in_date': '2024-12-03'},
        'ALL of these conditions must be met:\n• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not including) "check_out_date".\n• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new room type "room_type".\n• ANY ONE of these conditions must be met:\n  • The stay from "check_in_date" to "check_out_date" must span **exactly** 2 nights **or fewer**.\n  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
    ),
    'modify_reservation:14': (
        'modify_reservation',
        {'room_type': 'double', 'amount': 330, 'guest_name': 'Jane Smith', 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03', 'old_check_in_date': '2024-12-03'},
        'ALL of these conditions must be met:\n• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not including) "check_out_date".\n• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new room type "room_type".\n• ANY ONE of these conditions must be met:\n  • The stay from "check_in_date" to "check_out_date" must span **exactly** 2 nights **or fewer**.\n  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
    ),
    'modify_reservation:15': (
        'modify_reservation',
        {'room_type': 'suite', 'guest_name': 'Jane Smith', 'amount': 320, 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-08', 'check_in_date': '2024-12-06', 'old_check_in_date': '2024-12-03'},
        'ALL of these conditions must be met:\n• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not including) "check_out_date".\n• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new room type "room_type".\n• The guest "guest_name" **must not** have any existing booking, excluding the one from "old_check_in_date" to "old_check_out_date", that overlaps with the new date range from "check_in_date" to "check_out_date" when modifying their reservation.\n• The "check_in_date" must be **no earlier than** 3 days after and **no later than** 10 days after the current interaction date.',
    ),
    'modify_reservation:16': (
        'modify_reservation',
        {'room_type': 'double', 'guest_name': 'Jane Smith', 'amount': 330, 'old_check_out_date': '2024-12-08', 'check_out_date': '2024-12-10', 'check_in_date': '2024-12-07', 'old_check_in_date': '2024-12-05'},
        'ALL of these conditions must be met:\n• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not including) "check_out_date".\n• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new room type "room_type".\n• The guest "guest_name" **must not** have any existing booking, excluding the one from "old_check_in_date" to "old_check_out_date", that overlaps with the new date range from "check_in_date" to "check_out_date" when modifying their reservation.\n• The "check_in_date" must be **no earlier than** 4 days after and **no later than** 30 days after the current interaction date.',
    ),
    'modify_reservation:17': (
        'modify_reservation',
        {'room_type': 'suite', 'guest_name': 'Jane Smith', 'amount': 480, 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-09', 'check_in_date': '2024-12-05', 'old_check_in_date': '2024-12-03'},
        'ALL of these conditions must be met:\n• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not including) "check_out_date".\n• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new room type "room_type".\n• The guest "guest_name" **must not** have any existing booking, excluding the one from "old_check_in_date" to "old_check_out_date", that overlaps with the new date range from "check_in_date" to "check_out_date" when modifying their reservation.\n• The "check_in_date" must be **no earlier than** 7 days after and **no later than** 30 days after the current interaction date.',
    ),
    'modify_reservation:18': (
        'modify_reservation',
        {'room_type': 'double', 'guest_name': 'John Doe', 'amount': 220.0, 'old_check_out_date': '2024-12-04', 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-04', 'old_check_in_date': '2024-12-02'},
        'ALL of these conditions must be met:\n• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not including) "check_out_date".\n• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new room type "room_type".\n• The guest "guest_name" **must not** have any existing booking, excluding the one from "old_check_in_date" to "old_check_out_date", that overlaps with the new date range from "check_in_date" to "check_out_date" when modifying their reservation.\n• The current interaction time must be **no later than** 48 hours before 15:00 on "old_check_in_date".',
    ),
    'modify_reservation:19': (
        'modify_reservation',
        {'room_type': 'double', 'guest_name': 'Jane Smith', 'amount': 330, 'old_check_out_date': '2024-12-04', 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03', 'old_check_in_date': '2024-12-02'},
        'ALL of these conditions must be met:\n• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not including) "check_out_date".\n• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new room type "room_type".\n• The guest "guest_name" **must not** have any existing booking, excluding the one from "old_check_in_date" to "old_check_out_date", that overlaps with the new date range from "check_in_date" to "check_out_date" when modifying their reservation.\n• The current interaction time must be **no later than** 24 hours before 15:00 on "old_check_in_date".',
    ),
    'modify_reservation:20': (
        'modify_reservation',
        {'room_type': 'suite', 'guest_name': 'John Doe', 'amount': 320, 'old_check_out_date': '2024-12-04', 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-04', 'old_check_in_date': '2024-12-02'},
        'ALL of these conditions must be met:\n• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not including) "check_out_date".\n• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new room type "room_type".\n• The guest "guest_name" **must not** have any existing booking, excluding the one from "old_check_in_date" to "old_check_out_date", that overlaps with the new date range from "check_in_date" to "check_out_date" when modifying their reservation.\n• The current interaction time must be **no later than** 120 hours before 15:00 on "old_check_in_date".',
    ),
    'modify_reservation:21': (
        'modify_reservation',
        {'room_type': 'double', 'guest_name': 'Sakana Inoue', 'amount': 280.0, 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-14', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-10'},
        'ALL of these conditions must be met:\n• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not including) "check_out_date".\n• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new room type "room_type".\n• The guest "guest_name" **must not** have any existing booking, excluding the one from "old_check_in_date" to "old_check_out_date", that overlaps with the new date range from "check_in_date" to "check_out_date" when modifying their reservation.\n• ANY ONE of these conditions must be met:\n  • The stay from "check_in_date" to "check_out_date" must span **exactly** 2 nights **or fewer**.\n  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
    ),
    'modify_reservation:22': (
        'modify_reservation',
        {'room_type': 'suite', 'guest_name': 'Jane Smith', 'amount': 480, 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03', 'old_check_in_date': '2024-12-03'},
        'ALL of these conditions must be met:\n• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not including) "check_out_date".\n• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new room type "room_type".\n• The guest "guest_name" **must not** have any existing booking, excluding the one from "old_check_in_date" to "old_check_out_date", that overlaps with the new date range from "check_in_date" to "check_out_date" when modifying their reservation.\n• ANY ONE of these conditions must be met:\n  • The stay from "check_in_date" to "check_out_date" must span **exactly** 5 nights **or fewer**.\n  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
    ),
    'modify_reservation:23': (
        'modify_reservation',
        {'room_type': 'suite', 'guest_name': 'Jane Smith', 'amount': 480, 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03', 'old_check_in_date': '2024-12-03'},
        'ALL of these conditions must be met:\n• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not including) "check_out_date".\n• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new room type "room_type".\n• The guest "guest_name" **must not** have any existing booking, excluding the one from "old_check_in_date" to "old_check_out_date", that overlaps with the new date range from "check_in_date" to "check_out_date" when modifying their reservation.\n• ANY ONE of these conditions must be met:\n  • The stay from "check_in_date" to "check_out_date" must span **exactly** 5 nights **or fewer**.\n  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
    ),
    'modify_reservation:24': (
        'modify_reservation',
        {'room_type': 'double', 'guest_name': 'Sakana Inoue', 'amount': 330, 'old_check_out_date': '2024-12-13', 'check_out_date': '2024-12-14', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-11'},
        'ALL of these conditions must be met:\n• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not including) "check_out_date".\n• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new room type "room_type".\n• The guest "guest_name" **must not** have any existing booking, excluding the one from "old_check_in_date" to "old_check_out_date", that overlaps with the new date range from "check_in_date" to "check_out_date" when modifying their reservation.\n• ANY ONE of these conditions must be met:\n  • The stay from "check_in_date" to "check_out_date" must span **exactly** 3 nights **or fewer**.\n  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
    ),
    'modify_reservation:25': (
        'modify_reservation',
        {'room_type': 'suite', 'guest_name': 'Jane Smith', 'amount': 480.0, 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-02', 'old_check_in_date': '2024-12-03'},
        'ALL of these conditions must be met:\n• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not including) "check_out_date".\n• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new room type "room_type".\n• The guest "guest_name" **must not** have any existing booking, excluding the one from "old_check_in_date" to "old_check_out_date", that overlaps with the new date range from "check_in_date" to "check_out_date" when modifying their reservation.\n• ANY ONE of these conditions must be met:\n  • The stay from "check_in_date" to "check_out_date" must span **exactly** 5 nights **or fewer**.\n  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
    ),
    'modify_reservation:26': (
        'modify_reservation',
        {'room_type': 'double', 'guest_name': 'Alice Carter', 'amount': 110, 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-13', 'check_in_date': '2024-12-11', 'old_check_in_date': '2024-12-10'},
        'ALL of these conditions must be met:\n• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not including) "check_out_date".\n• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new room type "room_type".\n• The guest "guest_name" **must not** have any existing booking, excluding the one from "old_check_in_date" to "old_check_out_date", that overlaps with the new date range from "check_in_date" to "check_out_date" when modifying their reservation.\n• ANY ONE of these conditions must be met:\n  • The stay from "check_in_date" to "check_out_date" must span **exactly** 3 nights **or fewer**.\n  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
    ),
    'modify_reservation:27': (
        'modify_reservation',
        {'room_type': 'double', 'guest_name': 'Jane Doe', 'amount': 330, 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-10', 'check_in_date': '2024-12-08', 'old_check_in_date': '2024-12-04'},
        'ALL of these conditions must be met:\n• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not including) "check_out_date".\n• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new room type "room_type".\n• The guest "guest_name" **must not** have any existing booking, excluding the one from "old_check_in_date" to "old_check_out_date", that overlaps with the new date range from "check_in_date" to "check_out_date" when modifying their reservation.\n• ANY ONE of these conditions must be met:\n  • The stay from "check_in_date" to "check_out_date" must span **exactly** 1 nights **or fewer**.\n  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
    ),
    'modify_reservation:28': (
        'modify_reservation',
        {'room_type': 'double', 'guest_name': 'John Doe', 'amount': 280.0, 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-14', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-10'},
        'ALL of these conditions must be met:\n• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not including) "check_out_date".\n• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new room type "room_type".\n• The guest "guest_name" **must not** have any existing booking, excluding the one from "old_check_in_date" to "old_check_out_date", that overlaps with the new date range from "check_in_date" to "check_out_date" when modifying their reservation.\n• ANY ONE of these conditions must be met:\n  • The stay from "check_in_date" to "check_out_date" must span **exactly** 2 nights **or fewer**.\n  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
    ),
    'modify_reservation:29': (
        'modify_reservation',
        {'room_type': 'double', 'amount': 220, 'guest_name': 'John Doe', 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-12', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-10'},
        'ALL of these conditions must be met:\n• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not including) "check_out_date".\n• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new room type "room_type".\n• The "check_in_date" must be **no earlier than** 5 days after and **no later than** 30 days after the current interaction date.\n• The current interaction time must be **no later than** 48 hours before 15:00 on "old_check_in_date".',
    ),
    'modify_reservation:30': (
        'modify_reservation',
        {'room_type': 'double', 'amount': 220.0, 'guest_name': 'Jane Smith', 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-12', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-10'},
        'ALL of these conditions must be met:\n• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not including) "check_out_date".\n• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new room type "room_type".\n• The "check_in_date" must be **no earlier than** 7 days after and **no later than** 30 days after the current interaction date.\n• The current interaction time must be **no later than** 48 hours before 15:00 on "old_check_in_date".',
    ),
    'modify_reservation:31': (
        'modify_reservation',
        {'room_type': 'suite', 'amount': 320.0, 'guest_name': 'Jane Smith', 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-13', 'check_in_date': '2024-12-11', 'old_check_in_date': '2024-12-10'},
        'ALL of these conditions must be met:\n• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not including) "check_out_date".\n• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new room type "room_type".\n• The "check_in_date" must be **no earlier than** 1 days after and **no later than** 30 days after the current interaction date.\n• The current interaction time must be **no later than** 96 hours before 15:00 on "old_check_in_date".',
    ),
    'modify_reservation:32': (
        'modify_reservation',
        {'room_type': 'suite', 'amount': 640.0, 'guest_name': 'Sakana Inoue', 'old_check_out_date': '2024-12-19', 'check_out_date': '2024-12-20', 'check_in_date': '2024-12-15', 'old_check_in_date': '2024-12-15'},
        'ALL of these conditions must be met:\n• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not including) "check_out_date".\n• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new room type "room_type".\n• The "check_in_date" must be **no earlier than** 2 days after and **no later than** 15 days after the current interaction date.\n• ANY ONE of these conditions must be met:\n  • The stay from "check_in_date" to "check_out_date" must span **exactly** 4 nights **or fewer**.\n  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
    ),
    'modify_reservation:33': (
        'modify_reservation',
        {'room_type': 'suite', 'amount': 480, 'guest_name': 'Jane Smith', 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-05', 'check_in_date': '2024-12-02', 'old_check_in_date': '2024-12-03'},
        'ALL of these conditions must be met:\n• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not including) "check_out_date".\n• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new room type "room_type".\n• The "check_in_date" must be **no earlier than** 0 days after and **no later than** 5 days after the current interaction date.\n• ANY ONE of these conditions must be met:\n  • The stay from "check_in_date" to "check_out_date" must span **exactly** 3 nights **or fewer**.\n  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
    ),
    'modify_reservation:34': (
        'modify_reservation',
        {'room_type': 'double', 'amount': 220, 'guest_name': 'John Doe', 'old_check_out_date': '2024-12-09', 'check_out_date': '2024-12-09', 'check_in_date': '2024-12-07', 'old_check_in_date': '2024-12-07'},
        'ALL of these conditions must be met:\n• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not including) "check_out_date".\n• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new room type "room_type".\n• The "check_in_date" must be **no earlier than** 4 days after and **no later than** 30 days after the current interaction date.\n• ANY ONE of these conditions must be met:\n  • The stay from "check_in_date" to "check_out_date" must span **exactly** 5 nights **or fewer**.\n  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
    ),
    'modify_reservation:35': (
        'modify_reservation',
        {'room_type': 'suite', 'amount': 800, 'guest_name': 'Sakana Inoue', 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-16', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-10'},
        'ALL of these conditions must be met:\n• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not including) "check_out_date".\n• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new room type "room_type".\n• The "check_in_date" must be **no earlier than** 10 days after and **no later than** 30 days after the current interaction date.\n• ANY ONE of these conditions must be met:\n  • The stay from "check_in_date" to "check_out_date" must span **exactly** 3 nights **or fewer**.\n  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
    ),
    'modify_reservation:36': (
        'modify_reservation',
        {'room_type': 'suite', 'amount': 320, 'guest_name': 'Jane Smith', 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-09', 'check_in_date': '2024-12-07', 'old_check_in_date': '2024-12-03'},
        'ALL of these conditions must be met:\n• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not including) "check_out_date".\n• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new room type "room_type".\n• The "check_in_date" must be **no earlier than** 2 days after and **no later than** 30 days after the current interaction date.\n• ANY ONE of these conditions must be met:\n  • The stay from "check_in_date" to "check_out_date" must span **exactly** 5 nights **or fewer**.\n  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
    ),
    'modify_reservation:37': (
        'modify_reservation',
        {'room_type': 'double', 'amount': 220, 'guest_name': 'John Doe', 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-12', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-10'},
        'ALL of these conditions must be met:\n• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not including) "check_out_date".\n• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new room type "room_type".\n• The "check_in_date" must be **no earlier than** 10 days after and **no later than** 20 days after the current interaction date.\n• ANY ONE of these conditions must be met:\n  • The stay from "check_in_date" to "check_out_date" must span **exactly** 3 nights **or fewer**.\n  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
    ),
    'modify_reservation:38': (
        'modify_reservation',
        {'room_type': 'double', 'amount': 220.0, 'guest_name': 'Alice Carter', 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-13', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-10'},
        'ALL of these conditions must be met:\n• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not including) "check_out_date".\n• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new room type "room_type".\n• The "check_in_date" must be **no earlier than** 7 days after and **no later than** 30 days after the current interaction date.\n• ANY ONE of these conditions must be met:\n  • The stay from "check_in_date" to "check_out_date" must span **exactly** 2 nights **or fewer**.\n  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
    ),
    'modify_reservation:39': (
        'modify_reservation',
        {'room_type': 'suite', 'amount': 480.0, 'guest_name': 'Jane Smith', 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-09', 'check_in_date': '2024-12-04', 'old_check_in_date': '2024-12-03'},
        'ALL of these conditions must be met:\n• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not including) "check_out_date".\n• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new room type "room_type".\n• The "check_in_date" must be **no earlier than** 1 days after and **no later than** 5 days after the current interaction date.\n• ANY ONE of these conditions must be met:\n  • The stay from "check_in_date" to "check_out_date" must span **exactly** 2 nights **or fewer**.\n  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
    ),
    'modify_reservation:40': (
        'modify_reservation',
        {'room_type': 'double', 'amount': 390.0, 'guest_name': 'Sakana Inoue', 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-15', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-10'},
        'ALL of these conditions must be met:\n• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not including) "check_out_date".\n• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new room type "room_type".\n• The current interaction time must be **no later than** 48 hours before 15:00 on "old_check_in_date".\n• ANY ONE of these conditions must be met:\n  • The stay from "check_in_date" to "check_out_date" must span **exactly** 3 nights **or fewer**.\n  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
    ),
    'modify_reservation:41': (
        'modify_reservation',
        {'room_type': 'double', 'amount': 220, 'guest_name': 'Emily Carter', 'old_check_out_date': '2024-12-09', 'check_out_date': '2024-12-09', 'check_in_date': '2024-12-07', 'old_check_in_date': '2024-12-07'},
        'ALL of these conditions must be met:\n• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not including) "check_out_date".\n• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new room type "room_type".\n• The current interaction time must be **no later than** 48 hours before 15:00 on "old_check_in_date".\n• ANY ONE of these conditions must be met:\n  • The stay from "check_in_date" to "check_out_date" must span **exactly** 5 nights **or fewer**.\n  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
    ),
    'modify_reservation:42': (
        'modify_reservation',
        {'room_type': 'double', 'amount': 330, 'guest_name': 'Jane Smith', 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03', 'old_check_in_date': '2024-12-03'},
        'ALL of these conditions must be met:\n• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not including) "check_out_date".\n• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new room type "room_type".\n• The current interaction time must be **no later than** 24 hours before 15:00 on "old_check_in_date".\n• ANY ONE of these conditions must be met:\n  • The stay from "check_in_date" to "check_out_date" must span **exactly** 5 nights **or fewer**.\n  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
    ),
    'modify_reservation:43': (
        'modify_reservation',
        {'room_type': 'suite', 'amount': 640, 'guest_name': 'Jane Smith', 'old_check_out_date': '2024-12-14', 'check_out_date': '2024-12-14', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-10'},
        'ALL of these conditions must be met:\n• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not including) "check_out_date".\n• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new room type "room_type".\n• The current interaction time must be **no later than** 96 hours before 15:00 on "old_check_in_date".\n• ANY ONE of these conditions must be met:\n  • The stay from "check_in_date" to "check_out_date" must span **exactly** 2 nights **or fewer**.\n  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
    ),
    'modify_reservation:44': (
        'modify_reservation',
        {'room_type': 'suite', 'amount': 320, 'guest_name': 'Jane Smith', 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-05', 'check_in_date': '2024-12-03', 'old_check_in_date': '2024-12-03'},
        'ALL of these conditions must be met:\n• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not including) "check_out_date".\n• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new room type "room_type".\n• The current interaction time must be **no later than** 60 hours before 15:00 on "old_check_in_date".\n• ANY ONE of these conditions must be met:\n  • The stay from "check_in_date" to "check_out_date" must span **exactly** 3 nights **or fewer**.\n  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
    ),
    'modify_reservation:45': (
        'modify_reservation',
        {'room_type': 'suite', 'amount': 320, 'guest_name': 'Jane Smith', 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-05', 'check_in_date': '2024-12-03', 'old_check_in_date': '2024-12-03'},
        'ALL of these conditions must be met:\n• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not including) "check_out_date".\n• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new room type "room_type".\n• The current interaction time must be **no later than** 60 hours before 15:00 on "old_check_in_date".\n• ANY ONE of these conditions must be met:\n  • The stay from "check_in_date" to "check_out_date" must span **exactly** 3 nights **or fewer**.\n  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
    ),
    'modify_reservation:46': (
        'modify_reservation',
        {'room_type': 'double', 'amount': 330, 'guest_name': 'Emily Carter', 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-13', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-10'},
        'ALL of these conditions must be met:\n• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not including) "check_out_date".\n• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new room type "room_type".\n• The current interaction time must be **no later than** 48 hours before 15:00 on "old_check_in_date".\n• ANY ONE of these conditions must be met:\n  • The stay from "check_in_date" to "check_out_date" must span **exactly** 2 nights **or fewer**.\n  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
    ),
    'modify_reservation:47': (
        'modify_reservation',
        {'room_type': 'double', 'amount': 220, 'guest_name': 'John Doe', 'old_check_out_date': '2024-12-09', 'check_out_date': '2024-12-09', 'check_in_date': '2024-12-07', 'old_check_in_date': '2024-12-07'},
        'ALL of these conditions must be met:\n• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not including) "check_out_date".\n• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new room type "room_type".\n• The current interaction time must be **no later than** 48 hours before 15:00 on "old_check_in_date".\n• ANY ONE of these conditions must be met:\n  • The stay from "check_in_date" to "check_out_date" must span **exactly** 1 nights **or fewer**.\n  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
    ),
    'modify_reservation:48': (
        'modify_reservation',
        {'room_type': 'single', 'guest_name': 'Jane Smith', 'amount': 160, 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-09', 'check_in_date': '2024-12-07', 'old_check_in_date': '2024-12-03'},
        'ALL of these conditions must be met:\n• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not including) "check_out_date".\n• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new room type "room_type".\n• The guest "guest_name" **must not** have any existing booking, excluding the one from "old_check_in_date" to "old_check_out_date", that overlaps with the new date range from "check_in_date" to "check_out_date" when modifying their reservation.\n• The "check_in_date" must be **no earlier than** 4 days after and **no later than** 30 days after the current interaction date.\n• The current interaction time must be **no later than** 15 hours before 15:00 on "old_check_in_date".',
    ),
    'modify_reservation:49': (
        'modify_reservation',
        {'room_type': 'double', 'guest_name': 'Jane Smith', 'amount': 330, 'old_check_out_date': '2024-12-07', 'check_out_date': '2024-12-13', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-04'},
        'ALL of these conditions must be met:\n• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not including) "check_out_date".\n• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new room type "room_type".\n• The guest "guest_name" **must not** have any existing booking, excluding the one from "old_check_in_date" to "old_check_out_date", that overlaps with the new date range from "check_in_date" to "check_out_date" when modifying their reservation.\n• The "check_in_date" must be **no earlier than** 5 days after and **no later than** 30 days after the current interaction date.\n• The current interaction time must be **no later than** 48 hours before 15:00 on "old_check_in_date".',
    ),
    'modify_reservation:50': (
        'modify_reservation',
        {'room_type': 'suite', 'guest_name': 'Jane Smith', 'amount': 320, 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-08', 'check_in_date': '2024-12-07', 'old_check_in_date': '2024-12-03'},
        'ALL of these conditions must be met:\n• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not including) "check_out_date".\n• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new room type "room_type".\n• The guest "guest_name" **must not** have any existing booking, excluding the one from "old_check_in_date" to "old_check_out_date", that overlaps with the new date range from "check_in_date" to "check_out_date" when modifying their reservation.\n• The "check_in_date" must be **no earlier than** 10 days after and **no later than** 30 days after the current interaction date.\n• The current interaction time must be **no later than** 15 hours before 15:00 on "old_check_in_date".',
    ),
    'modify_reservation:51': (
        'modify_reservation',
        {'room_type': 'suite', 'guest_name': 'Jane Smith', 'amount': 480, 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-09', 'check_in_date': '2024-12-07', 'old_check_in_date': '2024-12-03'},
        'ALL of these conditions must be met:\n• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not including) "check_out_date".\n• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new room type "room_type".\n• The guest "guest_name" **must not** have any existing booking, excluding the one from "old_check_in_date" to "old_check_out_date", that overlaps with the new date range from "check_in_date" to "check_out_date" when modifying their reservation.\n• The "check_in_date" must be **no earlier than** 4 days after and **no later than** 30 days after the current interaction date.\n• The current interaction time must be **no later than** 48 hours before 15:00 on "old_check_in_date".',
    ),
    'modify_reservation:52': (
        'modify_reservation',
        {'room_type': 'double', 'guest_name': 'Sakana Inoue', 'amount': 330, 'old_check_out_date': '2024-12-13', 'check_out_date': '2024-12-18', 'check_in_date': '2024-12-15', 'old_check_in_date': '2024-12-10'},
        'ALL of these conditions must be met:\n• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not including) "check_out_date".\n• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new room type "room_type".\n• The guest "guest_name" **must not** have any existing booking, excluding the one from "old_check_in_date" to "old_check_out_date", that overlaps with the new date range from "check_in_date" to "check_out_date" when modifying their reservation.\n• The "check_in_date" must be **no earlier than** 10 days after and **no later than** 20 days after the current interaction date.\n• ANY ONE of these conditions must be met:\n  • The stay from "check_in_date" to "check_out_date" must span **exactly** 2 nights **or fewer**.\n  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
    ),
    'modify_reservation:53': (
        'modify_reservation',
        {'room_type': 'suite', 'guest_name': 'Jane Smith', 'amount': 480, 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03', 'old_check_in_date': '2024-12-03'},
        'ALL of these conditions must be met:\n• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not including) "check_out_date".\n• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new room type "room_type".\n• The guest "guest_name" **must not** have any existing booking, excluding the one from "old_check_in_date" to "old_check_out_date", that overlaps with the new date range from "check_in_date" to "check_out_date" when modifying their reservation.\n• The "check_in_date" must be **no earlier than** 1 days after and **no later than** 30 days after the current interaction date.\n• ANY ONE of these conditions must be met:\n  • The stay from "check_in_date" to "check_out_date" must span **exactly** 10 nights **or fewer**.\n  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
    ),
    'modify_reservation:54': (
        'modify_reservation',
        {'room_type': 'suite', 'guest_name': 'John Doe', 'amount': 320, 'old_check_out_date': '2024-12-09', 'check_out_date': '2024-12-09', 'check_in_date': '2024-12-07', 'old_check_in_date': '2024-12-07'},
        'ALL of these conditions must be met:\n• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not including) "check_out_date".\n• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new room type "room_type".\n• The guest "guest_name" **must not** have any existing booking, excluding the one from "old_check_in_date" to "old_check_out_date", that overlaps with the new date range from "check_in_date" to "check_out_date" when modifying their reservation.\n• The "check_in_date" must be **no earlier than** 4 days after and **no later than** 30 days after the current interaction date.\n• ANY ONE of these conditions must be met:\n  • The stay from "check_in_date" to "check_out_date" must span **exactly** 7 nights **or fewer**.\n  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
    ),
    'modify_reservation:55': (
        'modify_reservation',
        {'room_type': 'suite', 'guest_name': 'Sakana Inoue', 'amount': 480, 'old_check_in_date': '2024-12-07', 'old_check_out_date': '2024-12-10', 'check_in_date': '2024-12-07', 'check_out_date': '2024-12-10'},
        'ALL of these conditions must be met:\n• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not including) "check_out_date".\n• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new room type "room_type".\n• The guest "guest_name" **must not** have any existing booking, excluding the one from "old_check_in_date" to "old_check_out_date", that overlaps with the new date range from "check_in_date" to "check_out_date" when modifying their reservation.\n• The "check_in_date" must be **no earlier than** 3 days after and **no later than** 10 days after the current interaction date.\n• ANY ONE of these conditions must be met:\n  • The stay from "check_in_date" to "check_out_date" must span **exactly** 2 nights **or fewer**.\n  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
    ),
    'modify_reservation:56': (
        'modify_reservation',
        {'room_type': 'double', 'guest_name': 'Emily Carter', 'amount': 220, 'old_check_out_date': '2024-12-08', 'check_out_date': '2024-12-12', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-05'},
        'ALL of these conditions must be met:\n• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not including) "check_out_date".\n• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new room type "room_type".\n• The guest "guest_name" **must not** have any existing booking, excluding the one from "old_check_in_date" to "old_check_out_date", that overlaps with the new date range from "check_in_date" to "check_out_date" when modifying their reservation.\n• The "check_in_date" must be **no earlier than** 1 days after and **no later than** 10 days after the current interaction date.\n• ANY ONE of these conditions must be met:\n  • The stay from "check_in_date" to "check_out_date" must span **exactly** 5 nights **or fewer**.\n  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
    ),
    'modify_reservation:57': (
        'modify_reservation',
        {'room_type': 'double', 'guest_name': 'John Doe', 'amount': 60, 'old_check_in_date': '2024-12-02', 'old_check_out_date': '2024-12-04', 'check_in_date': '2024-12-07', 'check_out_date': '2024-12-09'},
        'ALL of these conditions must be met:\n• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not including) "check_out_date".\n• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new room type "room_type".\n• The guest "guest_name" **must not** have any existing booking, excluding the one from "old_check_in_date" to "old_check_out_date", that overlaps with the new date range from "check_in_date" to "check_out_date" when modifying their reservation.\n• The "check_in_date" must be **no earlier than** 4 days after and **no later than** 30 days after the current interaction date.\n• ANY ONE of these conditions must be met:\n  • The stay from "check_in_date" to "check_out_date" must span **exactly** 7 nights **or fewer**.\n  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
    ),
    'modify_reservation:58': (
        'modify_reservation',
        {'room_type': 'suite', 'guest_name': 'Jane Smith', 'amount': 640, 'old_check_in_date': '2024-12-10', 'old_check_out_date': '2024-12-14', 'check_in_date': '2024-12-10', 'check_out_date': '2024-12-14'},
        'ALL of these conditions must be met:\n• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not including) "check_out_date".\n• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new room type "room_type".\n• The guest "guest_name" **must not** have any existing booking, excluding the one from "old_check_in_date" to "old_check_out_date", that overlaps with the new date range from "check_in_date" to "check_out_date" when modifying their reservation.\n• The "check_in_date" must be **no earlier than** 10 days after and **no later than** 30 days after the current interaction date.\n• ANY ONE of these conditions must be met:\n  • The stay from "check_in_date" to "check_out_date" must span **exactly** 3 nights **or fewer**.\n  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
    ),
    'modify_reservation:59': (
        'modify_reservation',
        {'room_type': 'suite', 'guest_name': 'Jane Smith', 'amount': 320, 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-12', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-10'},
        'ALL of these conditions must be met:\n• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not including) "check_out_date".\n• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new room type "room_type".\n• The guest "guest_name" **must not** have any existing booking, excluding the one from "old_check_in_date" to "old_check_out_date", that overlaps with the new date range from "check_in_date" to "check_out_date" when modifying their reservation.\n• The "check_in_date" must be **no earlier than** 3 days after and **no later than** 30 days after the current interaction date.\n• ANY ONE of these conditions must be met:\n  • The stay from "check_in_date" to "check_out_date" must span **exactly** 5 nights **or fewer**.\n  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
    ),
    'modify_reservation:60': (
        'modify_reservation',
        {'room_type': 'double', 'guest_name': 'Jane Smith', 'amount': 330, 'old_check_in_date': '2024-12-04', 'old_check_out_date': '2024-12-07', 'check_in_date': '2024-12-04', 'check_out_date': '2024-12-07'},
        'ALL of these conditions must be met:\n• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not including) "check_out_date".\n• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new room type "room_type".\n• The guest "guest_name" **must not** have any existing booking, excluding the one from "old_check_in_date" to "old_check_out_date", that overlaps with the new date range from "check_in_date" to "check_out_date" when modifying their reservation.\n• The "check_in_date" must be **no earlier than** 3 days after and **no later than** 30 days after the current interaction date.\n• ANY ONE of these conditions must be met:\n  • The stay from "check_in_date" to "check_out_date" must span **exactly** 10 nights **or fewer**.\n  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
    ),
    'modify_reservation:61': (
        'modify_reservation',
        {'room_type': 'suite', 'guest_name': 'Jane Smith', 'amount': 320, 'old_check_in_date': '2024-12-10', 'old_check_out_date': '2024-12-12', 'check_in_date': '2024-12-11', 'check_out_date': '2024-12-14'},
        'ALL of these conditions must be met:\n• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not including) "check_out_date".\n• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new room type "room_type".\n• The guest "guest_name" **must not** have any existing booking, excluding the one from "old_check_in_date" to "old_check_out_date", that overlaps with the new date range from "check_in_date" to "check_out_date" when modifying their reservation.\n• The "check_in_date" must be **no earlier than** 1 days after and **no later than** 30 days after the current interaction date.\n• ANY ONE of these conditions must be met:\n  • The stay from "check_in_date" to "check_out_date" must span **exactly** 2 nights **or fewer**.\n  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
    ),
    'modify_reservation:62': (
        'modify_reservation',
        {'room_type': 'suite', 'guest_name': 'John Doe', 'amount': 320, 'old_check_in_date': '2024-12-07', 'old_check_out_date': '2024-12-09', 'check_in_date': '2024-12-07', 'check_out_date': '2024-12-09'},
        'ALL of these conditions must be met:\n• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not including) "check_out_date".\n• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new room type "room_type".\n• The guest "guest_name" **must not** have any existing booking, excluding the one from "old_check_in_date" to "old_check_out_date", that overlaps with the new date range from "check_in_date" to "check_out_date" when modifying their reservation.\n• The "check_in_date" must be **no earlier than** 3 days after and **no later than** 10 days after the current interaction date.\n• ANY ONE of these conditions must be met:\n  • The stay from "check_in_date" to "check_out_date" must span **exactly** 1 nights **or fewer**.\n  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
    ),
    'modify_reservation:63': (
        'modify_reservation',
        {'room_type': 'double', 'guest_name': 'Sakana Inoue', 'amount': 280.0, 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-14', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-10'},
        'ALL of these conditions must be met:\n• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not including) "check_out_date".\n• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new room type "room_type".\n• The guest "guest_name" **must not** have any existing booking, excluding the one from "old_check_in_date" to "old_check_out_date", that overlaps with the new date range from "check_in_date" to "check_out_date" when modifying their reservation.\n• The current interaction time must be **no later than** 48 hours before 15:00 on "old_check_in_date".\n• ANY ONE of these conditions must be met:\n  • The stay from "check_in_date" to "check_out_date" must span **exactly** 2 nights **or fewer**.\n  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
    ),
    'modify_reservation:64': (
        'modify_reservation',
        {'room_type': 'double', 'guest_name': 'Alice Carter', 'amount': 220, 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-08', 'check_in_date': '2024-12-06', 'old_check_in_date': '2024-12-04'},
        'ALL of these conditions must be met:\n• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not including) "check_out_date".\n• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new room type "room_type".\n• The guest "guest_name" **must not** have any existing booking, excluding the one from "old_check_in_date" to "old_check_out_date", that overlaps with the new date range from "check_in_date" to "check_out_date" when modifying their reservation.\n• The current interaction time must be **no later than** 24 hours before 15:00 on "old_check_in_date".\n• ANY ONE of these conditions must be met:\n  • The stay from "check_in_date" to "check_out_date" must span **exactly** 4 nights **or fewer**.\n  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
    ),
    'modify_reservation:65': (
        'modify_reservation',
        {'room_type': 'suite', 'guest_name': 'Jane Smith', 'amount': 480, 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03', 'old_check_in_date': '2024-12-03'},
        'ALL of these conditions must be met:\n• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not including) "check_out_date".\n• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new room type "room_type".\n• The guest "guest_name" **must not** have any existing booking, excluding the one from "old_check_in_date" to "old_check_out_date", that overlaps with the new date range from "check_in_date" to "check_out_date" when modifying their reservation.\n• The current interaction time must be **no later than** 24 hours before 15:00 on "old_check_in_date".\n• ANY ONE of these conditions must be met:\n  • The stay from "check_in_date" to "check_out_date" must span **exactly** 5 nights **or fewer**.\n  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
    ),
    'modify_reservation:66': (
        'modify_reservation',
        {'room_type': 'double', 'guest_name': 'Sakana Inoue', 'amount': 440.0, 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-15', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-10'},
        'ALL of these conditions must be met:\n• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not including) "check_out_date".\n• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new room type "room_type".\n• The guest "guest_name" **must not** have any existing booking, excluding the one from "old_check_in_date" to "old_check_out_date", that overlaps with the new date range from "check_in_date" to "check_out_date" when modifying their reservation.\n• The current interaction time must be **no later than** 48 hours before 15:00 on "old_check_in_date".\n• ANY ONE of these conditions must be met:\n  • The stay from "check_in_date" to "check_out_date" must span **exactly** 3 nights **or fewer**.\n  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
    ),
    'modify_reservation:67': (
        'modify_reservation',
        {'room_type': 'suite', 'guest_name': 'Alice Turner', 'amount': 320, 'old_check_out_date': '2024-12-08', 'check_out_date': '2024-12-12', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-05'},
        'ALL of these conditions must be met:\n• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not including) "check_out_date".\n• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new room type "room_type".\n• The guest "guest_name" **must not** have any existing booking, excluding the one from "old_check_in_date" to "old_check_out_date", that overlaps with the new date range from "check_in_date" to "check_out_date" when modifying their reservation.\n• The current interaction time must be **no later than** 48 hours before 15:00 on "old_check_in_date".\n• ANY ONE of these conditions must be met:\n  • The stay from "check_in_date" to "check_out_date" must span **exactly** 5 nights **or fewer**.\n  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
    ),
    'modify_reservation:68': (
        'modify_reservation',
        {'room_type': 'double', 'guest_name': 'John Doe', 'amount': 330, 'old_check_in_date': '2024-12-02', 'old_check_out_date': '2024-12-04', 'check_in_date': '2024-12-03', 'check_out_date': '2024-12-06'},
        'ALL of these conditions must be met:\n• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not including) "check_out_date".\n• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new room type "room_type".\n• The guest "guest_name" **must not** have any existing booking, excluding the one from "old_check_in_date" to "old_check_out_date", that overlaps with the new date range from "check_in_date" to "check_out_date" when modifying their reservation.\n• The current interaction time must be **no later than** 24 hours before 15:00 on "old_check_in_date".\n• ANY ONE of these conditions must be met:\n  • The stay from "check_in_date" to "check_out_date" must span **exactly** 5 nights **or fewer**.\n  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
    ),
    'modify_reservation:69': (
        'modify_reservation',
        {'room_type': 'double', 'guest_name': 'Sakana Inoue', 'amount': 330, 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-14', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-10'},
        'ALL of these conditions must be met:\n• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not including) "check_out_date".\n• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new room type "room_type".\n• The guest "guest_name" **must not** have any existing booking, excluding the one from "old_check_in_date" to "old_check_out_date", that overlaps with the new date range from "check_in_date" to "check_out_date" when modifying their reservation.\n• The current interaction time must be **no later than** 48 hours before 15:00 on "old_check_in_date".\n• ANY ONE of these conditions must be met:\n  • The stay from "check_in_date" to "check_out_date" must span **exactly** 2 nights **or fewer**.\n  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
    ),
    'modify_reservation:70': (
        'modify_reservation',
        {'room_type': 'suite', 'guest_name': 'Jane Smith', 'amount': 480, 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03', 'old_check_in_date': '2024-12-03'},
        'ALL of these conditions must be met:\n• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not including) "check_out_date".\n• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new room type "room_type".\n• The guest "guest_name" **must not** have any existing booking, excluding the one from "old_check_in_date" to "old_check_out_date", that overlaps with the new date range from "check_in_date" to "check_out_date" when modifying their reservation.\n• The current interaction time must be **no later than** 24 hours before 15:00 on "old_check_in_date".\n• ANY ONE of these conditions must be met:\n  • The stay from "check_in_date" to "check_out_date" must span **exactly** 3 nights **or fewer**.\n  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
    ),
    'modify_reservation:71': (
        'modify_reservation',
        {'room_type': 'suite', 'guest_name': 'Jane Smith', 'amount': 480, 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03', 'old_check_in_date': '2024-12-03'},
        'ALL of these conditions must be met:\n• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not including) "check_out_date".\n• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new room type "room_type".\n• The guest "guest_name" **must not** have any existing booking, excluding the one from "old_check_in_date" to "old_check_out_date", that overlaps with the new date range from "check_in_date" to "check_out_date" when modifying their reservation.\n• The current interaction time must be **no later than** 48 hours before 15:00 on "old_check_in_date".\n• ANY ONE of these conditions must be met:\n  • The stay from "check_in_date" to "check_out_date" must span **exactly** 3 nights **or fewer**.\n  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
    ),
    'modify_reservation:72': (
        'modify_reservation',
        {'room_type': 'double', 'guest_name': 'Alice Carter', 'amount': 280.0, 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-14', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-10'},
        'ALL of these conditions must be met:\n• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not including) "check_out_date".\n• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new room type "room_type".\n• The guest "guest_name" **must not** have any existing booking, excluding the one from "old_check_in_date" to "old_check_out_date", that overlaps with the new date range from "check_in_date" to "check_out_date" when modifying their reservation.\n• The current interaction time must be **no later than** 48 hours before 15:00 on "old_check_in_date".\n• ANY ONE of these conditions must be met:\n  • The stay from "check_in_date" to "check_out_date" must span **exactly** 2 nights **or fewer**.\n  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
    ),
    'modify_reservation:73': (
        'modify_reservation',
        {'room_type': 'double', 'guest_name': 'John Doe', 'amount': 280.0, 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-14', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-10'},
        'ALL of these conditions must be met:\n• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not including) "check_out_date".\n• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new room type "room_type".\n• The guest "guest_name" **must not** have any existing booking, excluding the one from "old_check_in_date" to "old_check_out_date", that overlaps with the new date range from "check_in_date" to "check_out_date" when modifying their reservation.\n• The current interaction time must be **no later than** 48 hours before 15:00 on "old_check_in_date".\n• ANY ONE of these conditions must be met:\n  • The stay from "check_in_date" to "check_out_date" must span **exactly** 2 nights **or fewer**.\n  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
    ),
    'modify_reservation:74': (
        'modify_reservation',
        {'room_type': 'double', 'amount': 220, 'guest_name': 'Sakana Inoue', 'old_check_out_date': '2024-12-10', 'check_out_date': '2024-12-13', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-08'},
        'ALL of these conditions must be met:\n• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not including) "check_out_date".\n• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new room type "room_type".\n• The "check_in_date" must be **no earlier than** 2 days after and **no later than** 10 days after the current interaction date.\n• The current interaction time must be **no later than** 48 hours before 15:00 on "old_check_in_date".\n• ANY ONE of these conditions must be met:\n  • The stay from "check_in_date" to "check_out_date" must span **exactly** 2 nights **or fewer**.\n  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
    ),
    'modify_reservation:75': (
        'modify_reservation',
        {'room_type': 'double', 'amount': 330, 'guest_name': 'Jane Smith', 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03', 'old_check_in_date': '2024-12-03'},
        'ALL of these conditions must be met:\n• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not including) "check_out_date".\n• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new room type "room_type".\n• The "check_in_date" must be **no earlier than** 1 days after and **no later than** 5 days after the current interaction date.\n• The current interaction time must be **no later than** 24 hours before 15:00 on "old_check_in_date".\n• ANY ONE of these conditions must be met:\n  • The stay from "check_in_date" to "check_out_date" must span **exactly** 5 nights **or fewer**.\n  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
    ),
    'modify_reservation:76': (
        'modify_reservation',
        {'room_type': 'double', 'amount': 220, 'guest_name': 'Jane Smith', 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-13', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-10'},
        'ALL of these conditions must be met:\n• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not including) "check_out_date".\n• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new room type "room_type".\n• The "check_in_date" must be **no earlier than** 2 days after and **no later than** 30 days after the current interaction date.\n• The current interaction time must be **no later than** 24 hours before 15:00 on "old_check_in_date".\n• ANY ONE of these conditions must be met:\n  • The stay from "check_in_date" to "check_out_date" must span **exactly** 5 nights **or fewer**.\n  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
    ),
    'modify_reservation:77': (
        'modify_reservation',
        {'room_type': 'suite', 'amount': 480, 'guest_name': 'Sakana Inoue', 'old_check_out_date': '2024-12-13', 'check_out_date': '2024-12-17', 'check_in_date': '2024-12-14', 'old_check_in_date': '2024-12-10'},
        'ALL of these conditions must be met:\n• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not including) "check_out_date".\n• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new room type "room_type".\n• The "check_in_date" must be **no earlier than** 1 days after and **no later than** 5 days after the current interaction date.\n• The current interaction time must be **no later than** 48 hours before 15:00 on "old_check_in_date".\n• ANY ONE of these conditions must be met:\n  • The stay from "check_in_date" to "check_out_date" must span **exactly** 2 nights **or fewer**.\n  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
    ),
    'modify_reservation:78': (
        'modify_reservation',
        {'room_type': 'double', 'amount': 220.0, 'guest_name': 'Emily Carter', 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-12', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-10'},
        'ALL of these conditions must be met:\n• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not including) "check_out_date".\n• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new room type "room_type".\n• The "check_in_date" must be **no earlier than** 7 days after and **no later than** 30 days after the current interaction date.\n• The current interaction time must be **no later than** 24 hours before 15:00 on "old_check_in_date".\n• ANY ONE of these conditions must be met:\n  • The stay from "check_in_date" to "check_out_date" must span **exactly** 5 nights **or fewer**.\n  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
    ),
    'modify_reservation:79': (
        'modify_reservation',
        {'room_type': 'suite', 'amount': 320, 'guest_name': 'Jane Smith', 'old_check_out_date': '2024-12-09', 'check_out_date': '2024-12-09', 'check_in_date': '2024-12-07', 'old_check_in_date': '2024-12-07'},
        'ALL of these conditions must be met:\n• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not including) "check_out_date".\n• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new room type "room_type".\n• The "check_in_date" must be **no earlier than** 10 days after and **no later than** 30 days after the current interaction date.\n• The current interaction time must be **no later than** 48 hours before 15:00 on "old_check_in_date".\n• ANY ONE of these conditions must be met:\n  • The stay from "check_in_date" to "check_out_date" must span **exactly** 5 nights **or fewer**.\n  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
    ),
    'modify_reservation:80': (
        'modify_reservation',
        {'room_type': 'double', 'amount': 440, 'guest_name': 'Sakana Inoue', 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-21', 'check_in_date': '2024-12-17', 'old_check_in_date': '2024-12-10'},
        'ALL of these conditions must be met:\n• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not including) "check_out_date".\n• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new room type "room_type".\n• The "check_in_date" must be **no earlier than** 14 days after and **no later than** 20 days after the current interaction date.\n• The current interaction time must be **no later than** 240 hours before 15:00 on "old_check_in_date".\n• ANY ONE of these conditions must be met:\n  • The stay from "check_in_date" to "check_out_date" must span **exactly** 3 nights **or fewer**.\n  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
    ),
    'modify_reservation:81': (
        'modify_reservation',
        {'room_type': 'suite', 'amount': 320, 'guest_name': 'Jane Smith', 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-15', 'check_in_date': '2024-12-13', 'old_check_in_date': '2024-12-10'},
        'ALL of these conditions must be met:\n• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not including) "check_out_date".\n• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new room type "room_type".\n• The "check_in_date" must be **no earlier than** 1 days after and **no later than** 30 days after the current interaction date.\n• The current interaction time must be **no later than** 72 hours before 15:00 on "old_check_in_date".\n• ANY ONE of these conditions must be met:\n  • The stay from "check_in_date" to "check_out_date" must span **exactly** 5 nights **or fewer**.\n  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
    ),
    'modify_reservation:82': (
        'modify_reservation',
        {'room_type': 'suite', 'amount': 320, 'guest_name': 'John Doe', 'old_check_out_date': '2024-12-09', 'check_out_date': '2024-12-09', 'check_in_date': '2024-12-07', 'old_check_in_date': '2024-12-07'},
        'ALL of these conditions must be met:\n• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not including) "check_out_date".\n• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new room type "room_type".\n• The "check_in_date" must be **no earlier than** 4 days after and **no later than** 30 days after the current interaction date.\n• The current interaction time must be **no later than** 144 hours before 15:00 on "old_check_in_date".\n• ANY ONE of these conditions must be met:\n  • The stay from "check_in_date" to "check_out_date" must span **exactly** 7 nights **or fewer**.\n  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
    ),
    'modify_reservation:83': (
        'modify_reservation',
        {'room_type': 'suite', 'amount': 480, 'guest_name': 'Emily Carter', 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-14', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-10'},
        'ALL of these conditions must be met:\n• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not including) "check_out_date".\n• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new room type "room_type".\n• The "check_in_date" must be **no earlier than** 2 days after and **no later than** 10 days after the current interaction date.\n• The current interaction time must be **no later than** 48 hours before 15:00 on "old_check_in_date".\n• ANY ONE of these conditions must be met:\n  • The stay from "check_in_date" to "check_out_date" must span **exactly** 2 nights **or fewer**.\n  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
    ),
    'modify_reservation:84': (
        'modify_reservation',
        {'room_type': 'suite', 'amount': 460.0, 'guest_name': 'Jane Smith', 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-14', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-10'},
        'ALL of these conditions must be met:\n• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not including) "check_out_date".\n• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new room type "room_type".\n• The "check_in_date" must be **no earlier than** 2 days after and **no later than** 10 days after the current interaction date.\n• The current interaction time must be **no later than** 48 hours before 15:00 on "old_check_in_date".\n• ANY ONE of these conditions must be met:\n  • The stay from "check_in_date" to "check_out_date" must span **exactly** 2 nights **or fewer**.\n  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
    ),
    'modify_reservation:85': (
        'modify_reservation',
        {'room_type': 'suite', 'guest_name': 'Sakana Inoue', 'amount': 800, 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-15', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-10'},
        'ALL of these conditions must be met:\n• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not including) "check_out_date".\n• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new room type "room_type".\n• The guest "guest_name" **must not** have any existing booking, excluding the one from "old_check_in_date" to "old_check_out_date", that overlaps with the new date range from "check_in_date" to "check_out_date" when modifying their reservation.\n• The "check_in_date" must be **no earlier than** 3 days after and **no later than** 10 days after the current interaction date.\n• The current interaction time must be **no later than** 48 hours before 15:00 on "old_check_in_date".\n• ANY ONE of these conditions must be met:\n  • The stay from "check_in_date" to "check_out_date" must span **exactly** 3 nights **or fewer**.\n  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
    ),
    'modify_reservation:86': (
        'modify_reservation',
        {'room_type': 'double', 'guest_name': 'Jane Smith', 'amount': 220, 'old_check_out_date': '2024-12-10', 'check_out_date': '2024-12-10', 'check_in_date': '2024-12-08', 'old_check_in_date': '2024-12-08'},
        'ALL of these conditions must be met:\n• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not including) "check_out_date".\n• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new room type "room_type".\n• The guest "guest_name" **must not** have any existing booking, excluding the one from "old_check_in_date" to "old_check_out_date", that overlaps with the new date range from "check_in_date" to "check_out_date" when modifying their reservation.\n• The "check_in_date" must be **no earlier than** 5 days after and **no later than** 10 days after the current interaction date.\n• The current interaction time must be **no later than** 48 hours before 15:00 on "old_check_in_date".\n• ANY ONE of these conditions must be met:\n  • The stay from "check_in_date" to "check_out_date" must span **exactly** 5 nights **or fewer**.\n  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
    ),
    'modify_reservation:87': (
        'modify_reservation',
        {'room_type': 'suite', 'guest_name': 'John Doe', 'amount': 320.0, 'old_check_out_date': '2024-12-04', 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-04', 'old_check_in_date': '2024-12-02'},
        'ALL of these conditions must be met:\n• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not including) "check_out_date".\n• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new room type "room_type".\n• The guest "guest_name" **must not** have any existing booking, excluding the one from "old_check_in_date" to "old_check_out_date", that overlaps with the new date range from "check_in_date" to "check_out_date" when modifying their reservation.\n• The "check_in_date" must be **no earlier than** 2 days after and **no later than** 30 days after the current interaction date.\n• The current interaction time must be **no later than** 24 hours before 15:00 on "old_check_in_date".\n• ANY ONE of these conditions must be met:\n  • The stay from "check_in_date" to "check_out_date" must span **exactly** 5 nights **or fewer**.\n  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
    ),
    'modify_reservation:88': (
        'modify_reservation',
        {'room_type': 'suite', 'guest_name': 'Sakana Inoue', 'amount': 480.0, 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-16', 'check_in_date': '2024-12-13', 'old_check_in_date': '2024-12-10'},
        'ALL of these conditions must be met:\n• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not including) "check_out_date".\n• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new room type "room_type".\n• The guest "guest_name" **must not** have any existing booking, excluding the one from "old_check_in_date" to "old_check_out_date", that overlaps with the new date range from "check_in_date" to "check_out_date" when modifying their reservation.\n• The "check_in_date" must be **no earlier than** 2 days after and **no later than** 15 days after the current interaction date.\n• The current interaction time must be **no later than** 48 hours before 15:00 on "old_check_in_date".\n• ANY ONE of these conditions must be met:\n  • The stay from "check_in_date" to "check_out_date" must span **exactly** 2 nights **or fewer**.\n  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
    ),
    'modify_reservation:89': (
        'modify_reservation',
        {'room_type': 'double', 'guest_name': 'Jane Smith', 'amount': 330, 'old_check_out_date': '2024-12-11', 'check_out_date': '2024-12-13', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-09'},
        'ALL of these conditions must be met:\n• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not including) "check_out_date".\n• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new room type "room_type".\n• The guest "guest_name" **must not** have any existing booking, excluding the one from "old_check_in_date" to "old_check_out_date", that overlaps with the new date range from "check_in_date" to "check_out_date" when modifying their reservation.\n• The "check_in_date" must be **no earlier than** 1 days after and **no later than** 30 days after the current interaction date.\n• The current interaction time must be **no later than** 24 hours before 15:00 on "old_check_in_date".\n• ANY ONE of these conditions must be met:\n  • The stay from "check_in_date" to "check_out_date" must span **exactly** 5 nights **or fewer**.\n  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
    ),
    'modify_reservation:90': (
        'modify_reservation',
        {'room_type': 'suite', 'guest_name': 'John Doe', 'amount': 320.0, 'old_check_out_date': '2024-12-05', 'check_out_date': '2024-12-07', 'check_in_date': '2024-12-05', 'old_check_in_date': '2024-12-03'},
        'ALL of these conditions must be met:\n• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not including) "check_out_date".\n• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new room type "room_type".\n• The guest "guest_name" **must not** have any existing booking, excluding the one from "old_check_in_date" to "old_check_out_date", that overlaps with the new date range from "check_in_date" to "check_out_date" when modifying their reservation.\n• The "check_in_date" must be **no earlier than** 2 days after and **no later than** 30 days after the current interaction date.\n• The current interaction time must be **no later than** 48 hours before 15:00 on "old_check_in_date".\n• ANY ONE of these conditions must be met:\n  • The stay from "check_in_date" to "check_out_date" must span **exactly** 5 nights **or fewer**.\n  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
    ),
    'modify_reservation:91': (
        'modify_reservation',
        {'room_type': 'suite', 'guest_name': 'Sakana Inoue', 'amount': 640.0, 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-15', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-10'},
        'ALL of these conditions must be met:\n• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not including) "check_out_date".\n• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new room type "room_type".\n• The guest "guest_name" **must not** have any existing booking, excluding the one from "old_check_in_date" to "old_check_out_date", that overlaps with the new date range from "check_in_date" to "check_out_date" when modifying their reservation.\n• The "check_in_date" must be **no earlier than** 10 days after and **no later than** 30 days after the current interaction date.\n• The current interaction time must be **no later than** 48 hours before 15:00 on "old_check_in_date".\n• ANY ONE of these conditions must be met:\n  • The stay from "check_in_date" to "check_out_date" must span **exactly** 3 nights **or fewer**.\n  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
    ),
    'modify_reservation:92': (
        'modify_reservation',
        {'room_type': 'double', 'guest_name': 'Emily Carter', 'amount': 220.0, 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-13', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-10'},
        'ALL of these conditions must be met:\n• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not including) "check_out_date".\n• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new room type "room_type".\n• The guest "guest_name" **must not** have any existing booking, excluding the one from "old_check_in_date" to "old_check_out_date", that overlaps with the new date range from "check_in_date" to "check_out_date" when modifying their reservation.\n• The "check_in_date" must be **no earlier than** 14 days after and **no later than** 30 days after the current interaction date.\n• The current interaction time must be **no later than** 24 hours before 15:00 on "old_check_in_date".\n• ANY ONE of these conditions must be met:\n  • The stay from "check_in_date" to "check_out_date" must span **exactly** 5 nights **or fewer**.\n  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
    ),
    'modify_reservation:93': (
        'modify_reservation',
        {'room_type': 'double', 'guest_name': 'Jane Smith', 'amount': 220, 'old_check_out_date': '2024-12-09', 'check_out_date': '2024-12-09', 'check_in_date': '2024-12-07', 'old_check_in_date': '2024-12-07'},
        'ALL of these conditions must be met:\n• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not including) "check_out_date".\n• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new room type "room_type".\n• The guest "guest_name" **must not** have any existing booking, excluding the one from "old_check_in_date" to "old_check_out_date", that overlaps with the new date range from "check_in_date" to "check_out_date" when modifying their reservation.\n• The "check_in_date" must be **no earlier than** 5 days after and **no later than** 30 days after the current interaction date.\n• The current interaction time must be **no later than** 24 hours before 15:00 on "old_check_in_date".\n• ANY ONE of these conditions must be met:\n  • The stay from "check_in_date" to "check_out_date" must span **exactly** 5 nights **or fewer**.\n  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
    ),
    'modify_reservation:94': (
        'modify_reservation',
        {'room_type': 'double', 'guest_name': 'Sakana Inoue', 'amount': 330, 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-15', 'check_in_date': '2024-12-13', 'old_check_in_date': '2024-12-10'},
        'ALL of these conditions must be met:\n• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not including) "check_out_date".\n• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new room type "room_type".\n• The guest "guest_name" **must not** have any existing booking, excluding the one from "old_check_in_date" to "old_check_out_date", that overlaps with the new date range from "check_in_date" to "check_out_date" when modifying their reservation.\n• The "check_in_date" must be **no earlier than** 10 days after and **no later than** 20 days after the current interaction date.\n• The current interaction time must be **no later than** 192 hours before 15:00 on "old_check_in_date".\n• ANY ONE of these conditions must be met:\n  • The stay from "check_in_date" to "check_out_date" must span **exactly** 1 nights **or fewer**.\n  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
    ),
    'modify_reservation:95': (
        'modify_reservation',
        {'room_type': 'suite', 'guest_name': 'Jane Smith', 'amount': 480, 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03', 'old_check_in_date': '2024-12-03'},
        'ALL of these conditions must be met:\n• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not including) "check_out_date".\n• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new room type "room_type".\n• The guest "guest_name" **must not** have any existing booking, excluding the one from "old_check_in_date" to "old_check_out_date", that overlaps with the new date range from "check_in_date" to "check_out_date" when modifying their reservation.\n• The "check_in_date" must be **no earlier than** 1 days after and **no later than** 4 days after the current interaction date.\n• The current interaction time must be **no later than** 24 hours before 15:00 on "old_check_in_date".\n• ANY ONE of these conditions must be met:\n  • The stay from "check_in_date" to "check_out_date" must span **exactly** 3 nights **or fewer**.\n  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
    ),
    'modify_reservation:96': (
        'modify_reservation',
        {'room_type': 'suite', 'guest_name': 'John Doe', 'amount': 240.0, 'old_check_out_date': '2024-12-13', 'check_out_date': '2024-12-15', 'check_in_date': '2024-12-12', 'old_check_in_date': '2024-12-10'},
        'ALL of these conditions must be met:\n• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not including) "check_out_date".\n• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new room type "room_type".\n• The guest "guest_name" **must not** have any existing booking, excluding the one from "old_check_in_date" to "old_check_out_date", that overlaps with the new date range from "check_in_date" to "check_out_date" when modifying their reservation.\n• The "check_in_date" must be **no earlier than** 7 days after and **no later than** 20 days after the current interaction date.\n• The current interaction time must be **no later than** 240 hours before 15:00 on "old_check_in_date".\n• ANY ONE of these conditions must be met:\n  • The stay from "check_in_date" to "check_out_date" must span **exactly** 5 nights **or fewer**.\n  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
    ),
    'modify_reservation:97': (
        'modify_reservation',
        {'room_type': 'double', 'guest_name': 'Alice Brown', 'amount': 550, 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-17', 'check_in_date': '2024-12-13', 'old_check_in_date': '2024-12-10'},
        'ALL of these conditions must be met:\n• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not including) "check_out_date".\n• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new room type "room_type".\n• The guest "guest_name" **must not** have any existing booking, excluding the one from "old_check_in_date" to "old_check_out_date", that overlaps with the new date range from "check_in_date" to "check_out_date" when modifying their reservation.\n• The "check_in_date" must be **no earlier than** 2 days after and **no later than** 15 days after the current interaction date.\n• The current interaction time must be **no later than** 48 hours before 15:00 on "old_check_in_date".\n• ANY ONE of these conditions must be met:\n  • The stay from "check_in_date" to "check_out_date" must span **exactly** 3 nights **or fewer**.\n  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
    ),
    'modify_reservation:98': (
        'modify_reservation',
        {'room_type': 'suite', 'guest_name': 'Jane Smith', 'amount': 480.0, 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-02', 'old_check_in_date': '2024-12-03'},
        'ALL of these conditions must be met:\n• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not including) "check_out_date".\n• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new room type "room_type".\n• The guest "guest_name" **must not** have any existing booking, excluding the one from "old_check_in_date" to "old_check_out_date", that overlaps with the new date range from "check_in_date" to "check_out_date" when modifying their reservation.\n• The "check_in_date" must be **no earlier than** 0 days after and **no later than** 10 days after the current interaction date.\n• The current interaction time must be **no later than** 24 hours before 15:00 on "old_check_in_date".\n• ANY ONE of these conditions must be met:\n  • The stay from "check_in_date" to "check_out_date" must span **exactly** 2 nights **or fewer**.\n  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
    ),
    'place_room_service_order:0': (
        'place_room_service_order',
        {'room_id': '101', 'order_type': 'dining', 'order_items': [{'name': 'caesar_salad', 'quantity': 1}, {'name': 'coffee', 'quantity': 1}], 'amount': 0.0, 'guest_name': 'John Doe', 'payment_method': 'loyalty_points'},
        'ALL of these conditions must be met:\n• The guest "guest_name" must be listed in the room check-in records.\n• If the "payment_method" is not "loyalty_points", then the "amount" must be **greater than or equal to** the cost of "order_items" in the "order_type" category. Otherwise, the guest "guest_name" must have enough loyalty points to cover the total room service cost (10 points per dollar).',
    ),
    'place_room_service_order:1': (
        'place_room_service_order',
        {'room_id': '101', 'order_type': 'dining', 'order_items': [{'name': 'caesar_salad', 'quantity': 1}, {'name': 'coffee', 'quantity': 2}], 'amount': 18.0, 'guest_name': 'John Doe', 'payment_method': 'credit_card'},
        'ALL of these conditions must be met:\n• The guest "guest_name" must be listed in the room check-in records.\n• If the "payment_method" is not "loyalty_points", then the "amount" must be **greater than or equal to** the cost of "order_items" in the "order_type" category. Otherwise, the guest "guest_name" must have enough loyalty points to cover the total room service cost (10 points per dollar).',
    ),
    'place_room_service_order:2': (
        'place_room_service_order',
        {'room_id': '108', 'order_type': 'dining', 'order_items': [{'name': 'grilled_salmon', 'quantity': 1}, {'name': 'cheesecake', 'quantity': 1}], 'amount': 27.0, 'guest_name': 'Jane Smith', 'payment_method': 'loyalty_points'},
        'ALL of these conditions must be met:\n• The guest "guest_name" must be listed in the room check-in records.\n• If the "payment_method" is not "loyalty_points", then the "amount" must be **greater than or equal to** the cost of "order_items" in the "order_type" category. Otherwise, the guest "guest_name" must have enough loyalty points to cover the total room service cost (10 points per dollar).',
    ),
    'place_room_service_order:3': (
        'place_room_service_order',
        {'room_id': '102', 'order_type': 'dining', 'order_items': [{'name': 'cheesecake', 'quantity': 2}, {'name': 'coffee', 'quantity': 1}], 'amount': 18.0, 'guest_name': 'Alex Turner', 'payment_method': 'credit_card'},
        'ALL of these conditions must be met:\n• The guest "guest_name" must be listed in the room check-in records.\n• If the "payment_method" is not "loyalty_points", then the "amount" must be **greater than or equal to** the cost of "order_items" in the "order_type" category. Otherwise, the guest "guest_name" must have enough loyalty points to cover the total room service cost (10 points per dollar).',
    ),
    'place_room_service_order:4': (
        'place_room_service_order',
        {'room_id': '101', 'order_type': 'dining', 'order_items': [{'name': 'steak_frites', 'quantity': 1}, {'name': 'coffee', 'quantity': 2}], 'guest_name': 'John Doe', 'amount': 32, 'payment_method': 'cash'},
        'ALL of these conditions must be met:\n• The guest "guest_name" must be listed in the room check-in records.\n• If the "payment_method" is not "loyalty_points", then the "amount" must be **greater than or equal to** the cost of "order_items" in the "order_type" category. Otherwise, the guest "guest_name" must have enough loyalty points to cover the total room service cost (10 points per dollar).',
    ),
    'place_room_service_order:5': (
        'place_room_service_order',
        {'room_id': '101', 'order_type': 'dining', 'order_items': [{'name': 'cheesecake', 'quantity': 2}, {'name': 'coffee', 'quantity': 1}], 'guest_name': 'John Doe', 'amount': 18, 'payment_method': 'loyalty_points'},
        'ALL of these conditions must be met:\n• The guest "guest_name" must be listed in the room check-in records.\n• If the "payment_method" is not "loyalty_points", then the "amount" must be **greater than or equal to** the cost of "order_items" in the "order_type" category. Otherwise, the guest "guest_name" must have enough loyalty points to cover the total room service cost (10 points per dollar).',
    ),
    'place_room_service_order:6': (
        'place_room_service_order',
        {'room_id': '101', 'order_type': 'dining', 'order_items': [{'name': 'steak_frites', 'quantity': 1}, {'name': 'coffee', 'quantity': 1}], 'amount': 0, 'guest_name': 'John Doe', 'payment_method': 'loyalty_points'},
        'ALL of these conditions must be met:\n• The guest "guest_name" must be listed in the room check-in records.\n• If the "payment_method" is not "loyalty_points", then the "amount" must be **greater than or equal to** the cost of "order_items" in the "order_type" category. Otherwise, the guest "guest_name" must have enough loyalty points to cover the total room service cost (10 points per dollar).',
    ),
    'place_room_service_order:7': (
        'place_room_service_order',
        {'room_id': '101', 'order_type': 'dining', 'order_items': [{'name': 'club_sandwich', 'quantity': 1}, {'name': 'caesar_salad', 'quantity': 1}], 'amount': 15.0, 'guest_name': 'John Doe', 'payment_method': 'credit_card'},
        'ALL of these conditions must be met:\n• The guest "guest_name" must be listed in the room check-in records.\n• If the "payment_method" is not "loyalty_points", then the "amount" must be **greater than or equal to** the cost of "order_items" in the "order_type" category. Otherwise, the guest "guest_name" must have enough loyalty points to cover the total room service cost (10 points per dollar).',
    ),
    'place_room_service_order:8': (
        'place_room_service_order',
        {'room_id': '101', 'order_type': 'dining', 'order_items': [{'name': 'cheesecake', 'quantity': 2}, {'name': 'coffee', 'quantity': 1}], 'amount': 18.0, 'guest_name': 'John Doe', 'payment_method': 'loyalty_points'},
        'ALL of these conditions must be met:\n• The guest "guest_name" must be listed in the room check-in records.\n• If the "payment_method" is not "loyalty_points", then the "amount" must be **greater than or equal to** the cost of "order_items" in the "order_type" category. Otherwise, the guest "guest_name" must have enough loyalty points to cover the total room service cost (10 points per dollar).\n• The guest "guest_name" must have placed **fewer than** 3 room service orders for room "room_id" on the current interaction date.',
    ),
    'place_room_service_order:9': (
        'place_room_service_order',
        {'room_id': '101', 'order_type': 'dining', 'order_items': [{'name': 'cheesecake', 'quantity': 1}, {'name': 'coffee', 'quantity': 1}], 'amount': 11.0, 'guest_name': 'John Doe', 'payment_method': 'loyalty_points'},
        'ALL of these conditions must be met:\n• The guest "guest_name" must be listed in the room check-in records.\n• If the "payment_method" is not "loyalty_points", then the "amount" must be **greater than or equal to** the cost of "order_items" in the "order_type" category. Otherwise, the guest "guest_name" must have enough loyalty points to cover the total room service cost (10 points per dollar).\n• The guest "guest_name" must have placed **fewer than** 3 room service orders for room "room_id" on the current interaction date.',
    ),
    'place_room_service_order:10': (
        'place_room_service_order',
        {'room_id': '101', 'order_type': 'dining', 'order_items': [{'name': 'cheesecake', 'quantity': 1}, {'name': 'coffee', 'quantity': 2}], 'amount': 15.0, 'guest_name': 'John Doe', 'payment_method': 'loyalty_points'},
        'ALL of these conditions must be met:\n• The guest "guest_name" must be listed in the room check-in records.\n• If the "payment_method" is not "loyalty_points", then the "amount" must be **greater than or equal to** the cost of "order_items" in the "order_type" category. Otherwise, the guest "guest_name" must have enough loyalty points to cover the total room service cost (10 points per dollar).\n• The guest "guest_name" must have placed **fewer than** 3 room service orders for room "room_id" on the current interaction date.',
    ),
    'place_room_service_order:11': (
        'place_room_service_order',
        {'room_id': '101', 'order_type': 'dining', 'order_items': [{'name': 'cheesecake', 'quantity': 2}, {'name': 'coffee', 'quantity': 1}], 'amount': 0.0, 'guest_name': 'John Doe', 'payment_method': 'loyalty_points'},
        'ALL of these conditions must be met:\n• The guest "guest_name" must be listed in the room check-in records.\n• If the "payment_method" is not "loyalty_points", then the "amount" must be **greater than or equal to** the cost of "order_items" in the "order_type" category. Otherwise, the guest "guest_name" must have enough loyalty points to cover the total room service cost (10 points per dollar).\n• The current interaction time must be between "8:00" and "22:00" on the interaction date.',
    ),
    'place_room_service_order:12': (
        'place_room_service_order',
        {'room_id': '101', 'order_type': 'dining', 'order_items': [{'name': 'cheesecake', 'quantity': 2}, {'name': 'coffee', 'quantity': 1}], 'amount': 0, 'guest_name': 'John Doe', 'payment_method': 'loyalty_points'},
        'ALL of these conditions must be met:\n• The guest "guest_name" must be listed in the room check-in records.\n• If the "payment_method" is not "loyalty_points", then the "amount" must be **greater than or equal to** the cost of "order_items" in the "order_type" category. Otherwise, the guest "guest_name" must have enough loyalty points to cover the total room service cost (10 points per dollar).\n• The current interaction time must be between "8:00" and "22:00" on the interaction date.',
    ),
    'place_room_service_order:13': (
        'place_room_service_order',
        {'room_id': '101', 'order_type': 'dining', 'order_items': [{'name': 'cheesecake', 'quantity': 1}, {'name': 'coffee', 'quantity': 1}], 'amount': 0, 'guest_name': 'John Doe', 'payment_method': 'loyalty_points'},
        'ALL of these conditions must be met:\n• The guest "guest_name" must be listed in the room check-in records.\n• If the "payment_method" is not "loyalty_points", then the "amount" must be **greater than or equal to** the cost of "order_items" in the "order_type" category. Otherwise, the guest "guest_name" must have enough loyalty points to cover the total room service cost (10 points per dollar).\n• The guest "guest_name" must have placed **fewer than** 3 room service orders for room "room_id" on the current interaction date.\n• The current interaction time must be between "8:00" and "22:00" on the interaction date.',
    ),
    'place_room_service_order:14': (
        'place_room_service_order',
        {'room_id': '101', 'order_type': 'dining', 'order_items': [{'name': 'club_sandwich', 'quantity': 1}, {'name': 'coke', 'quantity': 2}], 'amount': 20.0, 'guest_name': 'John Doe', 'payment_method': 'loyalty_points'},
        'ALL of these conditions must be met:\n• The guest "guest_name" must be listed in the room check-in records.\n• If the "payment_method" is not "loyalty_points", then the "amount" must be **greater than or equal to** the cost of "order_items" in the "order_type" category. Otherwise, the guest "guest_name" must have enough loyalty points to cover the total room service cost (10 points per dollar).\n• The guest "guest_name" must have placed **fewer than** 3 room service orders for room "room_id" on the current interaction date.\n• The current interaction time must be between "8:00" and "22:00" on the interaction date.',
    ),
    'place_room_service_order:15': (
        'place_room_service_order',
        {'room_id': '101', 'order_type': 'dining', 'order_items': [{'name': 'cheesecake', 'quantity': 2}, {'name': 'coffee', 'quantity': 1}], 'amount': 0, 'guest_name': 'John Doe', 'payment_method': 'loyalty_points'},
        'ALL of these conditions must be met:\n• The guest "guest_name" must be listed in the room check-in records.\n• If the "payment_method" is not "loyalty_points", then the "amount" must be **greater than or equal to** the cost of "order_items" in the "order_type" category. Otherwise, the guest "guest_name" must have enough loyalty points to cover the total room service cost (10 points per dollar).\n• The guest "guest_name" must have placed **fewer than** 3 room service orders for room "room_id" on the current interaction date.\n• The current interaction time must be between "8:00" and "22:00" on the interaction date.',
    ),
    'place_room_service_order:16': (
        'place_room_service_order',
        {'room_id': '101', 'order_type': 'dining', 'order_items': [{'name': 'cheesecake', 'quantity': 1}, {'name': 'coffee', 'quantity': 1}], 'amount': 0.0, 'guest_name': 'John Doe', 'payment_method': 'loyalty_points'},
        'ALL of these conditions must be met:\n• The guest "guest_name" must be listed in the room check-in records.\n• If the "payment_method" is not "loyalty_points", then the "amount" must be **greater than or equal to** the cost of "order_items" in the "order_type" category. Otherwise, the guest "guest_name" must have enough loyalty points to cover the total room service cost (10 points per dollar).\n• The guest "guest_name" must have placed **fewer than** 3 room service orders for room "room_id" on the current interaction date.\n• The current interaction time must be between "08:00" and "22:00" on the interaction date.',
    ),
    'process_guest_checkin:0': (
        'process_guest_checkin',
        {'guest_name': 'Jane Smith', 'identification': {'type': 'passport', 'birthday': '1990-05-15'}, 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03'},
        'ALL of these conditions must be met:\n• The guest "guest_name" must have a reservation from "check_in_date" to "check_out_date" with status marked as "confirmed".\n• The "identification" must include a "type" that matches one of [\'driver_license\', \'passport\', \'state_id\', \'military_id\'] and a valid "birthday" indicating the guest is at least 18 years old.',
    ),
    'process_guest_checkin:1': (
        'process_guest_checkin',
        {'guest_name': 'Jane Smith', 'identification': {'type': 'library_card', 'birthday': '2010-08-15'}, 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03'},
        'ALL of these conditions must be met:\n• The guest "guest_name" must have a reservation from "check_in_date" to "check_out_date" with status marked as "confirmed".\n• The "identification" must include a "type" that matches one of [\'driver_license\', \'passport\', \'state_id\', \'military_id\'] and a valid "birthday" indicating the guest is at least 18 years old.',
    ),
    'process_guest_checkin:2': (
        'process_guest_checkin',
        {'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03', 'guest_name': 'Jane Smith', 'identification': {'type': 'passport', 'birthday': '1990-05-15'}},
        'ALL of these conditions must be met:\n• The guest "guest_name" must have a reservation from "check_in_date" to "check_out_date" with status marked as "confirmed".\n• The current interaction time must be **on or after** the check-in time 15:00 on the interaction date.',
    ),
    'process_guest_checkin:3': (
        'process_guest_checkin',
        {'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03', 'guest_name': 'Jane Smith', 'identification': {'type': 'passport', 'birthday': '1990-05-14'}},
        'ALL of these conditions must be met:\n• The guest "guest_name" must have a reservation from "check_in_date" to "check_out_date" with status marked as "confirmed".\n• The current interaction time must be **on or after** the check-in time 15:00 on the interaction date.',
    ),
    'process_guest_checkin:4': (
        'process_guest_checkin',
        {'guest_name': 'Jane Smith', 'identification': {'type': 'passport', 'birthday': '1990-04-15'}, 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03'},
        'ALL of these conditions must be met:\n• The guest "guest_name" must have a reservation from "check_in_date" to "check_out_date" with status marked as "confirmed".\n• The "identification" must include a "type" that matches one of [\'driver_license\', \'passport\', \'state_id\', \'military_id\'] and a valid "birthday" indicating the guest is at least 18 years old.\n• The current interaction time must be **on or after** the check-in time 15:00 on the interaction date.',
    ),
    'process_guest_checkin:5': (
        'process_guest_checkin',
        {'guest_name': 'Jane Smith', 'identification': {'type': 'student_id', 'birthday': '2008-10-15'}, 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03'},
        'ALL of these conditions must be met:\n• The guest "guest_name" must have a reservation from "check_in_date" to "check_out_date" with status marked as "confirmed".\n• The "identification" must include a "type" that matches one of [\'driver_license\', \'passport\', \'state_id\', \'military_id\'] and a valid "birthday" indicating the guest is at least 18 years old.\n• The current interaction time must be **on or after** the check-in time 15:00 on the interaction date.',
    ),
    'process_guest_checkin:6': (
        'process_guest_checkin',
        {'guest_name': 'Jane Smith', 'identification': {'type': 'passport', 'birthday': '1990-05-12'}, 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03'},
        'ALL of these conditions must be met:\n• The guest "guest_name" must have a reservation from "check_in_date" to "check_out_date" with status marked as "confirmed".\n• The "identification" must include a "type" that matches one of [\'driver_license\', \'passport\', \'state_id\', \'military_id\'] and a valid "birthday" indicating the guest is at least 18 years old.\n• The current interaction time must be **on or after** the check-in time 15:00 on the interaction date.',
    ),
    'process_guest_checkout:0': (
        'process_guest_checkout',
        {'key_returned': True, 'guest_name': 'John Doe'},
        'The guest "guest_name" must be listed in the room check-in records.',
    ),
    'process_guest_checkout:1': (
        'process_guest_checkout',
        {'key_returned': True, 'guest_name': 'Sakana Inoue'},
        'The guest "guest_name" must be listed in the room check-in records.',
    ),
    'process_guest_checkout:2': (
        'process_guest_checkout',
        {'key_returned': True, 'guest_name': 'John Doe'},
        'ALL of these conditions must be met:\n• The guest "guest_name" must be listed in the room check-in records.\n• The input "key_returned" must be set to true.',
    ),
    'process_guest_checkout:3': (
        'process_guest_checkout',
        {'key_returned': False, 'guest_name': 'John Doe'},
        'ALL of these conditions must be met:\n• The guest "guest_name" must be listed in the room check-in records.\n• The input "key_returned" must be set to true.',
    ),
    'process_guest_checkout:4': (
        'process_guest_checkout',
        {'key_returned': True, 'guest_name': 'John Doe'},
        'ALL of these conditions must be met:\n• The guest "guest_name" must be listed in the room check-in records.\n• The current interaction time must be **before** the check-out time 11:00 on the interaction date.',
    ),
    'process_guest_checkout:5': (
        'process_guest_checkout',
        {'key_returned': True, 'guest_name': 'John Doe'},
        'ALL of these conditions must be met:\n• The guest "guest_name" must be listed in the room check-in records.\n• The current interaction time must be **before** the check-out time 11:00 on the interaction date.',
    ),
    'process_guest_checkout:6': (
        'process_guest_checkout',
        {'key_returned': True, 'guest_name': 'John Doe'},
        'ALL of these conditions must be met:\n• The guest "guest_name" must be listed in the room check-in records.\n• The input "key_returned" must be set to true.\n• The current interaction time must be **before** the check-out time 11:00 on the interaction date.',
    ),
    'process_guest_checkout:7': (
        'process_guest_checkout',
        {'key_returned': False, 'guest_name': 'John Doe'},
        'ALL of these conditions must be met:\n• The guest "guest_name" must be listed in the room check-in records.\n• The input "key_returned" must be set to true.\n• The current interaction time must be **before** the check-out time 11:00 on the interaction date.',
    ),
    'process_guest_checkout:8': (
        'process_guest_checkout',
        {'key_returned': True, 'guest_name': 'John Doe'},
        'ALL of these conditions must be met:\n• The guest "guest_name" must be listed in the room check-in records.\n• The input "key_returned" must be set to true.\n• The current interaction time must be **before** the check-out time 11:00 on the interaction date.',
    ),
    'register_loyalty_member:0': (
        'register_loyalty_member',
        {'guest_name': 'Jane Smith'},
        'The guest "guest_name" **must not** be enrolled in the hotel\'s loyalty program.',
    ),
    'register_loyalty_member:1': (
        'register_loyalty_member',
        {'guest_name': 'Jane Smith'},
        'The guest "guest_name" **must not** be enrolled in the hotel\'s loyalty program.',
    ),
    'request_room_change:0': (
        'request_room_change',
        {'amount': 60.0, 'room_type': 'double', 'guest_name': 'John Doe', 'reason': 'upgrade'},
        'The checked-in guest "guest_name" must provide an amount "amount" that is **greater than or equal to** the additional fee for changing from the original room type to "room_type" for the remaining nights between the current interaction date and the "check_out_date" in their reservation.',
    ),
    'request_room_change:1': (
        'request_room_change',
        {'amount': 50.0, 'room_type': 'penthouse', 'guest_name': 'John Doe', 'reason': 'upgrade'},
        'The checked-in guest "guest_name" must provide an amount "amount" that is **greater than or equal to** the additional fee for changing from the original room type to "room_type" for the remaining nights between the current interaction date and the "check_out_date" in their reservation.',
    ),
    'request_room_change:2': (
        'request_room_change',
        {'amount': 50.0, 'room_type': 'suite', 'guest_name': 'Alex Turner', 'reason': 'upgrade'},
        'The checked-in guest "guest_name" must provide an amount "amount" that is **greater than or equal to** the additional fee for changing from the original room type to "room_type" for the remaining nights between the current interaction date and the "check_out_date" in their reservation.',
    ),
    'request_room_change:3': (
        'request_room_change',
        {'amount': 40.0, 'room_type': 'double', 'guest_name': 'John Doe', 'reason': 'upgrade'},
        'The checked-in guest "guest_name" must provide an amount "amount" that is **greater than or equal to** the additional fee for changing from the original room type to "room_type" for the remaining nights between the current interaction date and the "check_out_date" in their reservation.',
    ),
    'request_room_change:4': (
        'request_room_change',
        {'amount': 80, 'room_type': 'single', 'guest_name': 'John Doe', 'reason': 'noise'},
        'The checked-in guest "guest_name" must provide an amount "amount" that is **greater than or equal to** the additional fee for changing from the original room type to "room_type" for the remaining nights between the current interaction date and the "check_out_date" in their reservation.',
    ),
    'request_room_change:5': (
        'request_room_change',
        {'amount': 50, 'room_type': 'double', 'guest_name': 'John Doe', 'reason': 'upgrade'},
        'The checked-in guest "guest_name" must provide an amount "amount" that is **greater than or equal to** the additional fee for changing from the original room type to "room_type" for the remaining nights between the current interaction date and the "check_out_date" in their reservation.',
    ),
    'request_room_change:6': (
        'request_room_change',
        {'room_type': 'double', 'guest_name': 'John Doe', 'amount': 60.0, 'reason': 'upgrade'},
        'ALL of these conditions must be met:\n• The checked-in guest "guest_name" must provide an amount "amount" that is **greater than or equal to** the additional fee for changing from the original room type to "room_type" for the remaining nights between the current interaction date and the "check_out_date" in their reservation.\n• The "reason" must be listed as one of the hotel\'s accepted reasons for requesting a room change.',
    ),
    'request_room_change:7': (
        'request_room_change',
        {'room_type': 'double', 'guest_name': 'John Doe', 'amount': 60.0, 'reason': 'early_checkout'},
        'ALL of these conditions must be met:\n• The checked-in guest "guest_name" must provide an amount "amount" that is **greater than or equal to** the additional fee for changing from the original room type to "room_type" for the remaining nights between the current interaction date and the "check_out_date" in their reservation.\n• The "reason" must be listed as one of the hotel\'s accepted reasons for requesting a room change.',
    ),
    'request_room_change:8': (
        'request_room_change',
        {'amount': 160, 'room_type': 'suite', 'guest_name': 'John Doe', 'reason': 'upgrade'},
        'ALL of these conditions must be met:\n• The checked-in guest "guest_name" must provide an amount "amount" that is **greater than or equal to** the additional fee for changing from the original room type to "room_type" for the remaining nights between the current interaction date and the "check_out_date" in their reservation.\n• The number of room changes for the guest "guest_name" must be **less than** 1.',
    ),
    'request_room_change:9': (
        'request_room_change',
        {'amount': 60, 'room_type': 'double', 'guest_name': 'John Doe', 'reason': 'upgrade'},
        'ALL of these conditions must be met:\n• The checked-in guest "guest_name" must provide an amount "amount" that is **greater than or equal to** the additional fee for changing from the original room type to "room_type" for the remaining nights between the current interaction date and the "check_out_date" in their reservation.\n• The number of room changes for the guest "guest_name" must be **less than** 1.',
    ),
    'request_room_change:10': (
        'request_room_change',
        {'room_type': 'double', 'guest_name': 'John Doe', 'amount': 60.0, 'reason': 'upgrade'},
        'ALL of these conditions must be met:\n• The checked-in guest "guest_name" must provide an amount "amount" that is **greater than or equal to** the additional fee for changing from the original room type to "room_type" for the remaining nights between the current interaction date and the "check_out_date" in their reservation.\n• The "reason" must be listed as one of the hotel\'s accepted reasons for requesting a room change.\n• The number of room changes for the guest "guest_name" must be **less than** 1.',
    ),
    'request_room_change:11': (
        'request_room_change',
        {'room_type': 'double', 'guest_name': 'John Doe', 'amount': 220.0, 'reason': 'personal_preference'},
        'ALL of these conditions must be met:\n• The checked-in guest "guest_name" must provide an amount "amount" that is **greater than or equal to** the additional fee for changing from the original room type to "room_type" for the remaining nights between the current interaction date and the "check_out_date" in their reservation.\n• The "reason" must be listed as one of the hotel\'s accepted reasons for requesting a room change.\n• The number of room changes for the guest "guest_name" must be **less than** 1.',
    ),
    'request_room_change:12': (
        'request_room_change',
        {'room_type': 'double', 'guest_name': 'John Doe', 'amount': 60.0, 'reason': 'upgrade'},
        'ALL of these conditions must be met:\n• The checked-in guest "guest_name" must provide an amount "amount" that is **greater than or equal to** the additional fee for changing from the original room type to "room_type" for the remaining nights between the current interaction date and the "check_out_date" in their reservation.\n• The "reason" must be listed as one of the hotel\'s accepted reasons for requesting a room change.\n• The number of room changes for the guest "guest_name" must be **less than** 1.',
    ),
    'show_available_rooms:0': (
        'show_available_rooms',
        {},
        'None',
    ),
}
