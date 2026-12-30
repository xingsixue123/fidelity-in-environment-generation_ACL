// Problem 205: transform parenthesis sequence s1 into s2 with ops 1-4 (all produce p((A)B)(C)q) plus at most two
// "()" insertions (op 5) and two "()" removals (op 6).  Simulated exactly with an implicit treap that stores
// prefix-sum aggregates (so matching brackets and edits cost O(log n)).
//
// Every op 1-4 pattern decomposes uniquely given x (first '(' of the pattern), and the result is obtained by
// deleting/inserting single '(' characters:
//   op1 (((A)B)C)  : needs s[x..x+2]="(((" ; q=match(x+1) ; delete '(' at x, insert '(' after q
//   op2 ((A)(B)C)  : s[x]=s[x+1]='(' ; ac=match(x+1) ; s[ac+1]='(' ; q=match(ac+1) ; delete '(' at ac+1, insert '(' after q
//   op3 (A)((B)C)  : s[x]='(' ; ac=match(x) ; s[ac+1]=s[ac+2]='(' ; q=match(ac+2) ; delete ac+1,ac+2 ; insert '(' after x and after q
//   op4 (A)(B)(C)  : s[x]='(' ; ac=match(x) ; s[ac+1]='(' ; bc=match(ac+1) ; s[bc+1]='(' ; delete ac+1 ; insert '(' after x
#include "common.h"

static int Lc[1 << 19], Rc[1 << 19], SZ[1 << 19], SM[1 << 19], MN[1 << 19];
static unsigned PR[1 << 19];
static signed char VAL[1 << 19];
static int freeList[1 << 19], freeCnt = 0, nodeCnt = 0, root = 0;
static const int INF = 1 << 29;
static mt19937 rng(712367);

static inline void pull(int t) {
    int l = Lc[t], r = Rc[t];
    SZ[t] = SZ[l] + SZ[r] + 1;
    int sl = SM[l];
    SM[t] = sl + VAL[t] + SM[r];
    int m = sl + VAL[t];
    if (MN[l] < m) m = MN[l];
    if (r) { int c = sl + VAL[t] + MN[r]; if (c < m) m = c; }
    MN[t] = m;
}
static int newNode(int v) {
    int t = freeCnt ? freeList[--freeCnt] : ++nodeCnt;
    Lc[t] = Rc[t] = 0; PR[t] = rng(); VAL[t] = (signed char)v; pull(t);
    return t;
}
static void split(int t, int k, int& a, int& b) {   // first k elements -> a
    if (!t) { a = b = 0; return; }
    if (SZ[Lc[t]] >= k) { b = t; split(Lc[t], k, a, Lc[t]); pull(t); }
    else { a = t; split(Rc[t], k - SZ[Lc[t]] - 1, Rc[t], b); pull(t); }
}
static int merge(int a, int b) {
    if (!a) return b;
    if (!b) return a;
    if (PR[a] > PR[b]) { Rc[a] = merge(Rc[a], b); pull(a); return a; }
    Lc[b] = merge(a, Lc[b]); pull(b); return b;
}
static int len() { return SZ[root]; }
static int at(int i) {   // +1 for '(', -1 for ')', 0 if out of range
    if (i < 0 || i >= len()) return 0;
    int t = root;
    while (t) {
        int ls = SZ[Lc[t]];
        if (i < ls) t = Lc[t];
        else if (i == ls) return VAL[t];
        else { i -= ls + 1; t = Rc[t]; }
    }
    return 0;
}
static int prefBefore(int k) {
    int t = root, s = 0;
    while (t && k > 0) {
        int ls = SZ[Lc[t]];
        if (ls >= k) t = Lc[t];
        else { s += SM[Lc[t]] + VAL[t]; k -= ls + 1; t = Rc[t]; }
    }
    return s;
}
static int findFirst(int t, int off, int base, int p, int target) {
    if (!t) return -1;
    if (off + SZ[t] <= p) return -1;
    if (off >= p && base + MN[t] > target) return -1;
    int r = findFirst(Lc[t], off, base, p, target);
    if (r >= 0) return r;
    int idx = off + SZ[Lc[t]], b2 = base + SM[Lc[t]];
    if (idx >= p && b2 + VAL[t] <= target) return idx;
    return findFirst(Rc[t], idx + 1, b2 + VAL[t], p, target);
}
static int matchOf(int p) {   // s[p] must be '('
    int target = prefBefore(p);
    return findFirst(root, 0, 0, p + 1, target);
}
static void eraseAt(int i) {
    int a, b, c;
    split(root, i, a, b);
    split(b, 1, b, c);
    freeList[freeCnt++] = b;
    root = merge(a, c);
}
static void insertAt(int i, int v) {
    int a, b;
    split(root, i, a, b);
    root = merge(merge(a, newNode(v)), b);
}

