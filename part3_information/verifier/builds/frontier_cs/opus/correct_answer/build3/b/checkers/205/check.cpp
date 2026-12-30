// Checker for problem 205 (bracket sequence transformation with operations 1-6).
// Usage: check <input> <contestant output> <reference (unused)>
//
// The current string is kept in an implicit treap of +1 ('(') / -1 (')') with subtree sums and
// minimum prefix sums, so "matching bracket" queries, insertions and deletions are O(log n).
// Each operation is checked against its textual pattern and applied as a few single-character
// edits (derivations in DECISIONS.md):
//   op1 at x  "(((A)B)C)" -> "((A)B)(C)" : s[x..x+2]="(((" ; m2=match(x+1); erase(x+2); insert '(' at m2
//   op2 at x  "((A)(B)C)" -> "((A)B)(C)" : s[x]=s[x+1]='(' ; m1=match(x+1); s[m1+1]='(' ; m2=match(m1+1);
//                                          erase(m1+1); insert '(' at m2
//   op3 at x  "(A)((B)C)" -> "((A)B)(C)" : s[x]='(' ; m1=match(x); s[m1+1]=s[m1+2]='(' ; m2=match(m1+2);
//                                          erase(m1+2); erase(m1+1); insert '(' at m2-1; insert '(' at x
//   op4 at x  "(A)(B)(C)" -> "((A)B)(C)" : s[x]='(' ; m1=match(x); s[m1+1]='(' ; m2=match(m1+1);
//                                          s[m2+1]='(' ; erase(m1+1); insert '(' at x
//   op5 at x  insert "()" at x (0<=x<=len), at most twice
//   op6 at x  s[x..x+1]="()" removed, at most twice
#include "cklib.h"
#include <vector>
#include <cstdint>
using namespace ck;

