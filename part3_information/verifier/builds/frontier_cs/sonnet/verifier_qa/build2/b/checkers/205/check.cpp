// Problem 205: transform parenthesis sequence s1 into s2 with rotation-like operations 1-4 and
// at most two insertions / removals of "()".  Operations are simulated on an implicit treap that keeps
// +1/-1 values with (sum, min-prefix) aggregates so that matching brackets are found in O(log n).
#include "common.h"
using namespace cc;

static const int INF = 1 << 29;

struct Treap {
    std::vector<int> Lc, Rc, sz, sum, mn;
    std::vector<unsigned> pri;
    std::vector<signed char> val;
    std::vector<int> freelist;
    int root = 0;
    unsigned long long rng = 88172645463325252ULL;

    explicit Treap(size_t cap) {
        Lc.reserve(cap + 8); Rc.reserve(cap + 8); sz.reserve(cap + 8); sum.reserve(cap + 8);
        mn.reserve(cap + 8); pri.reserve(cap + 8); val.reserve(cap + 8);
        push_node(0);          // node 0 = null
        sz[0] = 0; sum[0] = 0; mn[0] = INF;
    }
    unsigned rnd() { rng ^= rng << 13; rng ^= rng >> 7; rng ^= rng << 17; return (unsigned)(rng >> 16); }
    void push_node(int v) {
        Lc.push_back(0); Rc.push_back(0); sz.push_back(1); sum.push_back(v); mn.push_back(v);
        pri.push_back(rnd()); val.push_back((signed char)v);
    }
    int newnode(int v) {
        int t;
        if (!freelist.empty()) {
            t = freelist.back(); freelist.pop_back();
            Lc[t] = Rc[t] = 0; sz[t] = 1; sum[t] = v; mn[t] = v; pri[t] = rnd(); val[t] = (signed char)v;
        } else {
            push_node(v);
            t = (int)Lc.size() - 1;
        }
        return t;
    }
    void upd(int t) {
        int l = Lc[t], r = Rc[t];
        sz[t] = sz[l] + sz[r] + 1;
        sum[t] = sum[l] + val[t] + sum[r];
        int m = sum[l] + val[t];
        if (mn[l] < m) m = mn[l];
        if (mn[r] < INF && sum[l] + val[t] + mn[r] < m) m = sum[l] + val[t] + mn[r];
        mn[t] = m;
    }
    void split(int t, int k, int& a, int& b) {      // first k elements -> a
        if (!t) { a = b = 0; return; }
        if (sz[Lc[t]] >= k) {
            split(Lc[t], k, a, Lc[t]);
            b = t; upd(t);
        } else {
            split(Rc[t], k - sz[Lc[t]] - 1, Rc[t], b);
            a = t; upd(t);
        }
    }
    int merge(int a, int b) {
        if (!a) return b;
        if (!b) return a;
        if (pri[a] > pri[b]) { Rc[a] = merge(Rc[a], b); upd(a); return a; }
        Lc[b] = merge(a, Lc[b]); upd(b); return b;
    }
    int size() const { return sz[root]; }
    int at(int i) const {                           // value at index i
        int t = root;
        while (t) {
            int s = sz[Lc[t]];
            if (i < s) t = Lc[t];
            else if (i == s) return val[t];
            else { i -= s + 1; t = Rc[t]; }
        }
        return 0;
    }
    int prefix(int i) const {                       // sum of elements [0, i)
        int t = root, acc = 0;
        while (t && i > 0) {
            int s = sz[Lc[t]];
            if (i <= s) t = Lc[t];
            else { acc += sum[Lc[t]] + val[t]; i -= s + 1; t = Rc[t]; }
        }
        return acc;
    }
    // smallest index j >= lo in the subtree with acc + (prefix sum inside subtree up to j) <= tgt, or -1
    int findFirst(int t, int lo, int tgt, int acc) const {
        if (!t) return -1;
        int sl = sz[Lc[t]];
        if (lo < sl && Lc[t] && mn[Lc[t]] < INF && acc + mn[Lc[t]] <= tgt) {
            int r = findFirst(Lc[t], lo, tgt, acc);
            if (r >= 0) return r;
        }
        int accl = acc + sum[Lc[t]] + val[t];
        if (lo <= sl && accl <= tgt) return sl;
        if (Rc[t] && mn[Rc[t]] < INF && accl + mn[Rc[t]] <= tgt) {
            int r = findFirst(Rc[t], std::max(0, lo - sl - 1), tgt, accl);
            if (r >= 0) return r + sl + 1;
        }
        return -1;
    }
    // index of the ')' matching the '(' at index i, or -1
    int match(int i) const {
        int base = prefix(i);
        return findFirst(root, i + 1, base, 0);
    }
    void erase(int i) {
        int a, b, m, c;
        split(root, i, a, b);
        split(b, 1, m, c);
        if (m) freelist.push_back(m);
        root = merge(a, c);
    }
    void insert(int i, int v) {
        int a, b;
        split(root, i, a, b);
        root = merge(merge(a, newnode(v)), b);
    }
    void collect(int t, std::string& out) const {   // iterative in-order
        std::vector<int> st;
        int cur = t;
        while (cur || !st.empty()) {
            while (cur) { st.push_back(cur); cur = Lc[cur]; }
            cur = st.back(); st.pop_back();
            out.push_back(val[cur] > 0 ? '(' : ')');
            cur = Rc[cur];
        }
    }
};

