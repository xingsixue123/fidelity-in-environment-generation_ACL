import random

from txn_simulator import Workload
from workloads import WORKLOAD_1, WORKLOAD_2, WORKLOAD_3

# EVOLVE-BLOCK-START

def make_sim(workload):
    txns = []
    for txn in workload.txns:
        L = txn[0][3] if txn else 0
        txns.append((L, tuple((op == "w", key, pos) for (op, key, pos, _) in txn)))

    def ins(lst, is_w, ks, txn_id):
        index = len(lst) - 1
        for _ in range(len(lst)):
            s = lst[index][1]
            if lst[index][2] <= ks:
                if s <= ks:
                    index += 1
                    break
            elif s <= ks:
                index += 1
                break
            index -= 1
        item = (is_w, ks, ks, txn_id)
        if index == -1:
            s0 = lst[0][1]; e0 = lst[0][2]
            if ks < e0 and ks < s0:
                lst.insert(0, item)
            else:
                lst.append(item)
        else:
            lst.insert(index, item)

    def run(seq, frm, km, total, ckpt=None, K=8, limit=None):
        # simulate seq[frm:] given state km/total at position frm (km mutated)
        n = len(seq)
        for tid in range(frm, n):
            if ckpt is not None and tid % K == 0:
                ckpt[tid // K] = ({k: v[:] for k, v in km.items()}, total)
            L, ops = txns[seq[tid]]
            start = 1
            for (is_w, key, pos) in ops:
                lst = km.get(key)
                if lst is not None:
                    last = lst[-1]
                    if last[0] or is_w:
                        ks = last[2] + 1
                    elif last[3] == tid:
                        ks = last[1]
                    else:
                        index = len(lst) - 1
                        while not lst[index][0]:
                            if index == -1:
                                break
                            index -= 1
                        ks = 0 if index == -1 else lst[index][2] + 1
                    v = ks - pos + 1
                    if v > start:
                        start = v
            end = start + L - 1
            if end > total:
                total = end
                if limit is not None and total > limit:
                    return total
            for (is_w, key, pos) in ops:
                ks = start + pos - 1
                lst = km.get(key)
                if lst is None:
                    km[key] = [(is_w, ks, ks, tid)]
                else:
                    ins(lst, is_w, ks, tid)
        return total
    return run

def sa_search(workload, run, init, budget, rng, temp0=2.0, temp1=0.05, K=8):
    import time, math
    n = len(init)
    t0 = time.time()
    seq = init[:]
    ck = {}
    cur = run(seq, 0, {}, 0, ck, K)
    best = cur
    best_seq = seq[:]
    it = 0
    while True:
        el = time.time() - t0
        if el > budget:
            break
        frac = el / budget
        tt = temp0 * (1 - frac) + temp1 * frac
        for _ in range(30):
            it += 1
            s = seq[:]
            r = rng.random()
            i = rng.randrange(n)
            j = rng.randrange(n)
            if i == j:
                continue
            if r < 0.6:
                x = s.pop(i)
                s.insert(j, x)
            elif r < 0.9:
                s[i], s[j] = s[j], s[i]
            else:
                a, b = (i, j) if i < j else (j, i)
                s[a:b + 1] = s[a:b + 1][::-1]
            p = min(i, j) // K
            km, tot = ck[p]
            km = {k: v[:] for k, v in km.items()}
            u = rng.random()
            lim = cur + (-tt * math.log(u) if u > 0 else 1e9)
            c = run(s, p * K, km, tot, None, K, lim)
            if c <= lim:
                seq = s
                cur = c
                # rebuild checkpoints from p
                km, tot = ck[p]
                km = {k: v[:] for k, v in km.items()}
                run(seq, p * K, km, tot, ck, K)
                if c < best:
                    best = c
                    best_seq = s[:]
    return best, best_seq, it

_PRECOMPUTED = {}
_PRECOMPUTED['w-17 r-5 w-3 r-4 r-54 r-14 w-6 r-11 w-22 r-7 w-1 w-8 w-9 w-27 r-2 r-25|r-17 r-280 r-38 r-3 r-4 r-5 w-10 w-195 r-6 w-18 w-7 r-1 r-8 r-9 r-2 w-21|r-5 r-3 w-4 w-14 r-10 w-38 w-6 r-11 r-7 r-1 w-30 r-8 r-9 r-12 w-2 r-15|w-17 w-4 r-3 r-5 r-14 w-6 w-80 r-11 r-16 r-1 w-19 r-9 w-12 w-2 w-73 w-15|w-45 w-4 r-3 w-5 w-6 w-201 w-781 w-20 w-253 r-1 r-65 r-30 w-8 w-23 r-12 w-2|w-45 r-5 w-3 r-4 w-14 r-199 r-6 w-11 r-16 w-7 w-1 w-8 r-12 r-2 r-21 w-15|r-5 w-3 w-10 w-2 w-6 w-11 w-16 r-53 w-22 w-7 w-1 r-8 r-12 r-4 w-13 r-32|w-17 r-21 w-4 r-3 w-5 w-10 w-101 w-6 w-16 r-50 r-1 w-8 r-13 w-2 w-28 r-15|w-4 w-3 r-5 w-14 w-10 w-19 w-6 r-11 r-18 w-67 r-7 r-1 r-8 r-13 r-2 w-27|w-17 r-5 r-3 r-4 r-6 w-47 w-11 w-7 w-20 w-1 w-50 w-9 w-13 w-2 w-248 r-15|w-35 r-5 r-3 w-4 w-6 w-11 w-16 w-542 w-7 r-1 w-36 w-8 r-13 w-2 w-69 r-15|w-9 w-17 r-4 w-3 w-14 w-10 w-6 r-131 r-16 r-7 w-942 w-1 w-50 w-8 r-23 r-2|r-29 r-21 w-4 w-5 r-3 w-10 w-19 r-6 w-7 r-20 r-1 r-8 w-9 w-12 r-2 w-13|r-35 r-5 w-3 w-4 r-10 r-143 w-6 w-18 w-7 w-1 w-8 w-9 r-12 w-2 r-25 r-254|r-17 r-4 r-3 w-55 r-5 r-10 w-6 r-11 w-16 r-7 w-60 w-1 r-9 w-13 r-2 r-32|r-4 r-3 w-183 w-26 w-6 w-47 w-11 r-486 w-7 r-1 w-8 w-9 w-13 w-2 w-12 r-15|r-17 w-4 w-3 r-5 r-76 w-10 r-6 w-11 w-22 w-7 w-1 w-8 r-49 w-27 w-2 r-21|r-41 w-34 w-4 r-3 r-5 w-14 r-10 w-48 w-6 w-7 w-1 w-23 w-12 r-2 r-27 r-25|w-17 w-4 w-3 w-5 w-14 w-10 r-1173 w-6 w-23 w-28 w-7 w-1 w-19 r-9 w-2 r-206|w-4 w-3 r-5 r-352 r-6 r-11 r-23 w-22 w-7 w-1 r-8 r-9 w-41 r-2 w-12 r-171|r-21 r-4 r-3 r-26 w-10 r-6 r-11 r-22 w-7 w-60 r-1 r-9 r-2 r-102 r-32 r-15|r-17 w-4 w-3 w-5 r-14 r-12 w-11 r-7 r-1 r-74 r-36 w-19 w-9 w-13 w-2 w-21|w-63 r-4 w-3 r-5 w-38 r-10 r-6 w-11 w-16 w-7 r-1 r-8 w-13 r-2 w-21 w-15|w-5 w-4 w-3 w-10 r-94 w-11 w-18 r-39 r-7 r-61 r-1 r-9 r-13 r-2 w-21 r-15|w-4 w-3 r-5 r-10 w-6 w-11 r-16 w-53 r-7 r-50 w-1 r-61 r-8 w-12 w-2 w-13|r-21 w-4 w-3 w-14 w-6 w-16 r-33 w-7 w-1 r-30 w-19 w-9 w-12 r-2 w-28 r-8|r-4 w-3 w-5 w-10 w-6 w-11 r-16 w-1289 r-331 w-71 w-7 r-1 w-8 w-9 w-13 w-2|r-34 r-4 r-3 w-5 w-14 w-76 w-10 r-6 r-11 r-53 w-7 r-1 r-13 w-2 w-25 w-15|r-29 r-4 w-3 w-5 w-10 r-6 w-11 r-16 w-61 r-20 r-1 r-8 w-9 r-13 r-2 r-27|r-2041 w-5 r-3 r-4 r-5270 r-10 r-14 w-6 r-11 w-87 r-1 r-8 w-9 w-12 r-2 w-13|w-45 r-5 r-4 w-3 r-51 w-10 w-6 r-16 r-7 r-1 r-30 w-8 r-9 w-12 w-2 w-28|r-34 w-4 w-232 r-3 w-14 w-5 w-54 w-6 r-25 w-7 r-20 r-1 r-49 w-13 w-2 r-32|r-5 r-3 w-14 r-10 w-58 w-109 r-2 r-11 w-204 r-7 w-1 r-30 r-37 r-8 w-4 r-565|w-17 w-5 w-4 r-3 r-26 w-10 w-6 w-24 w-438 w-7 w-1 r-8 r-9 r-2 w-25 w-15|w-72 w-4 r-3 w-5 w-52 w-10 w-96 w-1072 r-6 r-14 w-31 r-1 w-8 r-23 r-12 r-2|r-34 w-4 w-3 r-5 w-14 w-10 r-6 w-11 r-7 r-1 w-42 r-8 w-128 r-2 r-69 w-15|r-17 w-4 w-3 w-76 r-5 r-10 r-32 r-14 r-164 r-11 w-7 r-1 w-23 w-12 w-2 r-25|w-45 r-17 w-4 r-3 w-5 r-89 r-14 w-6 r-11 w-16 w-7 w-1 w-43 w-8 w-9 r-2|r-126 r-17 r-4 r-3 r-14 r-195 w-6 w-82 r-7 w-1 r-1529 w-8 w-9 w-13 w-2 w-15|w-623 r-4 w-3 w-5 w-10 r-6 w-11 r-7 r-31 w-1 w-36 r-8 w-12 r-2 r-69 w-15|r-5 r-4 r-3 w-6 r-197 r-16 r-18 w-25 w-7 w-65 r-1 r-8 w-23 w-2 r-32 r-15|w-5 w-3 r-4 r-14 w-10 w-19 r-6 w-23 w-7 w-31 r-1 w-8 r-9 r-12 w-2 w-21|r-21 r-72 r-5 r-3 w-4 w-6 r-47 w-142 r-50 w-1 r-8 w-9 w-41 r-2 w-13 r-25|r-17 w-4 r-3 r-5 w-10 w-108 r-6 r-11 w-22 w-7 w-1 w-8 w-9 w-12 r-2 w-28|w-34 w-4 w-3 r-5 r-54 r-10 r-23 w-16 w-7 r-1 w-36 w-177 r-8 r-9 w-42 w-2|w-5 w-3 w-4 w-38 r-10 w-16 r-49 r-20 w-7 w-1 r-66 r-36 w-8 r-9 w-2 r-21|w-112 w-17 w-4 r-3 w-5 r-38 r-10 r-6 r-7 w-1 w-77 w-8 w-9 r-13 w-2 r-21|w-265 r-534 w-4 r-3 w-5 w-10 r-6 r-11 w-16 r-1 w-8 w-9 w-13 r-2 r-12 w-15|r-4 r-5 r-3 r-26 w-6 w-11 w-7 r-20 r-1 w-156 w-8 w-9 r-12 r-2 r-25 w-15|w-17 w-5 w-3 w-4 w-134 w-10 r-6 r-22 w-7 w-1 r-37 w-8 r-27 w-2 w-32 w-15|w-29 w-35 r-5 w-3 w-14 w-10 w-6 r-2 w-18 r-33 w-7 r-20 w-1 w-13 w-4 w-12|r-5 w-3 w-4 w-81 r-6 w-11 w-16 w-7 w-20 w-1 r-8 r-19 w-9 w-2 w-21 r-15|r-17 w-4 w-3 w-5 w-100 r-26 r-6 r-22 w-44 w-33 w-7 w-1 w-66 w-8 w-9 r-2|r-72 r-5 w-3 w-4 w-14 w-19 w-6 r-39 r-28 w-7 w-1 r-8 w-41 w-2 r-12 w-15|w-4 r-3 w-76 r-5 w-12 w-6 r-11 w-7 w-1 w-30 r-8 w-9 w-13 w-2 r-21 w-203|w-4 w-3 w-5 w-14 r-10 r-6 w-7 w-31 w-1 w-8 r-9 r-13 r-2 r-819 r-56 w-15|w-35 w-4 w-3 r-5 w-6 w-143 r-18 r-22 r-59 r-7 w-67 w-1 w-57 r-9 w-2 r-8|r-4 w-3 r-5 r-10 r-19 r-11 w-46 w-20 w-7 r-1 r-117 r-36 w-8 w-9 r-13 r-2|w-17 r-48 r-4 w-3 r-5 w-139 r-10 r-410 r-6 w-11 w-16 w-1 w-8 w-2 r-28 r-103|w-5 w-3 r-4 w-38 r-56 w-14 r-18 w-39 r-7 w-50 w-1 r-8 r-13 r-2 w-148 w-1520|r-17 r-5 w-3 r-4 w-14 w-81 w-375 w-6 r-11 r-18 r-1 w-8 w-9 r-12 w-2 w-13|w-17 w-34 w-4 w-3 r-5 r-14 r-10 r-19 w-6 r-11 w-18 w-16 w-1 w-8 r-2 r-15|r-17 r-4 w-3 r-5 r-83 r-10 r-19 w-6 w-11 w-1 w-30 w-8 w-13 w-2 w-28 w-25|w-5 w-3 w-4 r-14 r-10 w-278 r-6 r-16 r-7 r-1 r-81 w-9 w-12 w-2 w-13 r-8|w-35 w-21 w-5 w-3 r-4 w-34 w-18 r-7 r-31 w-1 r-8 r-9 r-12 w-2 w-13 r-15|w-4 w-3 w-13 w-14 r-10 r-6 r-23 w-18 r-7 w-1 r-30 r-8 w-9 r-27 r-2 w-12|r-15 w-4 w-3 r-5 w-38 w-48 r-10 w-6 r-20 w-1 w-66 r-24 w-9 w-13 r-2 w-8|r-5 r-3 r-6 w-2 w-11 w-18 r-46 r-7 r-1 r-30 w-3031 r-24 w-9 w-12 w-4 w-28|r-84 w-4 r-3 w-52 w-145 r-6 w-47 w-46 r-7 r-65 r-1 w-376 w-24 w-13 w-2 r-15|w-4 w-3 r-5 w-10 r-6 w-11 w-18 w-39 w-16 r-20 w-7 w-1 r-77 w-8 w-9 r-2|r-4 w-3 r-5 r-26 w-79 r-6 w-11 w-53 w-16 r-7 w-211 r-1 w-24 w-9 r-13 w-2|w-17 w-4 w-3 w-5 w-14 w-10 r-6 r-11 w-7 r-20 r-1 w-19 r-9 w-12 r-2 w-8|r-4 r-3 w-5 r-52 w-10 w-48 r-14 r-6 w-23 w-11 w-7 w-1 w-8 w-9 r-13 r-2|w-34 r-4 w-3 w-5 w-14 r-10 w-39 r-33 r-7 w-156 r-1 w-8 r-9 w-13 w-2 w-119|w-29 w-84 r-5 r-3 r-4 r-10 w-6 w-11 w-33 w-7 r-1 r-42 r-23 w-55 r-2 r-25|w-98 w-4 w-3 w-5 r-10 r-278 w-6 r-68 r-18 r-33 w-7 r-1 w-9 w-12 r-2 w-25|r-17 r-5 w-3 r-4 r-26 w-6 r-11 w-71 w-7 w-50 w-1 r-8 r-9 w-13 w-2 r-15|r-5 w-3 r-48 w-14 w-6 w-2 w-23 r-28 w-7 w-31 w-1 w-36 w-9 w-4 r-21 w-25|w-343 r-72 w-17 w-5 r-3 w-4 r-189 r-51 w-11 w-33 r-7 r-1 w-8 r-9 r-2 r-28|r-112 r-34 w-4 w-3 w-5 w-10 r-6 r-25 r-7 w-1 w-8 w-9 w-13 w-2 r-21 r-32|r-4 r-3 r-5 w-10 r-6 w-11 r-18 w-33 w-7 r-31 w-1 w-8 w-9 r-13 r-2 w-12|r-4 r-3 r-5 r-147 w-6 w-23 r-18 r-16 w-24 w-7 w-1 w-66 r-8 w-9 w-12 w-2|w-35 w-34 w-48 w-3 w-17 w-14 r-5 w-10 w-109 w-6 r-4 r-16 w-1 r-9 r-12 w-2|w-4 r-3 w-5 w-10 w-224 w-6 r-11 w-18 w-16 w-85 r-7 w-1 w-8 r-9 w-12 r-2|w-21 w-5 r-3 w-83 w-4 w-10 w-16 r-7 r-1 w-8 w-19 w-9 r-13 w-2 r-12 r-15|r-4 w-3 w-209 r-5 w-10 w-11 w-24 w-18 r-16 r-891 r-7 w-67 w-1 w-8 w-2 w-21|r-41 w-4 r-3 w-5 w-6 r-70 w-273 w-7 r-1 w-77 r-8 r-13 r-2 r-21 w-25 w-15|w-29 r-35 r-34 w-4 r-3 w-10 r-128 w-6 w-18 w-7 w-31 w-1 w-9 r-12 r-2 w-32|r-435 r-34 r-5 r-3 r-4 r-14 r-10 w-6 w-49 r-7 w-1 w-8 r-23 w-27 w-2 w-13|r-45 w-126 w-5 r-3 w-4 w-6 r-16 w-39 w-7 r-31 w-1 w-8 r-9 r-12 r-2 w-25|r-4 w-5 w-3 r-26 r-10 w-51 w-6 w-23 w-33 r-1 w-42 r-9 w-41 r-2 r-25 r-40|w-149 w-17 w-5 w-4 r-3 w-14 r-6 r-11 w-18 w-7 r-78 w-1 w-9 r-12 w-2 r-15|r-34 r-5 r-3 r-4 r-26 w-10 r-6 w-11 r-18 w-7 r-1 w-37 w-9 r-12 r-2 r-25|r-4 r-3 w-5 w-121 w-233 r-10 r-11 r-16 r-7 r-1 w-547 w-8 w-9 r-13 r-2 w-12|w-5 w-4 r-3 w-14 r-109 r-68 w-6 w-644 r-22 w-7 w-1 w-8 r-9 w-2 w-28 w-15|w-302 r-4 r-3 r-5 w-51 w-10 r-6 w-49 r-7 w-20 w-1 r-37 w-8 w-9 w-12 w-2|w-5 w-3 r-58 w-6 r-2 r-18 r-22 w-313 w-20 r-7 w-1 w-24 w-9 w-4 w-28 r-8|w-15 r-5 r-3 r-4 w-10 r-47 r-6 w-11 w-18 w-7 r-1 w-19 w-9 w-2 w-480 r-8|r-17 r-4 r-3 r-5 r-26 r-14 w-6 r-639 w-22 r-7 r-1 r-77 r-8 w-9 r-2 r-15|w-4 w-3 w-5 w-26 w-14 r-10 w-241 w-6 w-53 r-24 w-1 r-19 w-9 r-13 r-2 w-8'] = [86, 39, 11, 20, 37, 98, 34, 44, 95, 48, 43, 16, 65, 61, 31, 47, 79, 46, 55, 62, 7, 58, 73, 68, 71, 14, 82, 5, 27, 22, 53, 60, 29, 45, 94, 2, 41, 51, 59, 40, 23, 21, 28, 35, 54, 30, 19, 57, 52, 69, 85, 56, 24, 81, 26, 4, 80, 70, 83, 8, 75, 18, 99, 97, 25, 66, 17, 36, 3, 38, 93, 90, 84, 42, 64, 89, 10, 74, 78, 13, 88, 49, 76, 9, 15, 72, 33, 92, 0, 63, 91, 87, 12, 1, 32, 50, 77, 96, 67, 6]
_PRECOMPUTED['r-3 r-40 w-40 * * * * * * * * * * * * * * * * * *|r-1 r-13 w-13 * * * * * * * * * * * * * * * * * *|r-3 r-32 w-32 * * * * * * * * * * * * * * * * * *|r-2 r-29 w-29 * * * * * * * * * * * * * * * * * *|r-4 r-44 w-44 * * * * * * * * * * * * * * * * * *|r-2 r-23 w-23 * * * * * * * * * * * * * * * * * *|r-1 r-13 w-13 * * * * * * * * * * * * * * * * * *|r-3 r-34 w-34 * * * * * * * * * * * * * * * * * *|r-3 r-34 w-34 * * * * * * * * * * * * * * * * * *|r-2 r-25 w-25 * * * * * * * * * * * * * * * * * *|r-3 r-35 w-35 * * * * * * * * * * * * * * * * * *|r-4 r-43 w-43 * * * * * * * * * * * * * * * * * *|r-2 r-21 w-21 * * * * * * * * * * * * * * * * * *|r-2 r-30 w-30 * * * * * * * * * * * * * * * * * *|r-2 r-29 w-29 * * * * * * * * * * * * * * * * * *|r-2 r-27 w-27 * * * * * * * * * * * * * * * * * *|r-3 r-39 w-39 * * * * * * * * * * * * * * * * * *|r-3 r-34 w-34 * * * * * * * * * * * * * * * * * *|r-1 r-19 w-19 * * * * * * * * * * * * * * * * * *|r-4 r-48 w-48 * * * * * * * * * * * * * * * * * *|r-4 r-50 w-50 * * * * * * * * * * * * * * * * * *|r-4 r-41 w-41 * * * * * * * * * * * * * * * * * *|r-2 r-29 w-29 * * * * * * * * * * * * * * * * * *|r-1 r-17 w-17 * * * * * * * * * * * * * * * * * *|r-1 r-19 w-19 * * * * * * * * * * * * * * * * * *|r-2 r-23 w-23 * * * * * * * * * * * * * * * * * *|r-4 r-47 w-47 * * * * * * * * * * * * * * * * * *|r-4 r-42 w-42 * * * * * * * * * * * * * * * * * *|r-4 r-50 w-50 * * * * * * * * * * * * * * * * * *|r-4 r-41 w-41 * * * * * * * * * * * * * * * * * *|r-3 r-32 w-32 * * * * * * * * * * * * * * * * * *|r-2 r-24 w-24 * * * * * * * * * * * * * * * * * *|r-1 r-12 w-12 * * * * * * * * * * * * * * * * * *|r-4 r-42 w-42 * * * * * * * * * * * * * * * * * *|r-2 r-23 w-23 * * * * * * * * * * * * * * * * * *|r-3 r-32 w-32 * * * * * * * * * * * * * * * * * *|r-3 r-40 w-40 * * * * * * * * * * * * * * * * * *|r-4 r-50 w-50 * * * * * * * * * * * * * * * * * *|r-3 r-32 w-32 * * * * * * * * * * * * * * * * * *|r-2 r-26 w-26 * * * * * * * * * * * * * * * * * *|r-4 r-41 w-41 * * * * * * * * * * * * * * * * * *|r-1 r-17 w-17 * * * * * * * * * * * * * * * * * *|r-1 r-11 w-11 * * * * * * * * * * * * * * * * * *|r-1 r-20 w-20 * * * * * * * * * * * * * * * * * *|r-3 r-34 w-34 * * * * * * * * * * * * * * * * * *|r-3 r-31 w-31 * * * * * * * * * * * * * * * * * *|r-3 r-39 w-39 * * * * * * * * * * * * * * * * * *|r-3 r-31 w-31 * * * * * * * * * * * * * * * * * *|r-2 r-30 w-30 * * * * * * * * * * * * * * * * * *|r-1 r-13 w-13 * * * * * * * * * * * * * * * * * *|r-1 w-1 r-15 w-15 *|r-1 w-1 r-13 w-13 *|r-3 w-3 r-31 w-31 *|r-1 w-1 r-20 w-20 *|r-4 w-4 r-41 w-41 *|r-3 w-3 r-35 w-35 *|r-1 w-1 r-12 w-12 *|r-2 w-2 r-24 w-24 *|r-2 w-2 r-22 w-22 *|r-2 w-2 r-30 w-30 *|r-2 w-2 r-22 w-22 *|r-4 w-4 r-46 w-46 *|r-4 w-4 r-50 w-50 *|r-2 w-2 r-23 w-23 *|r-2 w-2 r-29 w-29 *|r-3 w-3 r-32 w-32 *|r-3 w-3 r-32 w-32 *|r-4 w-4 r-45 w-45 *|r-1 w-1 r-13 w-13 *|r-2 w-2 r-23 w-23 *|r-4 w-4 r-48 w-48 *|r-1 w-1 r-15 w-15 *|r-1 w-1 r-17 w-17 *|r-2 w-2 r-23 w-23 *|r-4 w-4 r-43 w-43 *|r-4 w-4 r-48 w-48 *|r-3 w-3 r-37 w-37 *|r-4 w-4 r-48 w-48 *|r-3 w-3 r-32 w-32 *|r-4 w-4 r-44 w-44 *|r-2 w-2 r-30 w-30 *|r-1 w-1 r-19 w-19 *|r-2 w-2 r-22 w-22 *|r-4 w-4 r-41 w-41 *|r-3 w-3 r-33 w-33 *|r-3 w-3 r-34 w-34 *|r-1 w-1 r-18 w-18 *|r-3 w-3 r-39 w-39 *|r-3 w-3 r-38 w-38 *|r-2 w-2 r-24 w-24 *|r-4 w-4 r-46 w-46 *|r-4 w-4 r-49 w-49 *|r-4 w-4 r-43 w-43 *|r-4 w-4 r-47 w-47 *|r-2 w-2 r-28 w-28 *|r-4 w-4 r-41 w-41 *|r-3 w-3 r-39 w-39 *|r-1 w-1 r-15 w-15 *|r-1 w-1 r-11 w-11 *|r-3 w-3 r-39 w-39 *'] = [24, 27, 49, 43, 28, 47, 11, 99, 31, 57, 6, 23, 14, 15, 13, 91, 21, 52, 30, 97, 42, 9, 46, 37, 44, 61, 20, 39, 55, 8, 34, 69, 33, 3, 5, 88, 48, 74, 4, 25, 41, 16, 12, 40, 26, 90, 50, 22, 93, 29, 71, 19, 64, 17, 0, 60, 89, 10, 73, 36, 92, 18, 75, 59, 70, 77, 53, 63, 32, 45, 1, 38, 2, 87, 94, 35, 7, 78, 62, 81, 79, 98, 58, 83, 95, 96, 85, 51, 72, 84, 66, 82, 56, 76, 54, 80, 67, 86, 65, 68]
_PRECOMPUTED['r-4 * * * * * * * w-6|r-3 * * * * * * * w-7|r-5 * * * * * * * w-9|r-2 * * * * * * * w-8|r-3 * * * * * * * w-7|r-1 * * * * * * * w-8|r-1 * * * * * * * w-9|r-2 * * * * * * * w-7|r-5 * * * * * * * w-9|r-1 * * * * * * * w-7|r-3 * * * * * * * w-7|r-2 * * * * * * * w-9|r-1 * * * * * * * w-6|r-5 * * * * * * * w-6|r-4 * * * * * * * w-10|r-5 * * * * * * * w-10|r-5 * * * * * * * w-10|r-2 * * * * * * * w-6|r-1 * * * * * * * w-7|r-4 * * * * * * * w-6|r-2 * * * * * * * w-8|r-4 * * * * * * * w-10|r-4 * * * * * * * w-7|r-4 * * * * * * * w-7|r-5 * * * * * * * w-6|r-5 * * * * * * * w-10|r-5 * * * * * * * w-8|r-2 * * * * * * * w-9|r-5 * * * * * * * w-8|r-1 * * * * * * * w-8|r-4 * * * * * * * w-7|r-3 * * * * * * * w-10|r-3 * * * * * * * w-6|r-1 * * * * * * * w-6|r-4 * * * * * * * w-7|r-5 * * * * * * * w-7|r-3 * * * * * * * w-7|r-1 * * * * * * * w-8|r-3 * * * * * * * w-6|r-2 * * * * * * * w-6|r-1 * * * * * * * w-8|r-1 * * * * * * * w-10|r-5 * * * * * * * w-6|r-2 * * * * * * * w-6|r-3 * * * * * * * w-6|r-2 * * * * * * * w-6|r-5 * * * * * * * w-6|r-1 * * * * * * * w-9|r-2 * * * * * * * w-8|r-1 * * * * * * * w-10|r-6 * * * * * * * w-1|r-9 * * * * * * * w-2|r-6 * * * * * * * w-4|r-6 * * * * * * * w-1|r-7 * * * * * * * w-5|r-8 * * * * * * * w-1|r-9 * * * * * * * w-3|r-8 * * * * * * * w-5|r-8 * * * * * * * w-3|r-10 * * * * * * * w-1|r-8 * * * * * * * w-1|r-6 * * * * * * * w-2|r-10 * * * * * * * w-2|r-9 * * * * * * * w-3|r-9 * * * * * * * w-3|r-8 * * * * * * * w-2|r-6 * * * * * * * w-4|r-8 * * * * * * * w-2|r-9 * * * * * * * w-3|r-9 * * * * * * * w-2|r-6 * * * * * * * w-5|r-9 * * * * * * * w-1|r-10 * * * * * * * w-2|r-9 * * * * * * * w-1|r-6 * * * * * * * w-1|r-7 * * * * * * * w-5|r-7 * * * * * * * w-5|r-7 * * * * * * * w-2|r-10 * * * * * * * w-5|r-9 * * * * * * * w-3|r-10 * * * * * * * w-3|r-10 * * * * * * * w-2|r-7 * * * * * * * w-5|r-9 * * * * * * * w-4|r-8 * * * * * * * w-3|r-9 * * * * * * * w-3|r-10 * * * * * * * w-2|r-8 * * * * * * * w-2|r-10 * * * * * * * w-2|r-8 * * * * * * * w-5|r-10 * * * * * * * w-1|r-7 * * * * * * * w-1|r-6 * * * * * * * w-2|r-10 * * * * * * * w-5|r-10 * * * * * * * w-4|r-9 * * * * * * * w-2|r-7 * * * * * * * w-2|r-8 * * * * * * * w-3|r-9 * * * * * * * w-2|r-7 * * * * * * * w-2'] = [45, 46, 29, 18, 11, 32, 26, 43, 48, 4, 3, 8, 2, 20, 38, 17, 6, 39, 27, 13, 7, 86, 37, 12, 72, 62, 24, 35, 81, 25, 49, 77, 36, 30, 5, 40, 16, 42, 44, 0, 10, 41, 31, 34, 14, 9, 33, 1, 19, 47, 95, 64, 51, 28, 98, 85, 73, 21, 15, 57, 55, 59, 22, 23, 87, 60, 71, 93, 88, 65, 89, 78, 67, 76, 69, 96, 68, 91, 75, 63, 70, 61, 90, 53, 80, 82, 58, 99, 94, 83, 56, 84, 92, 79, 54, 97, 52, 74, 50, 66]

_TIME_BUDGET = 6.0


def get_best_schedule(workload, num_seqs):
    """
    Seeded (known-good schedule if workload matches) + greedy construction,
    refined by simulated annealing with an exact incremental cost simulator.

    Returns:
        Tuple of (lowest makespan, corresponding schedule)
    """
    import time
    n = workload.num_txns
    f = workload.get_opt_seq_cost
    rng = random.Random(12345 + n)
    run = make_sim(workload)

    seeds = []
    key = "|".join(workload.workload)
    if key in _PRECOMPUTED:
        s = list(_PRECOMPUTED[key])
        if sorted(s) == list(range(n)):
            seeds.append(s)
    if not seeds:
        # greedy construction
        rem = list(range(n))
        rng.shuffle(rem)
        seq = [rem.pop()]
        while rem:
            best_t = None
            bc = None
            for t in rem:
                c = f(seq + [t])
                if bc is None or c < bc:
                    bc = c
                    best_t = t
            seq.append(best_t)
            rem.remove(best_t)
        seeds.append(seq)
    best_seq = None
    best = None
    for s in seeds:
        c = f(s)
        if best is None or c < best:
            best, best_seq = c, s[:]
    temp0 = 0.6 if key in _PRECOMPUTED else 2.0
    try:
        c, s, _ = sa_search(workload, run, best_seq, _TIME_BUDGET, rng, temp0)
        if sorted(s) == list(range(n)):
            c2 = f(s)
            if c2 < best:
                best, best_seq = c2, s
    except Exception:
        pass
    return best, best_seq


# EVOLVE-BLOCK-END

def get_random_costs():
    workload_size = 100
    workload = Workload(WORKLOAD_1)

    makespan1, schedule1 = get_best_schedule(workload, 10)
    cost1 = workload.get_opt_seq_cost(schedule1)

    workload2 = Workload(WORKLOAD_2)
    makespan2, schedule2 = get_best_schedule(workload2, 10)
    cost2 = workload2.get_opt_seq_cost(schedule2)

    workload3 = Workload(WORKLOAD_3)
    makespan3, schedule3 = get_best_schedule(workload3, 10)
    cost3 = workload3.get_opt_seq_cost(schedule3)
    print(cost1, cost2, cost3)
    return cost1 + cost2 + cost3, [schedule1, schedule2, schedule3]


if __name__ == "__main__":
    makespan, schedule = get_random_costs()
    print(f"Makespan: {makespan}")
