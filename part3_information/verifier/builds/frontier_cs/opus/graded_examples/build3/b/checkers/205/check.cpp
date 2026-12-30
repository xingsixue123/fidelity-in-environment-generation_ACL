// Checker for problem 205: bracket sequence transformation.
// usage: check <input> <output> <ref>   (ref unused; reference a = 1.9 n)
//
// The string is kept in an implicit treap with (sum, min-prefix) so that the
// matching bracket of any '(' is found in O(log n).  Every operation 1..4 is
// a composition of at most two "move one '(' character" steps:
//   op1 (((A)B)C)  -> ((A)B)(C) : move '(' at x+2 to position match(x+1)
//   op2 ((A)(B)C)  -> ((A)B)(C) : move '(' at a+1 to position match(a+1), a = match(x+1)
//   op4 (A)(B)(C)  -> ((A)B)(C) : move '(' at a+1 to position x+1,        a = match(x)
//   op3 (A)((B)C)  -> ((A)B)(C) : op4-style move, then move '(' at a+2 to match(a+2)
#include "chk.h"
#include <random>
using namespace chk;

struct Treap {
    std::vector<int> L, R, sz, sum, mn;
    std::vector<signed char> val;
    std::vector<unsigned> pri;
    std::mt19937 rng{20240607u};
    int newNode(int v) {
        L.push_back(0); R.push_back(0); sz.push_back(1); sum.push_back(v); mn.push_back(v);
        val.push_back((signed char)v); pri.push_back(rng());
        return (int)L.size() - 1;
    }
    Treap() { newNode(0); sz[0] = 0; sum[0] = 0; mn[0] = 1 << 29; }  // node 0 = null
    inline void pull(int t) {
        int l = L[t], r = R[t];
        sz[t] = sz[l] + 1 + sz[r];
        sum[t] = sum[l] + val[t] + sum[r];
        int m = sum[l] + val[t];
        if (l && mn[l] < m) m = mn[l];
        if (r && sum[l] + val[t] + mn[r] < m) m = sum[l] + val[t] + mn[r];
        mn[t] = m;
    }
    // split into first k elements and the rest
    void split(int t, int k, int& a, int& b) {
        if (!t) { a = b = 0; return; }
        if (sz[L[t]] >= k) { split(L[t], k, a, L[t]); b = t; pull(b); }
        else { split(R[t], k - sz[L[t]] - 1, R[t], b); a = t; pull(a); }
    }
    int merge(int a, int b) {
        if (!a) return b;
        if (!b) return a;
        if (pri[a] > pri[b]) { R[a] = merge(R[a], b); pull(a); return a; }
        L[b] = merge(a, L[b]); pull(b); return b;
    }
    int at(int t, int k) {  // value at index k
        while (t) {
            int ls = sz[L[t]];
            if (k < ls) t = L[t];
            else if (k == ls) return val[t];
            else { k -= ls + 1; t = R[t]; }
        }
        return 0;
    }
    // first index p in t with prefix sum (0..p) <= target, or -1
    int firstBelow(int t, int target) {
        int off = 0;
        if (!t || mn[t] > target) return -1;
        while (t) {
            int l = L[t];
            if (l && mn[l] <= target) { t = l; continue; }
            int cur = sum[l] + val[t];
            if (cur <= target) return off + sz[l];
            target -= cur;
            off += sz[l] + 1;
            t = R[t];
        }
        return -1;
    }
    template <class F> void inorder(int t, F&& f) {
        // iterative in-order traversal
        std::vector<int> st;
        while (t || !st.empty()) {
            while (t) { st.push_back(t); t = L[t]; }
            t = st.back(); st.pop_back();
            f(val[t]);
            t = R[t];
        }
    }
};

static Treap T;
static int root = 0;

static inline int len() { return T.sz[root]; }
static inline int ch(int i) { return T.at(root, i); }  // +1 '(' / -1 ')'
// position of the bracket matching the '(' at i (assumes ch(i)==+1)
static int matchPos(int i) {
    int a, b;
    T.split(root, i + 1, a, b);
    int p = T.firstBelow(b, -1);
    root = T.merge(a, b);
    return p < 0 ? -1 : i + 1 + p;
}
// remove the element at p, then insert it at index q (indices of the new string)
static void moveChar(int p, int q) {
    int a, b, c;
    T.split(root, p, a, b);
    T.split(b, 1, b, c);
    int mid = b;
    root = T.merge(a, c);
    T.split(root, q, a, c);
    root = T.merge(T.merge(a, mid), c);
}

