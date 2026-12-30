// Problem 205 - parenthesis sequence transformation. No reference file needed (reference is 1.9*n).
//
// The sequence is kept in an implicit treap (size, sum of +-1, minimum prefix sum), so a match query and a
// local rewrite cost O(log n).  For ops 1-4 the pattern is located deterministically from x (A, B, C are
// uniquely determined by the nested-block structure) and the rewrite is a re-ordering of a few pieces.
#include "common.h"

struct Treap {
    vector<int> lc, rc, sz, sum, mn;
    vector<unsigned> pri;
    vector<signed char> val;
    int cnt = 0, root = 0;
    mt19937 rng;
    static const int INF = 1 << 29;
    explicit Treap(size_t cap) : lc(cap + 1), rc(cap + 1), sz(cap + 1), sum(cap + 1), mn(cap + 1), pri(cap + 1), val(cap + 1), rng(712367u) {
        sz[0] = 0;
        sum[0] = 0;
        mn[0] = INF;
    }
    int make(int v) {
        int t = ++cnt;
        lc[t] = rc[t] = 0;
        sz[t] = 1;
        sum[t] = v;
        mn[t] = v;
        pri[t] = rng();
        val[t] = (signed char)v;
        return t;
    }
    void pull(int t) {
        int l = lc[t], r = rc[t];
        sz[t] = sz[l] + 1 + sz[r];
        int sl = sum[l] + val[t];
        sum[t] = sl + sum[r];
        int m = sl;
        if (l) m = min(m, mn[l]);
        if (r) m = min(m, sl + mn[r]);
        mn[t] = m;
    }
    void split(int t, int k, int& a, int& b) {  // first k elements -> a
        if (!t) { a = b = 0; return; }
        if (sz[lc[t]] >= k) {
            split(lc[t], k, a, lc[t]);
            b = t;
        } else {
            split(rc[t], k - sz[lc[t]] - 1, rc[t], b);
            a = t;
        }
        pull(t);
    }
    int merge(int a, int b) {
        if (!a) return b;
        if (!b) return a;
        if (pri[a] > pri[b]) {
            rc[a] = merge(rc[a], b);
            pull(a);
            return a;
        }
        lc[b] = merge(a, lc[b]);
        pull(b);
        return b;
    }
    int len() const { return sz[root]; }
    int charAt(int i) const {  // +1 for '(' and -1 for ')'
        int t = root;
        while (t) {
            int ls = sz[lc[t]];
            if (i < ls) t = lc[t];
            else if (i == ls) return val[t];
            else i -= ls + 1, t = rc[t];
        }
        return 0;
    }
    // smallest k such that the first k+1 elements of subtree t sum to <= 0 (or -1)
    int firstLE0(int t) const {
        int idx = 0, acc = 0;
        while (t) {
            int l = lc[t];
            if (l && acc + mn[l] <= 0) { t = l; continue; }
            acc += sum[l] + val[t];
            idx += sz[l];
            if (acc <= 0) return idx;
            idx++;
            t = rc[t];
        }
        return -1;
    }
    int matchOf(int p) {  // p holds '('
        int a, b;
        split(root, p, a, b);
        int k = firstLE0(b);
        root = merge(a, b);
        return k < 0 ? -1 : p + k;
    }
    // cut the sequence at the given increasing absolute positions; returns cuts.size()+1 pieces
    vector<int> cutAt(const vector<int>& cuts) {
        vector<int> parts;
        int rest = root, prev = 0;
        for (int c : cuts) {
            int a;
            split(rest, c - prev, a, rest);
            parts.push_back(a);
            prev = c;
        }
        parts.push_back(rest);
        return parts;
    }
    void join(const vector<int>& parts, const vector<int>& order) {
        int r = 0;
        for (int i : order) r = merge(r, parts[i]);
        root = r;
    }
};

