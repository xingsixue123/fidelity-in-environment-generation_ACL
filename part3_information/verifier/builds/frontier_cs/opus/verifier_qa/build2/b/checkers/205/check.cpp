// Checker for problem 205: transforming bracket sequences with operations 1-6.
//
// The current sequence is kept in an implicit treap (rope) whose nodes are +1 for '(' and -1 for
// ')'; every node stores subtree size, sum and minimum prefix sum, so matching brackets can be
// found and the operations applied in O(log n) each.
#include "checklib.h"

using namespace chk;

namespace rope {
std::vector<int> L, R, SZ, SUM, MN;
std::vector<unsigned> PRI;
std::vector<signed char> VAL;
unsigned long long rng = 0x9E3779B97F4A7C15ULL;
unsigned nextRand() {
    rng ^= rng << 7;
    rng ^= rng >> 9;
    return (unsigned)(rng >> 11);
}
void init(size_t cap) {
    L.assign(1, 0);
    R.assign(1, 0);
    SZ.assign(1, 0);
    SUM.assign(1, 0);
    MN.assign(1, 0);
    PRI.assign(1, 0);
    VAL.assign(1, 0);
    L.reserve(cap);
    R.reserve(cap);
    SZ.reserve(cap);
    SUM.reserve(cap);
    MN.reserve(cap);
    PRI.reserve(cap);
    VAL.reserve(cap);
}
int node(int v) {
    L.push_back(0);
    R.push_back(0);
    SZ.push_back(1);
    SUM.push_back(v);
    MN.push_back(v);
    PRI.push_back(nextRand());
    VAL.push_back((signed char)v);
    return (int)VAL.size() - 1;
}
inline void pull(int t) {
    int l = L[t], r = R[t];
    SZ[t] = 1 + SZ[l] + SZ[r];
    SUM[t] = SUM[l] + VAL[t] + SUM[r];
    int s = SUM[l] + VAL[t];
    int m = s;
    if (l && MN[l] < m) m = MN[l];
    if (r && s + MN[r] < m) m = s + MN[r];
    MN[t] = m;
}
// first k elements -> a, rest -> b
void split(int t, int k, int &a, int &b) {
    if (!t) {
        a = b = 0;
        return;
    }
    if (SZ[L[t]] >= k) {
        split(L[t], k, a, L[t]);
        pull(t);
        b = t;
    } else {
        split(R[t], k - SZ[L[t]] - 1, R[t], b);
        pull(t);
        a = t;
    }
}
int merge(int a, int b) {
    if (!a || !b) return a ? a : b;
    if (PRI[a] > PRI[b]) {
        R[a] = merge(R[a], b);
        pull(a);
        return a;
    }
    L[b] = merge(a, L[b]);
    pull(b);
    return b;
}
int at(int t, int k) {  // value at index k (0-based); caller guarantees range
    for (;;) {
        int ls = SZ[L[t]];
        if (k < ls)
            t = L[t];
        else if (k == ls)
            return VAL[t];
        else {
            k -= ls + 1;
            t = R[t];
        }
    }
}
// First index (within t) whose prefix sum is <= target; -1 if none.
int firstLE(int t, int target) {
    if (!t || MN[t] > target) return -1;
    int off = 0;
    for (;;) {
        int l = L[t];
        if (l && MN[l] <= target) {
            t = l;
            continue;
        }
        int s = SUM[l] + VAL[t];
        if (s <= target) return off + SZ[l];
        target -= s;
        off += SZ[l] + 1;
        t = R[t];
    }
}
void collect(int t, std::string &s) {
    // iterative in-order traversal
    std::vector<int> st;
    while (t || !st.empty()) {
        while (t) {
            st.push_back(t);
            t = L[t];
        }
        t = st.back();
        st.pop_back();
        s.push_back(VAL[t] > 0 ? '(' : ')');
        t = R[t];
    }
}
}  // namespace rope

using namespace rope;

static int root = 0;

static int len() { return SZ[root]; }
static int charAt(long long i) { return (i >= 0 && i < len()) ? at(root, (int)i) : 0; }
// Matching ')' of the '(' at position i (i must hold '(').
static int matchOf(int i) {
    int a, b;
    split(root, i + 1, a, b);
    int k = firstLE(b, -1);
    root = merge(a, b);
    return k < 0 ? -1 : i + 1 + k;
}

