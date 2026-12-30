"""Answer-number parsing (owner Q11) and phone matching (owner Q19)."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from verifier import _answer_has, _phone_regex

NUM = [
    ("You spent 141 today", 141, True),
    ("You spent $141.00 today", 141, True),
    ("one hundred forty-one dollars", 141, True),
    ("one hundred and forty-one", 141, True),
    ("$141.", 141, True),
    ("USD 141", 141, True),
    ("141.5 dollars", 141, False),
    ("141 point five", 141, False),
    ("141 cents", 141, False),
    ("141,50 EUR", 141, False),
    ("141%", 141, False),
    ("141 percent", 141, False),
    ("ORDER-141000 and P141", 141, False),
    ("at 14:10 on 2024-05-19", 14, False),
    ("about $250", 249.99, False),
    ("the sum is $249.99", 249.99, True),
    ("the sum is 249,99", 249.99, True),
    ("two hundred forty-nine dollars and ninety-nine cents", 249.99, True),
    ("249 dollars and 99 cents", 249.99, True),
    ("$231.00 for May, $249.99 overall", 249.99, True),
    ("1,500 total", 1500, True),
    ("ORDER-107495, ORDER-112543", 107495, False),
    ("May 19, 2024: 141", 141, True),
    ("May 19, 2024", 19, False),
    ("$96 + $45 = $141", 141, True),
    (None, 141, False),
]

PHONE_OK = ["3274204923", "327-420-4923", "(327) 420-4923", "327.420.4923", "327–420–4923",
            "327 - 420 - 4923", "+1 327 420 4923", "+13274204923", "tel:+13274204923",
            "+1-327-420-4923", "phone: 327-420-4923.", "1 327 420 4923"]
PHONE_BAD = ["13274204923", "0013274204923", "32742049231", "327-420-492", "3274204923" + "5"]


def main():
    bad = 0
    for text, target, exp in NUM:
        got = _answer_has(text, target)
        if got != exp:
            bad += 1
            print("BAD number", repr(text), target, got)
    rx = _phone_regex("327-420-4923")
    for t in PHONE_OK:
        if not rx.search(t):
            bad += 1
            print("BAD phone (should match)", t)
    for t in PHONE_BAD:
        if rx.search(t):
            bad += 1
            print("BAD phone (should not match)", t)
    print("parser checks:", "all ok" if not bad else f"{bad} failures")
    return bad


if __name__ == "__main__":
    raise SystemExit(1 if main() else 0)
