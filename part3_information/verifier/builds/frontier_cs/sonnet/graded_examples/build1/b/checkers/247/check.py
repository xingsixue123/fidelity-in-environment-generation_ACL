#!/usr/bin/env python3
# Checker for problem 247 (A_i <- A_j - 1, A_j <- A_i + 1).
# usage: check.py <input> <output> <reference>
# reference file: "No" if the instance is infeasible, otherwise the integer m_std (>=0).
# If the reference is missing/unparsable, feasibility is decided by the sum condition (N>=3) and
# any valid sequence is scored as m == m_std (60 points).
import sys, math

def finish(p):
    p = max(0.0, min(100.0, p))
    print("POINTS %.6f" % p)
    sys.exit(0)

def fail(msg):
    print("invalid:", msg)
    finish(0.0)

def main():
    if len(sys.argv) < 3:
        fail("usage")
    try:
        tin = open(sys.argv[1]).read().split()
        N = int(tin[0])
        A = [int(x) for x in tin[1:1 + N]]
        B = [int(x) for x in tin[1 + N:1 + 2 * N]]
    except Exception:
        fail("bad input")
    ref = None  # 'No' or int
    if len(sys.argv) >= 4:
        try:
            rt = open(sys.argv[3]).read().split()
            if rt:
                if rt[0].lower() == 'no':
                    ref = 'No'
                else:
                    ref = int(rt[0])
                    if ref < 0:
                        ref = None
        except Exception:
            ref = None
    if ref is None:
        # fall back: feasibility by sum (N >= 3), unknown m_std
        feasible = (sum(A) == sum(B)) and (N >= 3 or A == B)
        ref = 'No' if not feasible else -1
    try:
        with open(sys.argv[2], 'rb') as f:
            data = f.read(1 << 26)
    except Exception:
        fail("cannot open output")
    try:
        toks = data.decode('ascii', errors='replace').split()
    except Exception:
        fail("undecodable output")
    if not toks:
        fail("empty output")
    head = toks[0]
    if head == 'No':
        if len(toks) != 1:
            fail("extra tokens after No")
        if ref == 'No':
            print("correct No")
            finish(100.0)
        fail("answered No but the goal is achievable")
    if head != 'Yes':
        fail("first token must be Yes or No")
    if ref == 'No':
        fail("answered Yes but the goal is not achievable")
    if len(toks) < 2:
        fail("missing M")
    try:
        if not toks[1].lstrip('+-').isdigit():
            fail("M is not an integer")
        M = int(toks[1])
    except ValueError:
        fail("M is not an integer")
    if M < 0:
        fail("negative M")
    if len(toks) != 2 + 2 * M:
        fail("token count does not match M")
    m_std = ref
    if m_std > 0 and M >= 2 * m_std:
        # valid or not, this earns 0 points; still verify cheaply only when small
        pass
    cur = list(A)
    for k in range(M):
        a = toks[2 + 2 * k]
        b = toks[3 + 2 * k]
        if not (a.lstrip('+-').isdigit() and b.lstrip('+-').isdigit()):
            fail("non-integer operation")
        i = int(a); j = int(b)
        if not (1 <= i < j <= N):
            fail("operation indices must satisfy 1 <= i < j <= N")
        x, y = cur[i - 1], cur[j - 1]
        cur[i - 1] = y - 1
        cur[j - 1] = x + 1
    if cur != B:
        fail("final sequence differs from B")
    if m_std == -1:
        print("valid M=%d (no reference)" % M)
        finish(60.0)
    if m_std == 0:
        print("valid M=%d m_std=0" % M)
        finish(100.0 if M == 0 else 0.0)
    if M == 0:
        finish(100.0)
    pl = 60.0 * max(0.0, (2.0 * m_std - M) / m_std)
    if pl <= 60.0:
        P = pl
    else:
        P = min(100.0, 60.0 + math.log(m_std / M))
    print("valid M=%d m_std=%d" % (M, m_std))
    finish(P)

try:
    main()
except SystemExit:
    raise
except BaseException as e:  # never crash: any unexpected problem is an invalid output
    print("invalid: internal error while checking (%s)" % type(e).__name__)
    print("POINTS 0.000000")
