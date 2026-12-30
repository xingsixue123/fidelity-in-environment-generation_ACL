// Checker for problem 205 (bracket sequence transformation with operations 1-6).
// usage: check <input> <contestant output> [reference (unused)]
// The current sequence is kept in an implicit treap (size, sum, min prefix sum) so that every
// operation costs O(log n): bracket matching, reading a character, inserting and erasing.
#include <bits/stdc++.h>
#include "tok.h"
using namespace std;

namespace T {
const int MAXN = 2000000;
int L[MAXN], R[MAXN], sz[MAXN], sum[MAXN], mn[MAXN];
signed char val[MAXN];
unsigned pri[MAXN];
int cnt = 0;
unsigned seed = 2463534242u;
unsigned rnd() { seed ^= seed << 13; seed ^= seed >> 17; seed ^= seed << 5; return seed; }
int mk(int v) { int t = ++cnt; L[t] = R[t] = 0; sz[t] = 1; val[t] = (signed char)v; sum[t] = v; mn[t] = v; pri[t] = rnd(); return t; }
void pull(int t) {
    sz[t] = 1 + sz[L[t]] + sz[R[t]];
    sum[t] = sum[L[t]] + val[t] + sum[R[t]];
    int m = sum[L[t]] + val[t];
    if (L[t]) m = min(m, mn[L[t]]);
    if (R[t]) m = min(m, sum[L[t]] + val[t] + mn[R[t]]);
    mn[t] = m;
}
int merge(int a, int b) {
    if (!a || !b) return a ? a : b;
    if (pri[a] > pri[b]) { R[a] = merge(R[a], b); pull(a); return a; }
    L[b] = merge(a, L[b]); pull(b); return b;
}
void split(int t, int k, int &a, int &b) {  // a = first k elements
    if (!t) { a = b = 0; return; }
    if (sz[L[t]] < k) { split(R[t], k - sz[L[t]] - 1, R[t], b); a = t; pull(a); }
    else { split(L[t], k, a, L[t]); b = t; pull(b); }
}
int root = 0;
int size() { return sz[root]; }
int at(int k) {  // value at index k (0-based)
    int t = root;
    while (t) {
        if (k < sz[L[t]]) t = L[t];
        else if (k == sz[L[t]]) return val[t];
        else { k -= sz[L[t]] + 1; t = R[t]; }
    }
    return 0;
}
int firstReach(int t, int target) {  // first index whose prefix sum <= target, -1 if none
    int off = 0, acc = 0;
    while (t) {
        if (L[t] && acc + mn[L[t]] <= target) { t = L[t]; continue; }
        int here = acc + sum[L[t]] + val[t];
        if (here <= target) return off + sz[L[t]];
        acc = here; off += sz[L[t]] + 1; t = R[t];
    }
    return -1;
}
int match(int pos) {  // index of ')' matching '(' at pos, -1 if none
    int a, b;
    split(root, pos + 1, a, b);
    int y = firstReach(b, -1);
    root = merge(a, b);
    return y < 0 ? -1 : pos + 1 + y;
}
void insertAt(int pos, int v) { int a, b; split(root, pos, a, b); root = merge(merge(a, mk(v)), b); }
void eraseAt(int pos) { int a, b, c; split(root, pos, a, b); split(b, 1, b, c); root = merge(a, c); }
void collect(int t, string &s) {  // iterative in-order
    vector<int> st;
    while (t || !st.empty()) {
        while (t) { st.push_back(t); t = L[t]; }
        t = st.back(); st.pop_back();
        s.push_back(val[t] > 0 ? '(' : ')');
        t = R[t];
    }
}
}  // namespace T