void run(const char* inPath, const char* outPath, const char*) {
    Input in(inPath);
    long long n = in.ll();
    std::string s1 = in.word(), s2 = in.word();
    if (n < 1 || (long long)s1.size() != 2 * n || (long long)s2.size() != 2 * n) { printf("INTERNAL: bad input\n"); done(0.0); }

    Reader R;
    if (!R.open(outPath)) invalid("cannot open output");
    long long Q;
    if (!rd_int(R, Q)) invalid("bad operation count");
    if (Q < 0 || Q > 3 * n) invalid("Q out of [0,3n]");

    Treap T((size_t)(2 * n + 16));
    for (char ch : s1) T.root = T.merge(T.root, T.newnode(ch == '(' ? 1 : -1));

    int cnt5 = 0, cnt6 = 0;
    for (long long k = 0; k < Q; k++) {
        long long op, x;
        if (!rd_int(R, op) || !rd_int(R, x)) invalid("missing / malformed operation line");
        if (op < 1 || op > 6) invalid("operation id outside 1..6");
        int len = T.size();
        if (x < 0 || x >= (long long)len + 1) invalid("position out of range");
        int xi = (int)x;
        if (op == 5) {
            if (++cnt5 > 2) invalid("operation 5 used more than twice");
            T.insert(xi, 1);
            T.insert(xi + 1, -1);
        } else if (op == 6) {
            if (++cnt6 > 2) invalid("operation 6 used more than twice");
            if (xi + 1 >= len || T.at(xi) != 1 || T.at(xi + 1) != -1) invalid("op 6: no \"()\" at the position");
            T.erase(xi);
            T.erase(xi);
        } else if (op == 1) {
            if (xi + 2 >= len || T.at(xi) != 1 || T.at(xi + 1) != 1 || T.at(xi + 2) != 1) invalid("op 1: pattern not present");
            int e = T.match(xi + 1);
            if (e < 0) invalid("internal: unmatched bracket");
            T.erase(xi);
            T.insert(e, 1);
        } else if (op == 2) {
            if (xi + 1 >= len || T.at(xi) != 1 || T.at(xi + 1) != 1) invalid("op 2: pattern not present");
            int m1 = T.match(xi + 1);
            if (m1 < 0 || m1 + 1 >= len || T.at(m1 + 1) != 1) invalid("op 2: pattern not present");
            int m2 = T.match(m1 + 1);
            if (m2 < 0) invalid("internal: unmatched bracket");
            T.erase(m1 + 1);
            T.insert(m2, 1);
        } else if (op == 3) {
            if (xi >= len || T.at(xi) != 1) invalid("op 3: pattern not present");
            int m1 = T.match(xi);
            if (m1 < 0 || m1 + 2 >= len || T.at(m1 + 1) != 1 || T.at(m1 + 2) != 1) invalid("op 3: pattern not present");
            int m3 = T.match(m1 + 2);
            if (m3 < 0) invalid("internal: unmatched bracket");
            T.erase(m1 + 1);
            T.insert(xi, 1);
            T.erase(m1 + 2);
            T.insert(m3, 1);
        } else {  // op 4
            if (xi >= len || T.at(xi) != 1) invalid("op 4: pattern not present");
            int m1 = T.match(xi);
            if (m1 < 0 || m1 + 1 >= len || T.at(m1 + 1) != 1) invalid("op 4: pattern not present");
            int m2 = T.match(m1 + 1);
            if (m2 < 0 || m2 + 1 >= len || T.at(m2 + 1) != 1) invalid("op 4: pattern not present");
            T.erase(m1 + 1);
            T.insert(xi, 1);
        }
    }
    if (!R.rest_blank()) invalid("extra content after Q operations");
    std::string fin;
    fin.reserve((size_t)T.size());
    T.collect(T.root, fin);
    if (fin != s2) invalid("final sequence differs from s2");

    printf("Q=%lld n=%lld\n", Q, n);
    if (Q == 0) done(100.0);
    double q = (double)Q, nn = (double)n;
    double Plow = 60.0 * std::max(0.0, (3.0 * nn - q) / (1.1 * nn));
    double P = (Plow <= 60.0) ? Plow : std::min(100.0, 60.0 + ln_(1.9 * nn / q));
    done(P);
}