int main(int argc, char** argv) {
    if (argc < 3) { printf("usage\n"); print_points(0); return 0; }
    string n_s, s1, s2;
    {
        FILE* f = fopen(argv[1], "rb");
        if (!f) finishMsg(0, "bad input file");
        string all;
        char b[1 << 16];
        size_t k;
        while ((k = fread(b, 1, sizeof b, f)) > 0) all.append(b, k);
        fclose(f);
        auto t = splitTokens(all);
        if (t.size() < 3) finishMsg(0, "bad input file");
        n_s = t[0]; s1 = t[1]; s2 = t[2];
    }
    ll n;
    if (!parseLL(n_s, n) || n < 1 || (ll)s1.size() != 2 * n || (ll)s2.size() != 2 * n) finishMsg(0, "bad input file");

    TokenReader tr(argv[2]);
    if (!tr.ok()) INVALID("cannot open output");
    ll Q;
    int s = readInt(tr, 0, 3 * n, Q);
    if (s != RD_OK) INVALID("Q: %s", rname(s));

    Treap T(2 * n + 16);
    for (char c : s1) T.root = T.merge(T.root, T.make(c == '(' ? 1 : -1));

    int used5 = 0, used6 = 0;
    for (ll q = 0; q < Q; q++) {
        ll op, xx;
        s = readInt(tr, 1, 6, op);
        if (s != RD_OK) INVALID("operation %lld type: %s", q + 1, rname(s));
        s = readInt(tr, 0, 4 * n + 100, xx);
        if (s != RD_OK) INVALID("operation %lld position: %s", q + 1, rname(s));
        int x = (int)xx, len = T.len();
        auto bad = [&](const char* why) { INVALID("operation %lld (op %lld at %lld): %s", q + 1, op, xx, why); };
        if (op == 5) {
            if (++used5 > 2) bad("op 5 used more than twice");
            if (x > len) bad("insert position beyond the end");
            int a, b;
            T.split(T.root, x, a, b);
            int m = T.merge(T.merge(a, T.make(1)), T.make(-1));
            T.root = T.merge(m, b);
            continue;
        }
        if (op == 6) {
            if (++used6 > 2) bad("op 6 used more than twice");
            if (x + 2 > len) bad("remove position out of range");
            if (T.charAt(x) != 1 || T.charAt(x + 1) != -1) bad("no \"()\" at this position");
            auto parts = T.cutAt({x, x + 2});
            T.join(parts, {0, 2});
            continue;
        }
        if (x >= len) bad("position out of range");
        if (T.charAt(x) != 1) bad("pattern must start with '('");
        if (op == 1) {  // p(((A)B)C)q -> p((A)B)(C)q
            if (x + 2 >= len || T.charAt(x + 1) != 1 || T.charAt(x + 2) != 1) bad("pattern does not match");
            int f = T.matchOf(x + 1);
            if (f < 0) bad("unbalanced");
            auto parts = T.cutAt({x, x + 1, f + 1});
            T.join(parts, {0, 2, 1, 3});
        } else if (op == 2) {  // p((A)(B)C)q -> p((A)B)(C)q
            if (x + 1 >= len || T.charAt(x + 1) != 1) bad("pattern does not match");
            int e1 = T.matchOf(x + 1);
            if (e1 < 0 || e1 + 1 >= len || T.charAt(e1 + 1) != 1) bad("pattern does not match");
            int e2 = T.matchOf(e1 + 1);
            if (e2 < 0) bad("unbalanced");
            auto parts = T.cutAt({e1 + 1, e1 + 2, e2 + 1});
            T.join(parts, {0, 2, 1, 3});
        } else if (op == 3) {  // p(A)((B)C)q -> p((A)B)(C)q
            int e1 = T.matchOf(x);
            if (e1 < 0 || e1 + 2 >= len || T.charAt(e1 + 1) != 1 || T.charAt(e1 + 2) != 1) bad("pattern does not match");
            int z = T.matchOf(e1 + 2);
            if (z < 0) bad("unbalanced");
            auto parts = T.cutAt({x, x + 1, e1, e1 + 1, e1 + 2, e1 + 3, z, z + 1});
            T.join(parts, {0, 1, 4, 2, 3, 6, 7, 5, 8});
        } else {  // op 4: p(A)(B)(C)q -> p((A)B)(C)q
            int e1 = T.matchOf(x);
            if (e1 < 0 || e1 + 1 >= len || T.charAt(e1 + 1) != 1) bad("pattern does not match");
            int e2 = T.matchOf(e1 + 1);
            if (e2 < 0 || e2 + 1 >= len || T.charAt(e2 + 1) != 1) bad("pattern does not match");
            auto parts = T.cutAt({x + 1, e1 + 1, e1 + 2});
            T.join(parts, {0, 2, 1, 3});
        }
    }
    if (!tr.onlyWsLeft()) INVALID("extra content after the Q operations");

    // compare the final sequence with s2 (in-order traversal)
    string fin;
    fin.reserve(T.len());
    {
        vector<int> st;
        int t = T.root;
        while (t || !st.empty()) {
            while (t) { st.push_back(t); t = T.lc[t]; }
            t = st.back(); st.pop_back();
            fin += (T.val[t] == 1 ? '(' : ')');
            t = T.rc[t];
        }
    }
    if (fin != s2) INVALID("final sequence differs from s2");

    double P;
    if (Q == 0) P = 100.0;
    else if (10 * Q >= 19 * n) P = (double)(600.0L * (long double)(3 * n - Q) / (11.0L * n));
    else P = (double)min<long double>(100.0L, 60.0L + logl(1.9L * n / (long double)Q));
    finishMsg(P, "valid: Q=%lld n=%lld", Q, n);
}
