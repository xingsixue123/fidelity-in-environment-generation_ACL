// Checker for problem 205 "Sequence Transformation" (bracket rewriting ops).
// Usage: check <input> <contestant output> [reference file (unused)]
// The bracket string is kept in an implicit treap storing, per subtree, the
// size, the +1/-1 sum and the minimum prefix sum, so every operation (pattern
// test, matching-bracket search, character moves) costs O(log n).
#include <algorithm>
#include <cstdint>
#include <random>
#include <string>
#include <vector>

#include "chk.h"
using namespace chk;

namespace {

struct Treap {
    std::vector<int> L, R, sz, val, sum, mn;
    std::vector<uint32_t> pri;
    int root = 0;
    std::mt19937 rng{20240607u};

    explicit Treap(size_t cap) : L(cap, 0), R(cap, 0), sz(cap, 0), val(cap, 0), sum(cap, 0), mn(cap, 0), pri(cap, 0) {}

    int newNode(int id, int v) {
        L[id] = R[id] = 0;
        val[id] = v;
        pri[id] = rng();
        pull(id);
        return id;
    }
    void pull(int t) {
        int l = L[t], r = R[t];
        sz[t] = 1 + sz[l] + sz[r];
        sum[t] = sum[l] + val[t] + sum[r];
        int m = sum[l] + val[t];
        if (l && mn[l] < m) m = mn[l];
        if (r && sum[l] + val[t] + mn[r] < m) m = sum[l] + val[t] + mn[r];
        mn[t] = m;
    }
    // a gets the first k elements of t.
    void split(int t, int k, int& a, int& b) {
        if (!t) {
            a = b = 0;
            return;
        }
        if (sz[L[t]] >= k) {
            split(L[t], k, a, L[t]);
            b = t;
        } else {
            split(R[t], k - sz[L[t]] - 1, R[t], b);
            a = t;
        }
        pull(t);
    }
    int merge(int a, int b) {
        if (!a || !b) return a ? a : b;
        if (pri[a] > pri[b]) {
            R[a] = merge(R[a], b);
            pull(a);
            return a;
        }
        L[b] = merge(a, L[b]);
        pull(b);
        return b;
    }
    int size() const { return sz[root]; }
    int at(int i) const {  // value (+1 / -1) at position i
        int t = root;
        while (t) {
            int ls = sz[L[t]];
            if (i < ls)
                t = L[t];
            else if (i == ls)
                return val[t];
            else {
                i -= ls + 1;
                t = R[t];
            }
        }
        return 0;
    }
    // Smallest index p in subtree t whose inclusive prefix sum is <= thr, or -1.
    int findFirst(int t, int thr) const {
        if (!t || mn[t] > thr) return -1;
        int idx = 0, acc = 0;
        while (t) {
            int l = L[t];
            if (l && acc + mn[l] <= thr) {
                t = l;
                continue;
            }
            acc += sum[l];
            idx += sz[l];
            acc += val[t];
            if (acc <= thr) return idx;
            idx += 1;
            t = R[t];
        }
        return -1;
    }
    // Index of the ')' matching the '(' at position i (requires at(i) == +1).
    int match(int i) {
        int a, b;
        split(root, i, a, b);
        int p = findFirst(b, 0);
        root = merge(a, b);
        return p < 0 ? -1 : i + p;
    }
    int erase(int pos) {
        int a, b, m, c;
        split(root, pos, a, b);
        split(b, 1, m, c);
        root = merge(a, c);
        return m;
    }
    void insert(int pos, int node) {
        L[node] = R[node] = 0;
        pull(node);
        int a, b;
        split(root, pos, a, b);
        root = merge(merge(a, node), b);
    }
    void collect(std::string& out) const {
        out.clear();
        std::vector<int> st;
        int t = root;
        while (t || !st.empty()) {
            while (t) {
                st.push_back(t);
                t = L[t];
            }
            t = st.back();
            st.pop_back();
            out.push_back(val[t] > 0 ? '(' : ')');
            t = R[t];
        }
    }
};

}  // namespace