int main(int argc, char **argv) {
    if (argc < 3) finish(0, "usage: check in out [ref]");
    long long n;
    string s1, s2;
    {
        TokReader in(argv[1]);
        if (!in.readInt(n, 1, 200000)) finish(0, "bad input file");  // node pool: 2n + 2*3n + 4 <= 2e6
        if (!in.next(s1, 1000000) || !in.next(s2, 1000000)) finish(0, "bad input file");
        if ((long long)s1.size() != 2 * n || (long long)s2.size() != 2 * n) finish(0, "bad input file");
    }
    TokReader out(argv[2]);
    long long Q;
    if (!out.readInt(Q, 0, 3 * n)) finish(0, "invalid: first token must be Q with 0<=Q<=3n");
    // build treap from s1 (linear-time build would also do; log-time merges are fine here)
    {
        vector<int> st;
        for (char ch : s1) {
            int t = T::mk(ch == '(' ? 1 : -1);
            int last = 0;
            while (!st.empty() && T::pri[st.back()] < T::pri[t]) { last = st.back(); st.pop_back(); }
            T::L[t] = last;
            if (!st.empty()) T::R[st.back()] = t;
            st.push_back(t);
        }
        // pull bottom-up: post-order over the Cartesian tree
        if (!st.empty()) {
            T::root = st[0];
            vector<pair<int, int>> stk{{T::root, 0}};
            while (!stk.empty()) {
                auto &[t, state] = stk.back();
                if (state == 0) { state = 1; if (T::L[t]) stk.push_back({T::L[t], 0}); }
                else if (state == 1) { state = 2; if (T::R[t]) stk.push_back({T::R[t], 0}); }
                else { T::pull(t); stk.pop_back(); }
            }
        }
    }
    const int OPEN = 1;
    int used5 = 0, used6 = 0;
    char msg[256];
    for (long long k = 0; k < Q; k++) {
        long long op, x;
        if (!out.readInt(op, 1, 6) || !out.readInt(x, -4000000000000000000LL, 4000000000000000000LL)) {
            snprintf(msg, sizeof msg, "invalid: expected Q lines 'op x' with op in 1..6 (line %lld)", k + 1);
            finish(0, msg);
        }
        long long len = T::size();
        auto bad = [&](const char *why) {
            snprintf(msg, sizeof msg, "invalid: operation %lld (op %lld at x=%lld): %s", k + 1, op, x, why);
            finish(0, msg);
        };
        if (op == 5) {
            if (++used5 > 2) bad("op 5 used more than 2 times");
            if (x < 0 || x > len) bad("position out of range");
            T::insertAt((int)x, -1);
            T::insertAt((int)x, OPEN);
            continue;
        }
        if (op == 6) {
            if (++used6 > 2) bad("op 6 used more than 2 times");
            if (x < 0 || x + 1 >= len) bad("position out of range");
            if (T::at((int)x) != OPEN || T::at((int)x + 1) != -1) bad("no \"()\" at this position");
            T::eraseAt((int)x);
            T::eraseAt((int)x);
            continue;
        }
        if (x < 0 || x >= len) bad("position out of range");
        int X = (int)x;
        if (T::at(X) != OPEN) bad("pattern does not start with '(' at x");
        if (op == 1) {  // (((A)B)C) -> ((A)B)(C)
            if (X + 2 >= len || T::at(X + 1) != OPEN || T::at(X + 2) != OPEN) bad("pattern (((A)B)C) not found");
            int e2 = T::match(X + 1);
            if (e2 < 0) bad("unbalanced");
            T::eraseAt(X);
            T::insertAt(e2, OPEN);  // C started at e2+1, now at e2 after the erase
        } else if (op == 2) {  // ((A)(B)C) -> ((A)B)(C)
            if (X + 1 >= len || T::at(X + 1) != OPEN) bad("pattern ((A)(B)C) not found");
            int e1 = T::match(X + 1);
            if (e1 < 0 || e1 + 1 >= len || T::at(e1 + 1) != OPEN) bad("pattern ((A)(B)C) not found");
            int e2 = T::match(e1 + 1);
            if (e2 < 0) bad("unbalanced");
            T::eraseAt(e1 + 1);
            T::insertAt(e2, OPEN);  // C started at e2+1, now at e2
        } else if (op == 3) {  // (A)((B)C) -> ((A)B)(C)
            int e1 = T::match(X);
            if (e1 < 0 || e1 + 2 >= len || T::at(e1 + 1) != OPEN || T::at(e1 + 2) != OPEN) bad("pattern (A)((B)C) not found");
            int e2 = T::match(e1 + 2);
            if (e2 < 0) bad("unbalanced");
            T::eraseAt(e1 + 1);
            T::insertAt(X, OPEN);   // now "((A)(B)C)": (B) starts at e1+2, its ')' at e2
            T::eraseAt(e1 + 2);
            T::insertAt(e2, OPEN);  // C starts at e2+1 after the insert
        } else {  // op 4: (A)(B)(C) -> ((A)B)(C)
            int e1 = T::match(X);
            if (e1 < 0 || e1 + 1 >= len || T::at(e1 + 1) != OPEN) bad("pattern (A)(B)(C) not found");
            int e2 = T::match(e1 + 1);
            if (e2 < 0 || e2 + 1 >= len || T::at(e2 + 1) != OPEN) bad("pattern (A)(B)(C) not found");
            T::eraseAt(e1 + 1);
            T::insertAt(X, OPEN);
        }
    }
    if (!out.atEOF()) finish(0, "invalid: extra tokens after the Q operations");
    string fin;
    fin.reserve(T::size());
    T::collect(T::root, fin);
    if (fin != s2) finish(0, "wrong: final sequence differs from s2");
    double P;
    if (Q == 0) P = 100;
    else {
        double nd = (double)n, q = (double)Q;
        double Plow = 60.0 * max(0.0, (3.0 * nd - q) / (1.1 * nd));
        P = (Plow <= 60.0) ? Plow : min(100.0, 60.0 + log(1.9 * nd / q));
    }
    snprintf(msg, sizeof msg, "OK Q=%lld n=%lld (op5 used %d, op6 used %d)", Q, n, used5, used6);
    finish(P, msg);
}
