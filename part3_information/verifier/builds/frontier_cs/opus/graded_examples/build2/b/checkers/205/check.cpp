// Checker for problem 205: transform bracket sequence s1 into s2 with operations 1..6.
#include "tok.h"
#include <vector>
#include <string>
#include <algorithm>
#include <random>

// Implicit treap over characters (+1 for '(' and -1 for ')') with subtree sum and min prefix.
struct Treap {
    std::vector<int> L, R, sz, sum, mn, val; std::vector<unsigned> pr;
    std::mt19937 rng{20240607u};
    int newNode(int v) {
        L.push_back(0); R.push_back(0); sz.push_back(1); sum.push_back(v); mn.push_back(v); val.push_back(v); pr.push_back(rng());
        return (int)val.size() - 1;
    }
    Treap() { L.reserve(1 << 19); R.reserve(1 << 19); sz.reserve(1 << 19); sum.reserve(1 << 19); mn.reserve(1 << 19); val.reserve(1 << 19); pr.reserve(1 << 19);
        L.push_back(0); R.push_back(0); sz.push_back(0); sum.push_back(0); mn.push_back(1 << 29); val.push_back(0); pr.push_back(0); }
    void pull(int t) {
        int l = L[t], r = R[t];
        sz[t] = sz[l] + 1 + sz[r];
        sum[t] = sum[l] + val[t] + sum[r];
        int m = l ? mn[l] : (1 << 29);
        m = std::min(m, sum[l] + val[t]);
        if (r) m = std::min(m, sum[l] + val[t] + mn[r]);
        mn[t] = m;
    }
    int merge(int a, int b) {
        if (!a || !b) return a ? a : b;
        if (pr[a] > pr[b]) { R[a] = merge(R[a], b); pull(a); return a; }
        L[b] = merge(a, L[b]); pull(b); return b;
    }
    // split into first k elements and the rest
    void split(int t, int k, int &a, int &b) {
        if (!t) { a = b = 0; return; }
        if (sz[L[t]] < k) { split(R[t], k - sz[L[t]] - 1, R[t], b); a = t; pull(a); }
        else { split(L[t], k, a, L[t]); b = t; pull(b); }
    }
    int build(const std::string &s) {
        // linear-time Cartesian-tree build (max-heap on priority), then bottom-up recompute
        std::vector<int> st;
        for (char c : s) {
            int x = newNode(c == '(' ? 1 : -1), last = 0;
            while (!st.empty() && pr[st.back()] < pr[x]) { last = st.back(); st.pop_back(); }
            L[x] = last;
            if (!st.empty()) R[st.back()] = x;
            st.push_back(x);
        }
        int root = st.empty() ? 0 : st.front();
        fix(root);
        return root;
    }
    void fix(int t) {  // iterative post-order pull
        std::vector<std::pair<int,int>> stk; if (!t) return; stk.push_back({t, 0});
        while (!stk.empty()) {
            auto &[x, st] = stk.back();
            if (st == 0) { st = 1; if (L[x]) stk.push_back({L[x], 0}); }
            else if (st == 1) { st = 2; if (R[x]) stk.push_back({R[x], 0}); }
            else { pull(x); stk.pop_back(); }
        }
    }
    int charAt(int t, int k) {  // value at index k
        while (t) {
            if (k < sz[L[t]]) t = L[t];
            else if (k == sz[L[t]]) return val[t];
            else { k -= sz[L[t]] + 1; t = R[t]; }
        }
        return 0;
    }
    int prefix(int t, int k) {  // sum of first k elements
        int s = 0;
        while (t && k > 0) {
            if (k <= sz[L[t]]) t = L[t];
            else { s += sum[L[t]] + val[t]; k -= sz[L[t]] + 1; t = R[t]; }
        }
        return s;
    }
    // first index i (0-based) in t such that prefix(i+1) <= target; -1 if none
    int firstBelow(int t, int target) {
        int base = 0, idx = 0;
        while (t) {
            int l = L[t];
            if (l && base + mn[l] <= target) { t = l; continue; }
            int here = base + sum[l] + val[t];
            if (here <= target) return idx + sz[l];
            base = here; idx += sz[l] + 1; t = R[t];
        }
        return -1;
    }
    void collect(int t, std::string &out) {
        std::vector<int> stk; int cur = t;
        while (cur || !stk.empty()) {
            while (cur) { stk.push_back(cur); cur = L[cur]; }
            cur = stk.back(); stk.pop_back();
            out.push_back(val[cur] > 0 ? '(' : ')');
            cur = R[cur];
        }
    }
};

Treap T; int root;
int len() { return T.sz[root]; }
int chr(int i) { return T.charAt(root, i); }       // +1 '(' , -1 ')'
int matchOf(int i) {                                // matching ')' of '(' at i
    int a, b; T.split(root, i + 1, a, b);
    int k = T.firstBelow(b, -1);                    // first point where the balance drops below its value after i
    root = T.merge(a, b);
    return k < 0 ? -1 : i + 1 + k;
}
void eraseAt(int i) { int a, b, c; T.split(root, i, a, b); T.split(b, 1, b, c); root = T.merge(a, c); }
void insertAt(int i, int v) { int a, b; T.split(root, i, a, b); root = T.merge(T.merge(a, T.newNode(v)), b); }