int main(int argc, char** argv) {
    if (argc < 3) finish(0, "usage: check <in> <out> [ref]");
    Reader in(argv[1]);
    long long n = needInt(in, 1, 10000000, "n (input)");
    std::string s1, s2;
    if (!in.next(s1, static_cast<size_t>(2 * n + 8)) || !in.next(s2, static_cast<size_t>(2 * n + 8)))
        finish(0, "bad input: missing strings");
    if (static_cast<long long>(s1.size()) != 2 * n || static_cast<long long>(s2.size()) != 2 * n)
        finish(0, "input strings do not have length 2n");

    Reader out(argv[2]);
    if (!out.ok()) reject("cannot open output");
    long long Q = needInt(out, 0, 3 * n, "Q (must be in [0, 3n])");

    Treap tr(static_cast<size_t>(2 * n + 8));
    int nextId = 1;
    for (long long i = 0; i < 2 * n; ++i)
        tr.root = tr.merge(tr.root, tr.newNode(nextId++, s1[i] == '(' ? 1 : -1));

    int used5 = 0, used6 = 0;
    char b[200];
    for (long long q = 1; q <= Q; ++q) {
        long long op = needInt(out, 1, 6, "op");
        long long x = needInt(out, 0, 1000000000LL, "x");
        int len = tr.size();
        auto bad = [&](const char* why) {
            std::snprintf(b, sizeof b, "operation %lld (op %lld at %lld) is not applicable: %s", q, op, x, why);
            reject(b);
        };
        if (op == 5) {
            if (used5 >= 2) bad("op 5 used more than 2 times");
            if (x > len) bad("position out of range");
            ++used5;
            int o = tr.newNode(nextId++, 1), c = tr.newNode(nextId++, -1);
            tr.insert(static_cast<int>(x), o);
            tr.insert(static_cast<int>(x) + 1, c);
            continue;
        }
        if (op == 6) {
            if (used6 >= 2) bad("op 6 used more than 2 times");
            if (x + 1 >= len) bad("position out of range");
            if (tr.at(static_cast<int>(x)) != 1 || tr.at(static_cast<int>(x) + 1) != -1) bad("no \"()\" at x");
            ++used6;
            tr.erase(static_cast<int>(x) + 1);
            tr.erase(static_cast<int>(x));
            continue;
        }
        if (x >= len) bad("position out of range");
        int X = static_cast<int>(x);
        if (tr.at(X) != 1) bad("s[x] is not '('");
        if (op == 1) {  // (((A)B)C) -> ((A)B)(C)
            if (X + 2 >= len || tr.at(X + 1) != 1 || tr.at(X + 2) != 1) bad("pattern (((A)B)C) not found");
            int j = tr.match(X + 1);
            if (j < 0) bad("unbalanced");
            int node = tr.erase(X);
            tr.insert(j, node);
        } else if (op == 2) {  // ((A)(B)C) -> ((A)B)(C)
            if (X + 1 >= len || tr.at(X + 1) != 1) bad("pattern ((A)(B)C) not found");
            int m1 = tr.match(X + 1);
            if (m1 < 0) bad("unbalanced");
            int k = m1 + 1;
            if (k >= len || tr.at(k) != 1) bad("pattern ((A)(B)C) not found");
            int e = tr.match(k);
            if (e < 0) bad("unbalanced");
            int node = tr.erase(k);
            tr.insert(e, node);
        } else if (op == 3) {  // (A)((B)C) -> ((A)B)(C)
            int m0 = tr.match(X);
            if (m0 < 0) bad("unbalanced");
            int y = m0 + 1;
            if (y + 1 >= len || tr.at(y) != 1 || tr.at(y + 1) != 1) bad("pattern (A)((B)C) not found");
            int e = tr.match(y + 1);
            if (e < 0) bad("unbalanced");
            int n1 = tr.erase(y + 1);
            int n2 = tr.erase(y);
            tr.insert(X, n2);
            tr.insert(e, n1);
        } else {  // op 4: (A)(B)(C) -> ((A)B)(C)
            int m0 = tr.match(X);
            if (m0 < 0) bad("unbalanced");
            int y = m0 + 1;
            if (y >= len || tr.at(y) != 1) bad("pattern (A)(B)(C) not found");
            int m1 = tr.match(y);
            if (m1 < 0) bad("unbalanced");
            int z = m1 + 1;
            if (z >= len || tr.at(z) != 1) bad("pattern (A)(B)(C) not found");
            int node = tr.erase(y);
            tr.insert(X, node);
        }
    }
    needEof(out);

    std::string fin;
    tr.collect(fin);
    if (fin != s2) reject("final sequence differs from s2");

    double dn = static_cast<double>(n), dq = static_cast<double>(Q);
    std::snprintf(b, sizeof b, "valid: Q=%lld, n=%lld", Q, n);
    if (Q == 0) finish(100, b);
    double low = 60.0 * std::max(0.0, (3.0 * dn - dq) / (1.1 * dn));
    finish(bandScore(low, 1.9 * dn / dq), b);
}