struct Treap {
    std::vector<int> L, R, sz, sum, mn;
    std::vector<uint32_t> pr;
    std::vector<signed char> val;
    int root = 0;
    uint32_t seed = 2463534242u;
    uint32_t rnd() { seed ^= seed << 13; seed ^= seed >> 17; seed ^= seed << 5; return seed; }
    explicit Treap(size_t cap) {
        L.reserve(cap + 1); R.reserve(cap + 1); sz.reserve(cap + 1); sum.reserve(cap + 1);
        mn.reserve(cap + 1); pr.reserve(cap + 1); val.reserve(cap + 1);
        // node 0 = null
        L.push_back(0); R.push_back(0); sz.push_back(0); sum.push_back(0); mn.push_back(0); pr.push_back(0); val.push_back(0);
    }
    int make(int v) {
        L.push_back(0); R.push_back(0); sz.push_back(1); sum.push_back(v); mn.push_back(v); pr.push_back(rnd()); val.push_back((signed char)v);
        return (int)val.size() - 1;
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
    // split into [0,k) and [k,..)
    void split(int t, int k, int& a, int& b) {
        if (!t) { a = b = 0; return; }
        if (sz[L[t]] >= k) { split(L[t], k, a, L[t]); b = t; pull(t); }
        else { split(R[t], k - sz[L[t]] - 1, R[t], b); a = t; pull(t); }
    }
    int merge(int a, int b) {
        if (!a || !b) return a ? a : b;
        if (pr[a] > pr[b]) { R[a] = merge(R[a], b); pull(a); return a; }
        L[b] = merge(a, L[b]); pull(b); return b;
    }
    int build(const std::string& s) {      // O(n) Cartesian-tree build
        std::vector<int> st;
        for (char c : s) {
            int t = make(c == '(' ? 1 : -1);
            int last = 0;
            while (!st.empty() && pr[st.back()] < pr[t]) { last = st.back(); st.pop_back(); }
            L[t] = last;
            if (!st.empty()) R[st.back()] = t;
            st.push_back(t);
        }
        // pull bottom-up: post-order traversal
        if (st.empty()) return 0;
        int rt = st[0];
        std::vector<std::pair<int,int>> stack;  // node, state
        stack.push_back({rt, 0});
        while (!stack.empty()) {
            auto& [t, s2] = stack.back();
            if (s2 == 0) { s2 = 1; if (L[t]) stack.push_back({L[t], 0}); }
            else if (s2 == 1) { s2 = 2; if (R[t]) stack.push_back({R[t], 0}); }
            else { pull(t); stack.pop_back(); }
        }
        return rt;
    }
    int size() const { return sz[root]; }
    int at(int i) const {   // value at index i
        int t = root;
        for (;;) {
            int ls = sz[L[t]];
            if (i < ls) t = L[t];
            else if (i == ls) return val[t];
            else { i -= ls + 1; t = R[t]; }
        }
    }
    // first index j (0-based within subtree t) such that prefix sum of [0..j] <= target; -1 if none
    int firstLE(int t, int target) const {
        int base = 0;
        if (!t || mn[t] > target) return -1;
        for (;;) {
            int l = L[t];
            if (l && mn[l] <= target) { t = l; continue; }
            int here = sum[l] + val[t];
            if (here <= target) return base + sz[l];
            target -= here;
            base += sz[l] + 1;
            t = R[t];
        }
    }
    // First index j >= start (local to subtree t) with acc + sum(start..j) <= target, or -1;
    // acc is advanced by the sum of the scanned part. O(log n) without restructuring the tree.
    int findFrom(int t, int start, int target, int& acc) const {
        if (!t) return -1;
        if (start <= 0) {
            if (acc + mn[t] > target) { acc += sum[t]; return -1; }
            int j = firstLE(t, target - acc);
            return j;   // acc no longer needed once found
        }
        int ls = sz[L[t]];
        if (start > ls) {
            int r = findFrom(R[t], start - ls - 1, target, acc);
            return r < 0 ? -1 : ls + 1 + r;
        }
        if (start < ls) {
            int r = findFrom(L[t], start, target, acc);
            if (r >= 0) return r;
        }
        acc += val[t];
        if (acc <= target) return ls;
        int r = findFrom(R[t], 0, target, acc);
        return r < 0 ? -1 : ls + 1 + r;
    }
    // index of the ')' matching the '(' at index i (string assumed balanced) ; -1 if none
    int match(int i) const {
        int acc = 0;
        return findFrom(root, i + 1, -1, acc);
    }
    void erase(int i) {
        int a, b, c;
        split(root, i, a, b);
        split(b, 1, b, c);
        root = merge(a, c);
    }
    void insert(int i, int v) {
        int a, b;
        split(root, i, a, b);
        root = merge(merge(a, make(v)), b);
    }
    void collect(std::string& out) const {
        out.clear();
        std::vector<int> st;
        int t = root;
        while (t || !st.empty()) {
            while (t) { st.push_back(t); t = L[t]; }
            t = st.back(); st.pop_back();
            out.push_back(val[t] > 0 ? '(' : ')');
            t = R[t];
        }
    }
};

static bool balanced(const std::string& s) {
    long long b = 0;
    for (char c : s) {
        if (c == '(') ++b; else if (c == ')') { if (--b < 0) return false; } else return false;
    }
    return b == 0;
}

int main(int argc, char** argv) {
    if (argc < 3) judgeError("usage: check in out [ref]");
    Reader in(argv[1]);
    if (!in.ok()) judgeError("cannot open input");
    long long n = inInt(in, "n");
    std::string s1, s2;
    if (in.token(s1, 1 << 24) != 1 || in.token(s2, 1 << 24) != 1) judgeError("cannot read s1/s2");
    if (n < 1 || (long long)s1.size() != 2 * n || (long long)s2.size() != 2 * n || !balanced(s1) || !balanced(s2))
        judgeError("malformed input");

    Reader out(argv[2]);
    if (!out.ok()) reject("cannot open contestant output");
    long long Q = needInt(out, 0, 3 * n, "Q (must satisfy 0 <= Q <= 3n)");
    Treap T((size_t)(2 * n + 2 * Q + 16));
    T.root = T.build(s1);
    int used5 = 0, used6 = 0;
    auto bad = [&](long long k, const std::string& why) {
        reject("operation " + std::to_string(k + 1) + ": " + why);
    };
    for (long long k = 0; k < Q; ++k) {
        long long op = needInt(out, 1, 6, "op (1..6)");
        long long len = T.size();
        long long x = needInt(out, LLONG_MIN / 4, LLONG_MAX / 4, "x");
        auto open = [&](long long i) { return i >= 0 && i < len && T.at((int)i) == 1; };
        auto close = [&](long long i) { return i >= 0 && i < len && T.at((int)i) == -1; };
        if (op == 1) {
            if (!(open(x) && open(x + 1) && open(x + 2))) bad(k, "op1 needs \"(((\" at x");
            int m2 = T.match((int)x + 1);
            if (m2 < 0) bad(k, "unbalanced (internal)");
            T.erase((int)x + 2);
            T.insert(m2, 1);
        } else if (op == 2) {
            if (!(open(x) && open(x + 1))) bad(k, "op2 needs \"((\" at x");
            int m1 = T.match((int)x + 1);
            if (m1 < 0 || !open(m1 + 1)) bad(k, "op2 pattern ((A)(B)C) does not match at x");
            int m2 = T.match(m1 + 1);
            T.erase(m1 + 1);
            T.insert(m2, 1);
        } else if (op == 3) {
            if (!open(x)) bad(k, "op3 needs '(' at x");
            int m1 = T.match((int)x);
            if (m1 < 0 || !open(m1 + 1) || !open(m1 + 2)) bad(k, "op3 pattern (A)((B)C) does not match at x");
            int m2 = T.match(m1 + 2);
            T.erase(m1 + 2);
            T.erase(m1 + 1);
            T.insert(m2 - 1, 1);
            T.insert((int)x, 1);
        } else if (op == 4) {
            if (!open(x)) bad(k, "op4 needs '(' at x");
            int m1 = T.match((int)x);
            if (m1 < 0 || !open(m1 + 1)) bad(k, "op4 pattern (A)(B)(C) does not match at x");
            int m2 = T.match(m1 + 1);
            if (m2 < 0 || !open(m2 + 1)) bad(k, "op4 pattern (A)(B)(C) does not match at x");
            T.erase(m1 + 1);
            T.insert((int)x, 1);
        } else if (op == 5) {
            if (++used5 > 2) bad(k, "op5 used more than 2 times");
            if (x < 0 || x > len) bad(k, "op5 position out of range");
            T.insert((int)x, -1);
            T.insert((int)x, 1);
        } else {  // op 6
            if (++used6 > 2) bad(k, "op6 used more than 2 times");
            if (!(open(x) && close(x + 1))) bad(k, "op6 needs \"()\" at x");
            T.erase((int)x + 1);
            T.erase((int)x);
        }
    }
    needEOF(out);
    std::string fin;
    T.collect(fin);
    if (fin != s2) {
        if (fin.size() != s2.size()) reject("final length " + std::to_string(fin.size()) + " differs from 2n");
        size_t i = 0;
        while (i < fin.size() && fin[i] == s2[i]) ++i;
        reject("final sequence differs from s2 (first difference at index " + std::to_string(i) + ")");
    }

    double P;
    if (Q == 0) P = 100.0;
    else {
        double plow = 60.0 * std::max(0.0, (3.0 * n - (double)Q) / (1.1 * n));
        P = (plow <= 60.0) ? plow : upperBand(1.9 * n / (double)Q);
    }
    finish(P, "OK Q=" + std::to_string(Q) + " n=" + std::to_string(n));
}