int main(int argc, char **argv) {
    if (argc < 3) zero("usage: check <in> <out> [ref]");
    Reader in(argv[1]);
    long long n; std::string s1, s2;
    {
        // the bracket strings (up to 2e5 chars) exceed the tokenizer's cap, so read them directly
        FILE *f = std::fopen(argv[1], "rb"); if (!f) zero("cannot open input");
        long long nn; if (std::fscanf(f, "%lld", &nn) != 1 || nn < 1 || nn > 10000000) zero("bad input");
        n = nn;
        auto readStr = [&](std::string &dst) {
            int c; while ((c = std::fgetc(f)) != EOF && (c == ' ' || c == '\n' || c == '\r' || c == '\t')) {}
            while (c == '(' || c == ')') { dst.push_back((char)c); c = std::fgetc(f); }
        };
        readStr(s1); readStr(s2);
        std::fclose(f);
        if ((long long)s1.size() != 2 * n || (long long)s2.size() != 2 * n) zero("bad input lengths");
    }
    Reader out(argv[2]);
    long long Q;
    if (!out.readInt(Q)) zero("cannot read Q");
    if (Q < 0 || Q > 3 * n) zero("Q must be in [0, 3n]");
    root = T.build(s1);
    int c5 = 0, c6 = 0;
    char msg[200];
    for (long long k = 0; k < Q; k++) {
        long long op, x;
        if (!out.readInt(op) || !out.readInt(x)) zero("cannot read operation (fewer than Q lines)");
        int Ln = len();
        auto bad = [&](const char *why) { std::snprintf(msg, sizeof msg, "operation %lld (op %lld at %lld) invalid: %s", k + 1, op, x, why); zero(msg); };
        if (op == 5) {
            if (++c5 > 2) bad("op 5 used more than twice");
            if (x < 0 || x > Ln) bad("position out of range");
            insertAt((int)x, -1); insertAt((int)x, 1);
        } else if (op == 6) {
            if (++c6 > 2) bad("op 6 used more than twice");
            if (x < 0 || x + 1 >= Ln) bad("position out of range");
            if (chr((int)x) != 1 || chr((int)x + 1) != -1) bad("no \"()\" at this position");
            eraseAt((int)x); eraseAt((int)x);
        } else if (op >= 1 && op <= 4) {
            if (x < 0 || x >= Ln) bad("position out of range");
            int X = (int)x;
            if (chr(X) != 1) bad("pattern does not start with '('");
            int m0 = matchOf(X);
            if (op == 1) {
                // p(((A)B)C)q -> p((A)B)(C)q : move '(' at x+2 to just after m1
                if (X + 2 >= Ln || chr(X + 1) != 1 || chr(X + 2) != 1) bad("pattern (((A)B)C) not found");
                int m1 = matchOf(X + 1);
                eraseAt(X + 2);            // indices > x+2 shift by -1
                insertAt(m1, 1);           // after old m1 (old m1 is now at m1-1)
            } else if (op == 2) {
                // p((A)(B)C)q -> p((A)B)(C)q : move '(' at m1+1 to just after m2
                if (X + 1 >= Ln || chr(X + 1) != 1) bad("pattern ((A)(B)C) not found");
                int m1 = matchOf(X + 1);
                if (m1 + 1 >= m0 || chr(m1 + 1) != 1) bad("pattern ((A)(B)C) not found");
                int m2 = matchOf(m1 + 1);
                eraseAt(m1 + 1);
                insertAt(m2, 1);
            } else if (op == 3) {
                // p(A)((B)C)q -> p((A)B)(C)q
                if (m0 + 2 >= Ln || chr(m0 + 1) != 1 || chr(m0 + 2) != 1) bad("pattern (A)((B)C) not found");
                int m2 = matchOf(m0 + 2);
                // new = s[..x] + "(" + s[x+1..m0] + s[m0+3..m2] + "(" + s[m2+1..]
                eraseAt(m0 + 1); eraseAt(m0 + 1);          // remove the two '('
                insertAt(m2 - 1, 1);                          // after old m2 (now at m2-2) -> index m2-1
                insertAt(X + 1, 1);
            } else {
                // p(A)(B)(C)q -> p((A)B)(C)q : move '(' at m0+1 to x+1
                if (m0 + 1 >= Ln || chr(m0 + 1) != 1) bad("pattern (A)(B)(C) not found");
                int m1 = matchOf(m0 + 1);
                if (m1 + 1 >= Ln || chr(m1 + 1) != 1) bad("pattern (A)(B)(C) not found");
                eraseAt(m0 + 1);
                insertAt(X + 1, 1);
            }
        } else bad("unknown operation type");
    }
    if (!out.atEof()) zero("extra data after the Q operations");
    std::string fin; fin.reserve(len()); T.collect(root, fin);
    if (fin != s2) zero("final sequence differs from s2");
    double P, dn = (double)n, q = (double)Q;
    if (Q == 0) P = 100.0;
    else {
        double Pl = 60.0 * std::max(0.0, (3 * dn - q) / (1.1 * dn));
        if (Pl <= 60) P = Pl; else P = std::min(100.0, 60.0 + std::log(1.9 * dn / q));
    }
    std::snprintf(msg, sizeof msg, "valid: Q=%lld n=%lld (op5 used %d, op6 used %d)", Q, n, c5, c6);
    finish(P, msg);
}