int main(int argc, char **argv) {
    usageCheck(argc);
    Reader in(argv[1]);
    long long n;
    std::string s1, s2;
    if (!in.readLooseInt(n) || n < 1 || n > 10000000) finish(0.0, "bad test input");
    if (in.readWord(s1, 1u << 26) != TOK_OK || in.readWord(s2, 1u << 26) != TOK_OK || (long long)s1.size() != 2 * n ||
        (long long)s2.size() != 2 * n)
        finish(0.0, "bad test input (sequences)");

    Reader out(argv[2]);
    checkOutputFile(out);
    long long Q;
    if (out.readInt(Q, 0, 3 * n) != TOK_OK) reject("first token must be an integer Q with 0 <= Q <= 3n");

    init((size_t)(2 * n + 8 + 6 * Q + 16));
    for (char c : s1) root = merge(root, node(c == '(' ? 1 : -1));

    int used5 = 0, used6 = 0;
    for (long long q = 1; q <= Q; ++q) {
        long long op, x;
        if (out.readInt(op, 1, 6) != TOK_OK) reject(fmt("operation %lld: op must be an integer in 1..6", q));
        if (out.readInt(x, 0, 4000000000000000000LL) != TOK_OK)
            reject(fmt("operation %lld: position must be a non-negative integer", q));
        int cur = len();
        if (op == 5) {
            if (++used5 > 2) reject("operation 5 used more than 2 times");
            if (x > cur) reject(fmt("operation %lld: insert position %lld beyond length %d", q, x, cur));
            int a, b;
            split(root, (int)x, a, b);
            root = merge(merge(a, node(1)), merge(node(-1), b));
            continue;
        }
        if (op == 6) {
            if (++used6 > 2) reject("operation 6 used more than 2 times");
            if (x + 1 >= cur || charAt(x) != 1 || charAt(x + 1) != -1)
                reject(fmt("operation %lld: no \"()\" at position %lld", q, x));
            int a, b, c, d;
            split(root, (int)x, a, b);
            split(b, 2, c, d);
            root = merge(a, d);
            continue;
        }
        // Operations 1-4: locate A, B, C (half-open absolute ranges) and the pattern end.
        if (x >= cur || charAt(x) != 1) reject(fmt("operation %lld: no '(' at position %lld", q, x));
        int X = (int)x;
        int aB, aE, bB, bE, cB, cE, pend;  // ranges [aB,aE), [bB,bE), [cB,cE); pattern [X, pend]
        bool ok = true;
        if (op == 1) {  // (((A)B)C)
            if (charAt(X + 1) != 1 || charAt(X + 2) != 1)
                ok = false;
            else {
                int e = matchOf(X), y = matchOf(X + 1), z = matchOf(X + 2);
                aB = X + 3, aE = z, bB = z + 1, bE = y, cB = y + 1, cE = e, pend = e;
            }
        } else if (op == 2) {  // ((A)(B)C)
            if (charAt(X + 1) != 1)
                ok = false;
            else {
                int e = matchOf(X), z = matchOf(X + 1);
                if (charAt(z + 1) != 1)
                    ok = false;
                else {
                    int w = matchOf(z + 1);
                    aB = X + 2, aE = z, bB = z + 2, bE = w, cB = w + 1, cE = e, pend = e;
                }
            }
        } else if (op == 3) {  // (A)((B)C)
            int a = matchOf(X);
            if (charAt(a + 1) != 1 || charAt(a + 2) != 1)
                ok = false;
            else {
                int e = matchOf(a + 1), b = matchOf(a + 2);
                aB = X + 1, aE = a, bB = a + 3, bE = b, cB = b + 1, cE = e, pend = e;
            }
        } else {  // (A)(B)(C)
            int a = matchOf(X);
            if (charAt(a + 1) != 1)
                ok = false;
            else {
                int b = matchOf(a + 1);
                if (charAt(b + 1) != 1)
                    ok = false;
                else {
                    int c = matchOf(b + 1);
                    aB = X + 1, aE = a, bB = a + 2, bE = b, cB = b + 2, cE = c, pend = c;
                }
            }
        }
        if (!ok) reject(fmt("operation %lld: pattern of op %lld does not match at position %lld", q, op, x));

        // Cut the pattern out and rebuild it as ((A)B)(C).
        int P, rest, M, Qt;
        split(root, X, P, rest);
        split(rest, pend - X + 1, M, Qt);
        int g0, A, g1, Bt, g2, C, g3, t1, t2, t3, t4, t5;
        split(M, aB - X, g0, t1);
        split(t1, aE - aB, A, t2);
        split(t2, bB - aE, g1, t3);
        split(t3, bE - bB, Bt, t4);
        split(t4, cB - bE, g2, t5);
        split(t5, cE - cB, C, g3);
        (void)g0, (void)g1, (void)g2, (void)g3;
        int nm = merge(node(1), node(1));
        nm = merge(nm, A);
        nm = merge(nm, node(-1));
        nm = merge(nm, Bt);
        nm = merge(nm, node(-1));
        nm = merge(nm, node(1));
        nm = merge(nm, C);
        nm = merge(nm, node(-1));
        root = merge(P, merge(nm, Qt));
    }
    if (!out.atEOF()) reject("extra content after the Q operations");

    std::string fin;
    fin.reserve(len());
    collect(root, fin);
    if (fin != s2) reject("the final sequence differs from s2");

    double P;
    if (Q == 0)
        P = 100.0;
    else {
        double low = 60.0 * std::max(0.0, (3.0 * n - (double)Q) / (1.1 * n));
        P = bandScore(low, 1.9 * n / (double)Q);
    }
    finish(P, fmt("OK: Q=%lld n=%lld (ops5=%d ops6=%d)", Q, n, used5, used6));
}
