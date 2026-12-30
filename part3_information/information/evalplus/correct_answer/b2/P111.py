def histogram(test):
    counts = {}
    for ch in test.split():
        counts[ch] = counts.get(ch, 0) + 1
    if not counts:
        return {}
    max_count = max(counts.values())
    return {ch: c for ch, c in counts.items() if c == max_count}
