// Checker for problem 205: bracket-sequence transformation with operations 1..6.
// The current string is kept in an implicit treap (values +1 for '(' and -1 for
// ')', with subtree sum and minimum prefix sum) so that matching-bracket queries
// and the "((A)B)(C)" rewrites cost O(log n) each.
#include "checker_common.h"
#include <cstdint>
using namespace chk;

namespace {

struct Node {
    int l, r;
    uint32_t pri;
    int sz;
    int val;     // +1 or -1
    int sum;     // sum of values in subtree
    int mnp;     // minimum prefix sum over non-empty prefixes of subtree
};

std::vector<Node> T;
uint32_t rngState = 2463534242u;
uint32_t nextRand() {
    rngState ^= rngState << 13; rngState ^= rngState >> 17; rngState ^= rngState << 5;
    return rngState;
}

int newNode(int v) {
    Node nd;
    nd.l = nd.r = 0; nd.pri = nextRand(); nd.sz = 1; nd.val = v; nd.sum = v; nd.mnp = v;
    T.push_back(nd);
    return (int)T.size() - 1;
}
inline int sz(int t) { return t ? T[t].sz : 0; }
inline void pull(int t) {
    Node& n = T[t];
    int ls = n.l ? T[n.l].sum : 0;
    n.sz = 1 + sz(n.l) + sz(n.r);
    n.sum = ls + n.val + (n.r ? T[n.r].sum : 0);
    int m = ls + n.val;
    if (n.l) m = std::min(m, T[n.l].mnp);
    if (n.r) m = std::min(m, ls + n.val + T[n.r].mnp);
    n.mnp = m;
}
// split t into [0,k) and [k,..)
void split(int t, int k, int& a, int& b) {
    if (!t) { a = b = 0; return; }
    if (sz(T[t].l) < k) {
        int ra, rb;
        split(T[t].r, k - sz(T[t].l) - 1, ra, rb);
        T[t].r = ra; pull(t); a = t; b = rb;
    } else {
        int la, lb;
        split(T[t].l, k, la, lb);
        T[t].l = lb; pull(t); a = la; b = t;
    }
}
int merge(int a, int b) {
    if (!a) return b;
    if (!b) return a;
    if (T[a].pri > T[b].pri) { T[a].r = merge(T[a].r, b); pull(a); return a; }
    T[b].l = merge(a, T[b].l); pull(b); return b;
}
int valueAt(int t, int k) {
    while (t) {
        int ls = sz(T[t].l);
        if (k < ls) t = T[t].l;
        else if (k == ls) return T[t].val;
        else { k -= ls + 1; t = T[t].r; }
    }
    return 0;
}
// Smallest index j in subtree t whose prefix sum (offset acc) is <= thr; -1 if none.
int firstLE(int t, int thr, int acc) {
    int base = 0;
    while (t) {
        if (acc + T[t].mnp > thr) return -1;
        int l = T[t].l;
        if (l && acc + T[l].mnp <= thr) { t = l; continue; }
        int ls = l ? T[l].sum : 0;
        int sl = sz(l);
        if (acc + ls + T[t].val <= thr) return base + sl;
        acc += ls + T[t].val;
        base += sl + 1;
        t = T[t].r;
    }
    return -1;
}

int root = 0;
int curLen = 0;

char charAt(int i) { return valueAt(root, i) > 0 ? '(' : ')'; }
// Index of the ')' matching the '(' at i (caller guarantees s[i]=='(').
int matchOf(int i) {
    int a, b;
    split(root, i, a, b);
    int j = firstLE(b, 0, 0);
    root = merge(a, b);
    return j < 0 ? -1 : i + j;
}
bool isOpen(int i) { return i >= 0 && i < curLen && charAt(i) == '('; }

// Replace segment [x, end] with "((A)B)(C)", where A,B,C are the given
// (start, length) ranges inside the segment, in increasing order.
void rewrite(int x, int end, int aS, int aL, int bS, int bL, int cS, int cL) {
    int P, rest, seg, Q;
    split(root, x, P, rest);
    split(rest, end - x + 1, seg, Q);
    // Cut seg into pieces in order; offsets relative to x.
    int s0, A, s1, Bt, s2, C, s3, tmp;
    int off = 0;
    split(seg, aS - x - off, s0, tmp); off = aS - x;
    split(tmp, aL, A, tmp); off += aL;
    split(tmp, bS - x - off, s1, tmp); off = bS - x;
    split(tmp, bL, Bt, tmp); off += bL;
    split(tmp, cS - x - off, s2, tmp); off = cS - x;
    split(tmp, cL, C, s3);
    (void)s0; (void)s1; (void)s2; (void)s3;   // discarded bracket nodes
    int n = 0;
    n = merge(n, newNode(1));
    n = merge(n, newNode(1));
    n = merge(n, A);
    n = merge(n, newNode(-1));
    n = merge(n, Bt);
    n = merge(n, newNode(-1));
    n = merge(n, newNode(1));
    n = merge(n, C);
    n = merge(n, newNode(-1));
    root = merge(merge(P, n), Q);
}

void collect(int t, std::string& out) {
    // iterative in-order traversal
    std::vector<int> st;
    int cur = t;
    while (cur || !st.empty()) {
        while (cur) { st.push_back(cur); cur = T[cur].l; }
        cur = st.back(); st.pop_back();
        out.push_back(T[cur].val > 0 ? '(' : ')');
        cur = T[cur].r;
    }
}

int build(const std::string& s) {
    int t = 0;
    for (char c : s) t = merge(t, newNode(c == '(' ? 1 : -1));
    return t;
}

void run(const char* inP, const char* outP, const char*) {
    Reader in(inP);
    in.maxTok = 1u << 22;
    if (!in.ok()) finish(0, "cannot open input");
    long long n = needInt(in, "n");
    std::string s1 = needTok(in, "s1"), s2 = needTok(in, "s2");
    if (n < 1 || (long long)s1.size() != 2 * n || (long long)s2.size() != 2 * n) finish(0, "bad input");

    Reader out(outP);
    if (!out.ok()) reject("cannot open output");
    long long Q = needInt(out, "Q");
    if (Q < 0 || Q > 3 * n) reject("Q must satisfy 0 <= Q <= 3n");

    T.reserve((size_t)(2 * n + 8 * Q + 16));
    T.push_back(Node{0, 0, 0, 0, 0, 0, 0});  // node 0 = null
    root = build(s1);
    curLen = (int)s1.size();
    int used5 = 0, used6 = 0;

    for (long long k = 1; k <= Q; ++k) {
        long long op = needInt(out, "op"), xx = needInt(out, "x");
        std::string where = "operation " + std::to_string(k) + " (op " + std::to_string(op) + " at " + std::to_string(xx) + "): ";
        if (op < 1 || op > 6) reject(where + "op must be in 1..6");
        if (xx < 0 || xx > curLen) reject(where + "position out of range");
        int x = (int)xx;
        if (op == 5) {
            if (++used5 > 2) reject(where + "operation 5 used more than 2 times");
            int a, b;
            split(root, x, a, b);
            root = merge(merge(a, merge(newNode(1), newNode(-1))), b);
            curLen += 2;
            continue;
        }
        if (op == 6) {
            if (++used6 > 2) reject(where + "operation 6 used more than 2 times");
            if (x + 1 >= curLen || charAt(x) != '(' || charAt(x + 1) != ')') reject(where + "no \"()\" at this position");
            int a, b, c;
            split(root, x, a, b);
            split(b, 2, b, c);
            root = merge(a, c);
            curLen -= 2;
            continue;
        }
        if (!isOpen(x)) reject(where + "pattern does not match");
        if (op == 1) {  // (((A)B)C) -> ((A)B)(C)
            if (!isOpen(x + 1) || !isOpen(x + 2)) reject(where + "pattern (((A)B)C) does not match");
            int e0 = matchOf(x), e1 = matchOf(x + 1), e2 = matchOf(x + 2);
            if (e0 < 0 || e1 < 0 || e2 < 0) reject(where + "unbalanced");
            rewrite(x, e0, x + 3, e2 - x - 3, e2 + 1, e1 - e2 - 1, e1 + 1, e0 - e1 - 1);
        } else if (op == 2) {  // ((A)(B)C) -> ((A)B)(C)
            if (!isOpen(x + 1)) reject(where + "pattern ((A)(B)C) does not match");
            int e0 = matchOf(x), e1 = matchOf(x + 1);
            if (e0 < 0 || e1 < 0 || !isOpen(e1 + 1) || e1 + 1 >= e0) reject(where + "pattern ((A)(B)C) does not match");
            int e2 = matchOf(e1 + 1);
            if (e2 < 0 || e2 >= e0) reject(where + "pattern ((A)(B)C) does not match");
            rewrite(x, e0, x + 2, e1 - x - 2, e1 + 2, e2 - e1 - 2, e2 + 1, e0 - e2 - 1);
        } else if (op == 3) {  // (A)((B)C) -> ((A)B)(C)
            int e0 = matchOf(x);
            if (e0 < 0 || !isOpen(e0 + 1) || !isOpen(e0 + 2)) reject(where + "pattern (A)((B)C) does not match");
            int e3 = matchOf(e0 + 1), e2 = matchOf(e0 + 2);
            if (e3 < 0 || e2 < 0 || e2 >= e3) reject(where + "pattern (A)((B)C) does not match");
            rewrite(x, e3, x + 1, e0 - x - 1, e0 + 3, e2 - e0 - 3, e2 + 1, e3 - e2 - 1);
        } else {  // op 4: (A)(B)(C) -> ((A)B)(C)
            int e0 = matchOf(x);
            if (e0 < 0 || !isOpen(e0 + 1)) reject(where + "pattern (A)(B)(C) does not match");
            int e1 = matchOf(e0 + 1);
            if (e1 < 0 || !isOpen(e1 + 1)) reject(where + "pattern (A)(B)(C) does not match");
            int e2 = matchOf(e1 + 1);
            if (e2 < 0) reject(where + "pattern (A)(B)(C) does not match");
            rewrite(x, e2, x + 1, e0 - x - 1, e0 + 2, e1 - e0 - 2, e1 + 2, e2 - e1 - 2);
        }
    }
    needEnd(out);

    if (curLen != (int)s2.size()) reject("final length differs from s2");
    std::string fin;
    fin.reserve((size_t)curLen);
    collect(root, fin);
    if (fin != s2) reject("final sequence differs from s2");

    double nd = (double)n, Qd = (double)Q;
    double P, L = 0;
    if (Q == 0) P = 100;
    else {
        L = 60.0 * std::max(0.0, (3.0 * nd - Qd) / (1.1 * nd));
        P = bandScore(L, 1.9 * nd / Qd);
    }
    char msg[200];
    std::snprintf(msg, sizeof msg, "OK Q=%lld n=%lld ops5=%d ops6=%d lowband=%.6f", Q, n, used5, used6, L);
    finish(P, msg);
}

}  // namespace

CHECKER_MAIN(run)
