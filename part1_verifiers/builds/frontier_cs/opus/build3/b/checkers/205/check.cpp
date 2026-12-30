// Checker for problem 205 (Sequence Transformation, bracket operations).
// Usage: check <input> <contestant output> <reference (unused)>
//
// The current bracket string is kept in an implicit treap whose nodes store
// +1 for '(' and -1 for ')', the subtree sum and the minimum prefix sum, so
// that the matching bracket of any '(' is found in O(log n).  Every operation
// 1-4 rewrites the pattern starting at x into ((A)B)(C); on the character level
// this is a fixed number of '(' deletions/insertions (derived in check comments
// below), so each operation costs O(log n).
#include "checklib.h"
#include <random>

using namespace std;

namespace {

struct Treap {
    vector<int> L, R, sz, sum, mn;
    vector<uint32_t> pri;
    vector<signed char> val;
    int root = 0;
    std::mt19937 rng{20240607u};
    static constexpr int INF = 1 << 29;
    explicit Treap(size_t cap) {
        L.reserve(cap); R.reserve(cap); sz.reserve(cap); sum.reserve(cap);
        mn.reserve(cap); pri.reserve(cap); val.reserve(cap);
        // node 0 = null
        L.push_back(0); R.push_back(0); sz.push_back(0); sum.push_back(0);
        mn.push_back(INF); pri.push_back(0); val.push_back(0);
    }
    int make(int v) {
        L.push_back(0); R.push_back(0); sz.push_back(1); sum.push_back(v);
        mn.push_back(v); pri.push_back(rng()); val.push_back((signed char)v);
        return (int)L.size() - 1;
    }
    void pull(int t) {
        int l = L[t], r = R[t];
        sz[t] = sz[l] + 1 + sz[r];
        sum[t] = sum[l] + val[t] + sum[r];
        int m = sum[l] + val[t];
        if (l && mn[l] < m) m = mn[l];
        if (r && sum[l] + val[t] + mn[r] < m) m = sum[l] + val[t] + mn[r];
        mn[t] = m;
    }
    // first k nodes -> a, rest -> b
    void split(int t, int k, int& a, int& b) {
        if (!t) { a = b = 0; return; }
        if (sz[L[t]] >= k) { split(L[t], k, a, L[t]); b = t; pull(t); }
        else { split(R[t], k - sz[L[t]] - 1, R[t], b); a = t; pull(t); }
    }
    int merge(int a, int b) {
        if (!a) return b;
        if (!b) return a;
        if (pri[a] > pri[b]) { R[a] = merge(R[a], b); pull(a); return a; }
        L[b] = merge(a, L[b]); pull(b); return b;
    }
    int size() const { return sz[root]; }
    int at(int k) const {  // value at position k (0-indexed), k in range
        int t = root;
        while (t) {
            if (k < sz[L[t]]) t = L[t];
            else if (k == sz[L[t]]) return val[t];
            else { k -= sz[L[t]] + 1; t = R[t]; }
        }
        return 0;
    }
    // first index in subtree t whose prefix sum (from start of t) is <= target; -1 if none
    int firstLeq(int t, int target) const {
        int base = 0;
        while (t) {
            if (mn[t] > target) return -1;
            int l = L[t];
            if (l && mn[l] <= target) { t = l; continue; }
            int s = sum[l] + val[t];
            if (s <= target) return base + sz[l];
            base += sz[l] + 1;
            target -= s;
            t = R[t];
        }
        return -1;
    }
    // position of the ')' matching the '(' at position p; -1 if none
    int match(int p) {
        int a, b;
        split(root, p + 1, a, b);
        int idx = firstLeq(b, -1);
        root = merge(a, b);
        return idx < 0 ? -1 : p + 1 + idx;
    }
    void insertAt(int p, int v) {  // new char occupies index p
        int a, b;
        split(root, p, a, b);
        root = merge(merge(a, make(v)), b);
    }
    void eraseAt(int p) {
        int a, b, c;
        split(root, p, a, b);
        split(b, 1, b, c);
        root = merge(a, c);
    }
    void collect(int t, string& out) const {
        // iterative in-order traversal
        vector<int> st;
        while (t || !st.empty()) {
            while (t) { st.push_back(t); t = L[t]; }
            t = st.back(); st.pop_back();
            out.push_back(val[t] > 0 ? '(' : ')');
            t = R[t];
        }
    }
};

bool balanced(const string& s) {
    long long d = 0;
    for (char c : s) {
        if (c == '(') ++d;
        else if (c == ')') { if (--d < 0) return false; }
        else return false;
    }
    return d == 0;
}

}  // namespace