static void run(int argc, char** argv) {
    Reader in; must_load(in, argv[1]);
    ll n; in.nextInt(n);
    string s1, s2;
    in.nextWord(s1); in.nextWord(s2);
    MN[0] = INF; SM[0] = 0; SZ[0] = 0;
    // build treap from s1 by successive merges
    for (char ch : s1) root = merge(root, newNode(ch == '(' ? 1 : -1));
    Reader out; load_output(out, argv[2]);
    ll Q;
    if (!out.nextInt(Q)) fail("missing Q");
    if (Q < 0 || Q > 3 * n) fail("Q out of range (must be 0..3n)");
    int c5 = 0, c6 = 0;
    for (ll k = 0; k < Q; k++) {
        ll op, x;
        if (!out.nextInt(op) || !out.nextInt(x)) fail("truncated operation list");
        if (op < 1 || op > 6) fail("operation id out of range");
        if (x < 0 || x > 2 * n + 4) fail("position out of range");
        int xi = (int)x;
        if (op == 5) {
            if (++c5 > 2) fail("op 5 used more than twice");
            if (xi > len()) fail("op 5 position beyond the string");
            insertAt(xi, 1); insertAt(xi + 1, -1);
        } else if (op == 6) {
            if (++c6 > 2) fail("op 6 used more than twice");
            if (at(xi) != 1 || at(xi + 1) != -1) fail("op 6 target is not \"()\"");
            eraseAt(xi + 1); eraseAt(xi);
        } else if (op == 1) {
            if (at(xi) != 1 || at(xi + 1) != 1 || at(xi + 2) != 1) fail("op 1 pattern not found");
            int q = matchOf(xi + 1);
            if (q < 0) fail("internal: unbalanced");
            insertAt(q + 1, 1); eraseAt(xi);
        } else if (op == 2) {
            if (at(xi) != 1 || at(xi + 1) != 1) fail("op 2 pattern not found");
            int ac = matchOf(xi + 1);
            if (ac < 0 || at(ac + 1) != 1) fail("op 2 pattern not found");
            int q = matchOf(ac + 1);
            if (q < 0) fail("internal: unbalanced");
            insertAt(q + 1, 1); eraseAt(ac + 1);
        } else if (op == 3) {
            if (at(xi) != 1) fail("op 3 pattern not found");
            int ac = matchOf(xi);
            if (ac < 0 || at(ac + 1) != 1 || at(ac + 2) != 1) fail("op 3 pattern not found");
            int q = matchOf(ac + 2);
            if (q < 0) fail("internal: unbalanced");
            insertAt(q + 1, 1); eraseAt(ac + 2); eraseAt(ac + 1); insertAt(xi + 1, 1);
        } else {
            if (at(xi) != 1) fail("op 4 pattern not found");
            int ac = matchOf(xi);
            if (ac < 0 || at(ac + 1) != 1) fail("op 4 pattern not found");
            int bc = matchOf(ac + 1);
            if (bc < 0 || at(bc + 1) != 1) fail("op 4 pattern not found");
            eraseAt(ac + 1); insertAt(xi + 1, 1);
        }
    }
    if (!out.atEnd()) fail("extra tokens after the operation list");
    // compare final string with s2
    if (len() != (int)s2.size()) fail("final length differs from s2");
    {
        vector<int> st; int t = root, idx = 0;
        while (t || !st.empty()) {
            while (t) { st.push_back(t); t = Lc[t]; }
            t = st.back(); st.pop_back();
            if ((VAL[t] == 1) != (s2[idx] == '(')) fail("final sequence differs from s2");
            idx++;
            t = Rc[t];
        }
    }
    double P;
    if (Q == 0) P = 100;
    else {
        double Plow = 60.0 * max(0.0, (3.0 * n - Q) / (1.1 * n));
        P = score_min_ratio((double)Q, 1.9 * n, Plow);
    }
    printf("n=%lld Q=%lld ratio=%.4f\n", n, Q, (double)Q / n);
    emit_points(P);
}
CHECKER_MAIN(run)
