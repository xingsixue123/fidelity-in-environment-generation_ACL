// Checker for problem 205: bracket-sequence transformation with ops 1..6.
// The current string is kept in an implicit treap (+1 for '(' , -1 for ')')
// with subtree sums and minimum prefix sums, so that bracket matching and the
// single-character rotations that every operation reduces to are O(log n).
//
// Operation semantics (all positions 0-indexed, x = leftmost '(' of pattern):
//   Op1  (((A)B)C)  -> ((A)B)(C)   : rotate-left  [x, match(x+1)]
//   Op2  ((A)(B)C)  -> ((A)B)(C)   : rotate-left  [m+1, match(m+1)], m = match(x+1)
//   Op3  (A)((B)C)  -> ((A)B)(C)   : rotate-right [x, e+1], rotate-left [e+2, match(e+2)], e = match(x)
//   Op4  (A)(B)(C)  -> ((A)B)(C)   : rotate-right [x, e+1], e = match(x)  (needs (C) to exist)
//   Op5  insert "()" so that it occupies positions x, x+1 (0 <= x <= len)
//   Op6  remove "()" occupying positions x, x+1
#include "common.h"
#include <algorithm>
#include <random>
using namespace chk;

namespace tr {
const int MAXN = 400100;
int L[MAXN], R[MAXN], SZ[MAXN], VAL[MAXN], SUM[MAXN], MNP[MAXN];
uint32_t PRI[MAXN];
int cnt = 0;
std::mt19937 rng(12345);
int mk(int v) {
    ++cnt;
    L[cnt] = R[cnt] = 0;
    SZ[cnt] = 1;
    VAL[cnt] = SUM[cnt] = MNP[cnt] = v;
    PRI[cnt] = rng();
    return cnt;
}
inline void pull(int t) {
    int l = L[t], r = R[t];
    SZ[t] = SZ[l] + 1 + SZ[r];
    SUM[t] = SUM[l] + VAL[t] + SUM[r];
    int m = SUM[l] + VAL[t];
    if (l && MNP[l] < m) m = MNP[l];
    if (r && SUM[l] + VAL[t] + MNP[r] < m) m = SUM[l] + VAL[t] + MNP[r];
    MNP[t] = m;
}
// split t into first k elements (a) and the rest (b)
void split(int t, int k, int& a, int& b) {
    if (!t) { a = b = 0; return; }
    if (SZ[L[t]] >= k) {
        split(L[t], k, a, L[t]);
        b = t;
    } else {
        split(R[t], k - SZ[L[t]] - 1, R[t], b);
        a = t;
    }
    pull(t);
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
int at(int t, int i) {  // value at index i (0-based)
    while (t) {
        if (i < SZ[L[t]]) t = L[t];
        else if (i == SZ[L[t]]) return VAL[t];
        else { i -= SZ[L[t]] + 1; t = R[t]; }
    }
    return 0;
}
// first index (0-based in t) whose prefix sum <= thr, or -1
int findFirst(int t, int thr) {
    if (!t || MNP[t] > thr) return -1;
    int off = 0;
    while (t) {
        int l = L[t];
        if (l && MNP[l] <= thr) { t = l; continue; }
        if (SUM[l] + VAL[t] <= thr) return off + SZ[l];
        thr -= SUM[l] + VAL[t];
        off += SZ[l] + 1;
        t = R[t];
    }
    return -1;
}
}  // namespace tr

static int root = 0;
static int len() { return tr::SZ[root]; }
static int charAt(int i) { return (i >= 0 && i < len()) ? tr::at(root, i) : 0; }
// matching ')' of the '(' at i (string is always balanced)
static int matchOf(int i) {
    int a, b;
    tr::split(root, i + 1, a, b);
    int j = tr::findFirst(b, -1);
    root = tr::merge(a, b);
    return j < 0 ? -1 : i + 1 + j;
}
static void rotLeft(int l, int r) {  // s[l..r] -> s[l+1..r] + s[l]
    int a, b, c, d, e;
    tr::split(root, r + 1, a, c);
    tr::split(a, l, a, b);
    tr::split(b, 1, d, e);
    root = tr::merge(tr::merge(a, tr::merge(e, d)), c);
}
static void rotRight(int l, int r) {  // s[l..r] -> s[r] + s[l..r-1]
    int a, b, c, d, e;
    tr::split(root, r + 1, a, c);
    tr::split(a, l, a, b);
    tr::split(b, r - l, d, e);
    root = tr::merge(tr::merge(a, tr::merge(e, d)), c);
}
static void collect(int t, std::string& s) {
    // iterative in-order traversal
    std::vector<int> st;
    while (t || !st.empty()) {
        while (t) { st.push_back(t); t = tr::L[t]; }
        t = st.back();
        st.pop_back();
        s.push_back(tr::VAL[t] > 0 ? '(' : ')');
        t = tr::R[t];
    }
}

static bool balanced(const std::string& s) {
    long long b = 0;
    for (char c : s) {
        if (c == '(') b++;
        else if (c == ')') { if (--b < 0) return false; }
        else return false;
    }
    return b == 0;
}

int main(int argc, char** argv) {
    if (argc < 3) zero("usage: check <in> <out> [ref]");
    long long n;
    std::string s1, s2;
    {
        Reader in(argv[1]);
        if (!in.readInt(n, 1, 100000)) zero("bad input");
        if (!in.token(s1, 1000000) || !in.token(s2, 1000000)) zero("bad input");
        if ((long long)s1.size() != 2 * n || (long long)s2.size() != 2 * n || !balanced(s1) || !balanced(s2))
            zero("bad input");
    }
    for (char c : s1) root = tr::merge(root, tr::mk(c == '(' ? 1 : -1));

    Reader out(argv[2]);
    if (!out.opened()) zero("cannot open output");
    long long Q;
    if (!out.readInt(Q)) zero("missing / invalid Q");
    if (Q < 0 || Q > 3 * n) zero("Q out of range [0, 3n]");
    int used5 = 0, used6 = 0;
    char msg[256];
    for (long long k = 0; k < Q; k++) {
        long long op, xx;
        if (!out.readInt(op, 1, 6) || !out.readInt(xx, -1000000000LL, 1000000000LL)) {
            snprintf(msg, sizeof msg, "operation %lld: missing or malformed", k + 1);
            zero(msg);
        }
        int x = (int)xx;
        int n0 = len();
        bool ok = true;
        if (op <= 4 && (x < 0 || x >= n0)) ok = false;
        else if (op == 1) {
            if (x + 2 >= n0 || charAt(x) != 1 || charAt(x + 1) != 1 || charAt(x + 2) != 1) ok = false;
            else rotLeft(x, matchOf(x + 1));
        } else if (op == 2) {
            if (x + 1 >= n0 || charAt(x) != 1 || charAt(x + 1) != 1) ok = false;
            else {
                int m = matchOf(x + 1);
                if (m + 1 >= n0 || charAt(m + 1) != 1) ok = false;
                else rotLeft(m + 1, matchOf(m + 1));
            }
        } else if (op == 3) {
            if (charAt(x) != 1) ok = false;
            else {
                int e = matchOf(x);
                if (e + 2 >= n0 || charAt(e + 1) != 1 || charAt(e + 2) != 1) ok = false;
                else {
                    int e2 = matchOf(e + 2);
                    rotRight(x, e + 1);
                    rotLeft(e + 2, e2);
                }
            }
        } else if (op == 4) {
            if (charAt(x) != 1) ok = false;
            else {
                int e = matchOf(x);
                if (e + 1 >= n0 || charAt(e + 1) != 1) ok = false;
                else {
                    int e2 = matchOf(e + 1);
                    if (e2 + 1 >= n0 || charAt(e2 + 1) != 1) ok = false;
                    else rotRight(x, e + 1);
                }
            }
        } else if (op == 5) {
            if (used5 >= 2 || x < 0 || x > n0) ok = false;
            else {
                used5++;
                int a, b;
                tr::split(root, x, a, b);
                root = tr::merge(tr::merge(a, tr::merge(tr::mk(1), tr::mk(-1))), b);
            }
        } else {  // op 6
            if (used6 >= 2 || x < 0 || x + 1 >= n0 || charAt(x) != 1 || charAt(x + 1) != -1) ok = false;
            else {
                used6++;
                int a, b, c;
                tr::split(root, x + 2, a, c);
                tr::split(a, x, a, b);
                root = tr::merge(a, c);
            }
        }
        if (!ok) {
            snprintf(msg, sizeof msg, "operation %lld (op %lld at %lld) is not applicable", k + 1, op, xx);
            zero(msg);
        }
    }
    std::string fin;
    fin.reserve(len());
    collect(root, fin);
    if (fin != s2) zero("final sequence differs from s2");
    double P;
    if (Q == 0) P = 100.0;
    else {
        double nn = (double)n, q = (double)Q;
        double Plow = 60.0 * std::max(0.0, (3.0 * nn - q) / (1.1 * nn));
        if (Plow <= 60.0) P = std::max(0.0, Plow);
        else P = std::min(100.0, 60.0 + std::log(1.9 * nn / q));
    }
    snprintf(msg, sizeof msg, "OK Q=%lld n=%lld", Q, n);
    finish(P, msg);
}