int main(int argc, char** argv) {
    if (argc < 3) chk::finish(0, "INTERNAL ERROR: usage: check <input> <output> [reference]");
    chk::Reader in;
    if (!in.open(argv[1], false)) chk::finish(0, "INTERNAL ERROR: cannot open input");
    long long n = in.readInt(1, 1000000, "n");
    string s1, s2;
    if (!in.token(s1, 4 * n + 10) || !in.token(s2, 4 * n + 10))
        chk::finish(0, "INTERNAL ERROR: input missing strings");
    if ((long long)s1.size() != 2 * n || (long long)s2.size() != 2 * n || !balanced(s1) || !balanced(s2))
        chk::finish(0, "INTERNAL ERROR: input strings malformed");

    chk::Reader out;
    if (!out.open(argv[2], true)) chk::invalid("cannot open contestant output");
    const long long maxQ = 3 * n;
    long long Q = out.readInt(0, maxQ, "Q (number of operations, must be in [0, 3n])");

    Treap tr((size_t)(2 * n + 2 * Q + 16));
    for (char c : s1) tr.root = tr.merge(tr.root, tr.make(c == '(' ? 1 : -1));

    int used5 = 0, used6 = 0;
    const long long BIG = (long long)4e18;
    for (long long k = 1; k <= Q; ++k) {
        long long op = out.readInt(1, 6, "op");
        long long xl = out.readInt(-BIG, BIG, "x");
        int len = tr.size();
        auto bad = [&](const char* why) {
            chk::invalid(chk::fmt("operation %lld (op %lld at x=%lld, current length %d): %s", k, op, xl, len, why));
        };
        if (op == 5) {
            if (xl < 0 || xl > len) bad("insert position out of range [0, length]");
            if (++used5 > 2) bad("operation 5 used more than 2 times");
            int x = (int)xl;
            tr.insertAt(x, 1);
            tr.insertAt(x + 1, -1);
            continue;
        }
        if (xl < 0 || xl >= len) bad("position out of range");
        int x = (int)xl;
        if (op == 6) {
            if (++used6 > 2) bad("operation 6 used more than 2 times");
            if (x + 1 >= len || tr.at(x) != 1 || tr.at(x + 1) != -1) bad("no \"()\" at this position");
            tr.eraseAt(x);
            tr.eraseAt(x);
            continue;
        }
        if (tr.at(x) != 1) bad("character at x is not '('");
        if (op == 1) {
            // p(((A)B)C)q -> p((A)B)(C)q : X at x, Y at x+1, Z at x+2.
            if (x + 2 >= len || tr.at(x + 1) != 1 || tr.at(x + 2) != 1) bad("pattern (((A)B)C) does not start here");
            int mY = tr.match(x + 1);
            if (mY < 0) bad("internal: unmatched bracket");
            // remove X's '(' at x; Y's ')' moves to mY-1; insert '(' right after it.
            tr.eraseAt(x);
            tr.insertAt(mY, 1);
        } else if (op == 2) {
            // p((A)(B)C)q -> p((A)B)(C)q : X at x, Z at x+1, W right after Z.
            if (x + 1 >= len || tr.at(x + 1) != 1) bad("pattern ((A)(B)C) does not start here");
            int mZ = tr.match(x + 1);
            if (mZ < 0) bad("internal: unmatched bracket");
            if (mZ + 1 >= len || tr.at(mZ + 1) != 1) bad("pattern ((A)(B)C) does not start here (no (B) after (A))");
            int mW = tr.match(mZ + 1);
            if (mW < 0) bad("internal: unmatched bracket");
            // remove W's '('; W's ')' moves to mW-1; insert '(' right after it.
            tr.eraseAt(mZ + 1);
            tr.insertAt(mW, 1);
        } else if (op == 3) {
            // p(A)((B)C)q -> p((A)B)(C)q : U at x, X right after U, W right after X's '('.
            int mU = tr.match(x);
            if (mU < 0) bad("internal: unmatched bracket");
            if (mU + 2 >= len || tr.at(mU + 1) != 1 || tr.at(mU + 2) != 1) bad("pattern (A)((B)C) does not start here");
            int mW = tr.match(mU + 2);
            if (mW < 0) bad("internal: unmatched bracket");
            tr.eraseAt(mU + 2);
            tr.eraseAt(mU + 1);     // W's ')' is now at mW-2
            tr.insertAt(mW - 1, 1); // '(' right after it (starts (C))
            tr.insertAt(x, 1);      // '(' in front of (A)
        } else {  // op == 4
            // p(A)(B)(C)q -> p((A)B)(C)q
            int mU = tr.match(x);
            if (mU < 0) bad("internal: unmatched bracket");
            if (mU + 1 >= len || tr.at(mU + 1) != 1) bad("pattern (A)(B)(C) does not start here (no (B))");
            int mV = tr.match(mU + 1);
            if (mV < 0) bad("internal: unmatched bracket");
            if (mV + 1 >= len || tr.at(mV + 1) != 1) bad("pattern (A)(B)(C) does not start here (no (C))");
            tr.eraseAt(mU + 1);
            tr.insertAt(x, 1);
        }
    }
    out.expectEof();

    string fin;
    fin.reserve(tr.size());
    tr.collect(tr.root, fin);
    if (fin != s2) chk::invalid(chk::fmt("final sequence differs from s2 (final length %d, expected %lld)", (int)fin.size(), 2 * n));

    double P;
    if (Q == 0) P = 100.0;
    else {
        double nn = (double)n, q = (double)Q;
        double Plow = 60.0 * max(0.0, (3.0 * nn - q) / (1.1 * nn));
        double r = 1.9 * nn / q;
        P = chk::bandScore(Plow, r);
    }
    chk::finish(P, chk::fmt("OK: Q=%lld, n=%lld, op5=%d, op6=%d", Q, n, used5, used6));
}
