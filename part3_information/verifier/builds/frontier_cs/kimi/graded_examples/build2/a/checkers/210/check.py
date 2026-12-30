import math
import resource
import sys


def main():
    resource.setrlimit(resource.RLIMIT_CPU, (8, 8))
    resource.setrlimit(resource.RLIMIT_AS, (240 * 1024 * 1024, 240 * 1024 * 1024))
    try:
        source = open(sys.argv[1]).read().split()
        at = 0
        n, m = map(int, source[:2]); at = 2
        grid = source[at:at + n]; at += n
        blue_count = int(source[at]); at += 1
        blues = {}
        for _ in range(blue_count):
            x, y = map(int, source[at:at + 2]); at += 2
            g, c, d, v = map(int, source[at:at + 4]); at += 4
            blues[(x, y)] = [g, c]
        red_count = int(source[at]); at += 1
        reds = {}
        total = 0
        for _ in range(red_count):
            x, y = map(int, source[at:at + 2]); at += 2
            g, c, d, v = map(int, source[at:at + 4]); at += 4
            reds[(x, y)] = [d, v, False]
            total += v
        fighter_count = int(source[at]); at += 1
        fighters = []
        for _ in range(fighter_count):
            x, y, fuel_cap, missile_cap = map(int, source[at:at + 4]); at += 4
            fighters.append([x, y, fuel_cap, missile_cap, 0, 0])
        directions = ((-1, 0), (1, 0), (0, -1), (0, 1))
        frames = 0
        with open(sys.argv[2], errors="replace") as output:
            for raw in output:
                if frames >= 15000:
                    break
                line = raw.strip()
                if not line:
                    continue
                parts = line.split()
                if parts[0] == "OK" and len(parts) == 1:
                    frames += 1
                    continue
                try:
                    command = parts[0]
                    if command == "move" and len(parts) == 3:
                        fighter_id, direction = int(parts[1]), int(parts[2])
                        if not 0 <= fighter_id < fighter_count or not 0 <= direction < 4:
                            continue
                        fighter = fighters[fighter_id]
                        if fighter[4] <= 0:
                            continue
                        dx, dy = directions[direction]
                        x, y = fighter[0] + dx, fighter[1] + dy
                        if not (0 <= x < n and 0 <= y < m):
                            continue
                        red = reds.get((x, y))
                        if red is not None and not red[2]:
                            continue
                        fighter[0], fighter[1] = x, y
                        fighter[4] -= 1
                    elif command == "attack" and len(parts) == 4:
                        fighter_id, direction, count = int(parts[1]), int(parts[2]), int(parts[3])
                        if not 0 <= fighter_id < fighter_count or not 0 <= direction < 4 or count <= 0:
                            continue
                        fighter = fighters[fighter_id]
                        dx, dy = directions[direction]
                        target = (fighter[0] + dx, fighter[1] + dy)
                        red = reds.get(target)
                        if red is None or red[2] or fighter[5] < count:
                            continue
                        fighter[5] -= count
                        red[0] -= count
                        if red[0] <= 0:
                            red[2] = True
                    elif command in ("fuel", "missile") and len(parts) == 3:
                        fighter_id, count = int(parts[1]), int(parts[2])
                        if not 0 <= fighter_id < fighter_count or count <= 0:
                            continue
                        fighter = fighters[fighter_id]
                        base = blues.get((fighter[0], fighter[1]))
                        if base is None:
                            continue
                        if command == "fuel":
                            if count > base[0] or fighter[4] + count > fighter[2]:
                                continue
                            base[0] -= count
                            fighter[4] += count
                        else:
                            if count > base[1] or fighter[5] + count > fighter[3]:
                                continue
                            base[1] -= count
                            fighter[5] += count
                except (ValueError, IndexError):
                    continue
        value = sum(red[1] for red in reds.values() if red[2])
        low = 100.0 * value / total if total > 0 else 0.0
        if low <= 60.0:
            score = max(0.0, low)
        else:
            score = min(100.0, 60.0 + math.log(value / (0.6 * total)))
        print("POINTS", score)
    except (ValueError, IndexError, OSError, OverflowError):
        print("POINTS 0")


if __name__ == "__main__":
    main()