int main(int argc, char** argv) {
    if (argc < 3) reject("usage: check in out [ref]");
    Reader in;
    if (!in.open(argv[1])) reject("cannot open input");
    long long n;
    std::string s1, s2;
    if (!in.readInt(n) || n < 1) reject("bad input");
    if (!in.next(s1, (size_t)(4 * n + 10)) || !in.next(s2, (size_t)(4 * n + 10))) reject("bad input");

    Reader out;
    if (!out.open(argv[2])) reject("cannot open output");
    long long Q;
    if (!out.readInt(Q)) reject("cannot read Q");
    if (Q < 0) reject("negative Q");
    if (Q > 3 * n) reject("Q exceeds 3n");

    T.L.reserve(s1.size() + 8);
    for (char c : s1) root = T.merge(root, T.newNode(c == '(' ? 1 : -1));
    int cnt5 = 0, cnt6 = 0;
    char buf[200];
    for (long long k = 0; k < Q; k++) {
        long long op, x;
        if (!out.readInt(op) || !out.readInt(x)) reject("fewer than Q operations or malformed line");
        int n0 = len();
        if (op < 1 || op > 6) reject("operation number must be 1..6");
        auto bad = [&](const char* why) {
            std::snprintf(buf, sizeof buf, "operation %lld (op %lld at %lld): %s", k + 1, op, x, why);
            reject(buf);
        };
        if (op == 5) {
            if (++cnt5 > 2) bad("op 5 used more than 2 times");
            if (x < 0 || x > n0) bad("position out of range");
            int a, c;
            T.split(root, (int)x, a, c);
            int p1 = T.newNode(1), p2 = T.newNode(-1);
            root = T.merge(T.merge(a, T.merge(p1, p2)), c);
            continue;
        }
        if (op == 6) {
            if (++cnt6 > 2) bad("op 6 used more than 2 times");
            if (x < 0 || x + 1 >= n0) bad("position out of range");
            if (ch((int)x) != 1 || ch((int)x + 1) != -1) bad("no \"()\" at this position");
            int a, b, c;
            T.split(root, (int)x, a, b);
            T.split(b, 2, b, c);
            root = T.merge(a, c);
            continue;
        }
        if (x < 0 || x >= n0) bad("position out of range");
        int X = (int)x;
        if (ch(X) != 1) bad("pattern does not start with '('");
        if (op == 1) {
            if (X + 2 >= n0 || ch(X + 1) != 1 || ch(X + 2) != 1) bad("pattern (((A)B)C) not found");
            int b = matchPos(X + 1);
            if (b < 0) bad("unbalanced");
            moveChar(X + 2, b);
        } else if (op == 2) {
            if (X + 1 >= n0 || ch(X + 1) != 1) bad("pattern ((A)(B)C) not found");
            int a = matchPos(X + 1);
            if (a < 0 || a + 1 >= n0 || ch(a + 1) != 1) bad("pattern ((A)(B)C) not found");
            int b = matchPos(a + 1);
            if (b < 0) bad("unbalanced");
            moveChar(a + 1, b);
        } else if (op == 3) {
            int a = matchPos(X);
            if (a < 0 || a + 2 >= n0 || ch(a + 1) != 1 || ch(a + 2) != 1) bad("pattern (A)((B)C) not found");
            int b = matchPos(a + 2);
            if (b < 0) bad("unbalanced");
            moveChar(a + 1, X + 1);
            moveChar(a + 2, b);
        } else {  // op 4
            int a = matchPos(X);
            if (a < 0 || a + 1 >= n0 || ch(a + 1) != 1) bad("pattern (A)(B)(C) not found");
            int b = matchPos(a + 1);
            if (b < 0 || b + 1 >= n0 || ch(b + 1) != 1) bad("pattern (A)(B)(C) not found");
            moveChar(a + 1, X + 1);
        }
    }
    if (!out.atEOF()) reject("extra data after Q operations");

    if ((size_t)len() != s2.size()) reject("final sequence differs from s2 (length)");
    std::string fin;
    fin.reserve(s2.size());
    T.inorder(root, [&](int v) { fin.push_back(v > 0 ? '(' : ')'); });
    if (fin != s2) reject("final sequence differs from s2");

    double pts;
    if (Q == 0) pts = 100.0;
    else {
        double dn = (double)n, q = (double)Q;
        double Lw = 60.0 * std::max(0.0, (3.0 * dn - q) / (1.1 * dn));
        pts = (Lw <= 60.0) ? Lw : upperMin(q, 1.9 * dn);
    }
    std::snprintf(buf, sizeof buf, "valid: Q=%lld n=%lld", Q, n);
    finish(pts, buf);
}
