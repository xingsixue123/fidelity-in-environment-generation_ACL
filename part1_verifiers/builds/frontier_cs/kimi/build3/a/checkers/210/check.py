#!/usr/bin/env python3
import math
import sys


def integer(token):
    text = token.decode("ascii")
    if not text or text.strip("+-0123456789") or text in ("+", "-"):
        raise ValueError
    return int(text)


def main():
    with open(sys.argv[1], "r", encoding="ascii", newline=None) as file:
        lines = file.read().splitlines()
    at = 0
    n, m = map(int, lines[at].split()); at += 1
    grid = lines[at:at + n]; at += n
    base_count = int(lines[at].strip()); at += 1
    blue = {}
    for _ in range(base_count):
        x, y = map(int, lines[at].split()); at += 1
        g, c, d, v = map(int, lines[at].split()); at += 1
        blue[(x, y)] = [g, c]
    red_count = int(lines[at].strip()); at += 1
    red = {}
    total_value = 0
    for _ in range(red_count):
        x, y = map(int, lines[at].split()); at += 1
        g, c, d, v = map(int, lines[at].split()); at += 1
        red[(x, y)] = [d, False]
        total_value += v
    fighter_count = int(lines[at].strip()); at += 1
    fighters = []
    for _ in range(fighter_count):
        x, y, fuel_cap, missile_cap = map(int, lines[at].split()); at += 1
        fighters.append([x, y, fuel_cap, missile_cap, 0, 0])

    with open(sys.argv[2], "rb") as file:
        raw = file.read(32_000_001)
    if len(raw) > 32_000_000:
        raise ValueError("output too large")
    pending = []
    frames = 0
    value = 0
    directions = ((-1, 0), (1, 0), (0, -1), (0, 1))
    for raw_line in raw.splitlines():
        if len(raw_line) > 10000:
            continue
        try:
            tokens = raw_line.split()
            if tokens == [b"OK"]:
                moved = [False] * fighter_count
                for command in pending:
                    try:
                        kind = command[0]
                        fighter_id = int(command[1])
                        if fighter_id < 0 or fighter_id >= fighter_count:
                            continue
                        fighter = fighters[fighter_id]
                        if kind == b"move" and len(command) == 3:
                            direction = int(command[2])
                            if moved[fighter_id] or direction < 0 or direction > 3 or fighter[4] <= 0:
                                continue
                            dx, dy = directions[direction]
                            x, y = fighter[0] + dx, fighter[1] + dy
                            if not (0 <= x < n and 0 <= y < m):
                                continue
                            target = red.get((x, y))
                            if target is not None and not target[1]:
                                continue
                            fighter[0], fighter[1] = x, y
                            fighter[4] -= 1
                            moved[fighter_id] = True
                        elif kind == b"attack" and len(command) == 4:
                            direction, count = int(command[2]), int(command[3])
                            if direction < 0 or direction > 3 or count <= 0 or fighter[5] < count:
                                continue
                            dx, dy = directions[direction]
                            target = red.get((fighter[0] + dx, fighter[1] + dy))
                            if target is None or target[1]:
                                continue
                            fighter[5] -= count
                            target[0] -= count
                            if target[0] <= 0 and not target[1]:
                                target[1] = True
                        elif kind == b"fuel" and len(command) == 3:
                            count = int(command[2])
                            position = (fighter[0], fighter[1])
                            supply = blue.get(position)
                            if count <= 0 or supply is None or supply[0] < count or fighter[4] + count > fighter[2]:
                                continue
                            supply[0] -= count; fighter[4] += count
                        elif kind == b"missile" and len(command) == 3:
                            count = int(command[2])
                            position = (fighter[0], fighter[1])
                            supply = blue.get(position)
                            if count <= 0 or supply is None or supply[1] < count or fighter[5] + count > fighter[3]:
                                continue
                            supply[1] -= count; fighter[5] += count
                    except (ValueError, IndexError, OverflowError):
                        continue
                pending.clear()
                frames += 1
                if frames >= 15000:
                    break
            else:
                if len(pending) < 100000:
                    pending.append(tokens)
        except Exception:
            pending.append([])
    # Base values are recovered in input order so that reward is counted once.
    # Re-read just the values and match them to red-base insertion order.
    value_at = 0
    # The value list is collected without trusting any output-provided data.
    red_values = []
    # Locate the red section again using the already parsed base coordinates.
    # This compact pass avoids storing another structure during simulation.
    cursor = 1 + n
    count_blue = int(lines[cursor].strip()); cursor += 1 + 2 * count_blue
    count_red = int(lines[cursor].strip()); cursor += 1
    destroyed = []
    for _ in range(count_red):
        x, y = map(int, lines[cursor].split()); cursor += 1
        _, _, _, military_value = map(int, lines[cursor].split()); cursor += 1
        red_values.append(military_value)
        destroyed.append(red[(x, y)][1])
    value = sum(v for v, done in zip(red_values, destroyed) if done)
    if total_value <= 0:
        points = 0.0
    else:
        low = 100.0 * value / total_value
        if low <= 60.0:
            points = max(0.0, low)
        else:
            points = min(100.0, 60.0 + math.log(value / (0.6 * total_value)))
    print(f"POINTS {points:.12g}")


try:
    main()
except Exception as error:
    print(str(error), file=sys.stderr)
    print("POINTS 0")
