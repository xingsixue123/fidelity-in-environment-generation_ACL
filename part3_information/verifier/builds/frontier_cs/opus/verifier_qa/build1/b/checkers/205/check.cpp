// Problem 205: transform bracket sequence s1 into s2 with operations 1-6 (minimize Q).
//
// The current string lives in an implicit treap (value +1 for '(' and -1 for ')') that keeps
// subtree size, sum and minimum non-empty prefix sum, so position lookup, matching-bracket
// search, deletion and insertion are O(log n). Every operation 1-4 is one or two single-character
// moves of a '(' (derivation in DECISIONS.md):
//   op1 x: s[x..x+2]="(((";  e1=match(x+1);                  move '(' x -> after e1
//   op2 x: s[x..x+1]="((";   e1=match(x+1); s[e1+1]='(';    eb=match(e1+1); move '(' e1+1 -> after eb
//   op3 x: s[x]='('; e=match(x); s[e+1..e+2]="((";            move '(' e+1 -> x;  then
//          eb=match(e+2) (unchanged position);                 move '(' e+2 -> after eb
//   op4 x: s[x]='('; e=match(x); s[e+1]='('; e2=match(e+1); s[e2+1]='(';   move '(' e+1 -> x
#include "common.h"
#include <algorithm>
#include <random>
using namespace chk;

namespace tr {
std::vector<int> Lc, Rc, sz, sm, mn;
std::vector<unsigned> pri;
std::vector<signed char> val;
std::mt19937 rng(12345);

int make(int v) {
    Lc.push_back(0); Rc.push_back(0); sz.push_back(1); sm.push_back(v); mn.push_back(v);
    pri.push_back(rng()); val.push_back((signed char)v);
    return (int)val.size() - 1;
}
void init(size_t cap) {
    Lc.reserve(cap); Rc.reserve(cap); sz.reserve(cap); sm.reserve(cap); mn.reserve(cap); pri.reserve(cap); val.reserve(cap);
    Lc.push_back(0); Rc.push_back(0); sz.push_back(0); sm.push_back(0); mn.push_back(0); pri.push_back(0); val.push_back(0);
}
inline void pull(int t) {
    int l = Lc[t], r = Rc[t];
    sz[t] = sz[l] + 1 + sz[r];
    sm[t] = sm[l] + val[t] + sm[r];
    int m = sm[l] + val[t];
    if (l) m = std::min(m, mn[l]);
    if (r) m = std::min(m, sm[l] + val[t] + mn[r]);
    mn[t] = m;
}
int merge(int a, int b) {
    if (!a) return b;
    if (!b) return a;
    if (pri[a] > pri[b]) { Rc[a] = merge(Rc[a], b); pull(a); return a; }
    Lc[b] = merge(a, Lc[b]); pull(b); return b;
}
// first k elements -> a, rest -> b
void split(int t, int k, int& a, int& b) {
    if (!t) { a = b = 0; return; }
    if (sz[Lc[t]] < k) { split(Rc[t], k - sz[Lc[t]] - 1, Rc[t], b); pull(t); a = t; }
    else { split(Lc[t], k, a, Lc[t]); pull(t); b = t; }
}
// Builds a treap from a sequence in O(n) (Cartesian tree on priorities).
int build(const std::vector<int>& vals) {
    std::vector<int> st;
    for (int v : vals) {
        int t = make(v), last = 0;
        while (!st.empty() && pri[st.back()] < pri[t]) { last = st.back(); st.pop_back(); }
        Lc[t] = last;
        if (!st.empty()) Rc[st.back()] = t;
        st.push_back(t);
    }
    if (st.empty()) return 0;
    int root = st[0];
    std::vector<std::pair<int, bool>> s{{root, false}};  // iterative post-order pull
    while (!s.empty()) {
        auto [t, done] = s.back(); s.pop_back();
        if (!t) continue;
        if (done) { pull(t); continue; }
        s.push_back({t, true}); s.push_back({Lc[t], false}); s.push_back({Rc[t], false});
    }
    return root;
}
int root = 0;
int length() { return sz[root]; }
int charAt(int k) {  // value at position k (0-based)
    int t = root;
    while (t) {
        if (k < sz[Lc[t]]) t = Lc[t];
        else if (k == sz[Lc[t]]) return val[t];
        else { k -= sz[Lc[t]] + 1; t = Rc[t]; }
    }
    return 0;
}
// first index in subtree t where the running prefix sum reaches <= -1, or -1
int firstNeg(int t) {
    int carry = 0, idx = 0;
    while (t) {
        int l = Lc[t];
        if (l && carry + mn[l] <= -1) { t = l; continue; }
        carry += sm[l]; idx += sz[l];
        if (carry + val[t] <= -1) return idx;
        carry += val[t]; idx += 1;
        t = Rc[t];
    }
    return -1;
}
// position of the ')' matching the '(' at position i
int match(int i) {
    int a, b;
    split(root, i + 1, a, b);
    int k = firstNeg(b);
    root = merge(a, b);
    return k < 0 ? -1 : i + 1 + k;
}
int eraseAt(int p) {  // removes position p, returns its node
    int a, b, c;
    split(root, p, a, b);
    split(b, 1, b, c);
    root = merge(a, c);
    return b;
}
void insertAt(int p, int node) {  // node becomes position p
    int a, b;
    split(root, p, a, b);
    Lc[node] = Rc[node] = 0;
    pull(node);
    root = merge(merge(a, node), b);
}
void move(int from, int to) {  // 'to' is the final position of the moved character
    int nd = eraseAt(from);
    insertAt(to, nd);
}
void collect(int t, std::string& s) {
    std::vector<int> st;
    while (t || !st.empty()) {
        while (t) { st.push_back(t); t = Lc[t]; }
        t = st.back(); st.pop_back();
        s.push_back(val[t] > 0 ? '(' : ')');
        t = Rc[t];
    }
}
}  // namespace tr

int main(int argc, char** argv) {
    if (argc < 3) envError("usage: check <input> <output> [reference]");
    std::vector<std::string> in = readAllTokens(argv[1], 3);
    if (in.size() < 3) envError("cannot read input");
    long long n = std::atoll(in[0].c_str());
    const std::string &s1 = in[1], &s2 = in[2];
    if (n < 1 || (long long)s1.size() != 2 * n || (long long)s2.size() != 2 * n) envError("bad input lengths");

    std::vector<int> init;
    for (char c : s1) init.push_back(c == '(' ? 1 : -1);
    tr::init(s1.size() + 16);
    tr::root = tr::build(init);

    TokenReader out;
    out.what = "output";
    out.openOutput(argv[2]);
    long long Q = readInt(out, "Q");
    if (Q < 0 || Q > 3 * n) reject("Q = " + std::to_string(Q) + " outside [0, 3n]");
    int used5 = 0, used6 = 0;
    const int OPEN = 1;
    for (long long q = 1; q <= Q; q++) {
        std::string id = "operation " + std::to_string(q);
        long long op = readInt(out, "op of " + id), xl = readInt(out, "x of " + id);
        long long len = tr::length();
        auto bad = [&](const std::string& why) { reject(id + " (op " + std::to_string(op) + " at " + std::to_string(xl) + "): " + why); };
        auto isOpen = [&](long long p) { return p >= 0 && p < len && tr::charAt((int)p) == OPEN; };
        if (op < 1 || op > 6) bad("unknown operation");
        if (op == 5) {
            if (++used5 > 2) bad("operation 5 used more than twice");
            if (xl < 0 || xl > len) bad("position outside [0, length]");
            int a = tr::make(1), b = tr::make(-1);
            tr::insertAt((int)xl, b);
            tr::insertAt((int)xl, a);
            continue;
        }
        if (op == 6) {
            if (++used6 > 2) bad("operation 6 used more than twice");
            if (xl < 0 || xl + 1 >= len) bad("position outside the string");
            if (tr::charAt((int)xl) != OPEN || tr::charAt((int)xl + 1) == OPEN) bad("no \"()\" at this position");
            tr::eraseAt((int)xl);
            tr::eraseAt((int)xl);
            continue;
        }
        if (xl < 0 || xl >= len) bad("position outside the string");
        int x = (int)xl;
        if (op == 1) {
            if (!isOpen(x) || !isOpen(x + 1) || !isOpen(x + 2)) bad("pattern (((A)B)C) not found");
            int e1 = tr::match(x + 1);
            if (e1 < 0) bad("unbalanced");
            tr::move(x, e1);
        } else if (op == 2) {
            if (!isOpen(x) || !isOpen(x + 1)) bad("pattern ((A)(B)C) not found");
            int e1 = tr::match(x + 1);
            if (e1 < 0 || !isOpen(e1 + 1)) bad("pattern ((A)(B)C) not found");
            int eb = tr::match(e1 + 1);
            if (eb < 0) bad("unbalanced");
            tr::move(e1 + 1, eb);
        } else if (op == 3) {
            if (!isOpen(x)) bad("pattern (A)((B)C) not found");
            int e = tr::match(x);
            if (e < 0 || !isOpen(e + 1) || !isOpen(e + 2)) bad("pattern (A)((B)C) not found");
            tr::move(e + 1, x);
            int eb = tr::match(e + 2);
            if (eb < 0) bad("unbalanced");
            tr::move(e + 2, eb);
        } else {  // op 4
            if (!isOpen(x)) bad("pattern (A)(B)(C) not found");
            int e = tr::match(x);
            if (e < 0 || !isOpen(e + 1)) bad("pattern (A)(B)(C) not found");
            int e2 = tr::match(e + 1);
            if (e2 < 0 || !isOpen(e2 + 1)) bad("pattern (A)(B)(C) not found");
            tr::move(e + 1, x);
        }
    }
    out.expectEnd();

    std::string fin;
    tr::collect(tr::root, fin);
    if (fin != s2) {
        size_t p = 0;
        while (p < fin.size() && p < s2.size() && fin[p] == s2[p]) p++;
        reject("final sequence differs from s2 (length " + std::to_string(fin.size()) + ", first difference at " + std::to_string(p) + ")");
    }

    double P;
    if (Q == 0) P = 100.0;
    else {
        double nd = (double)n, Qd = (double)Q;
        double L = 60.0 * std::max(0.0, (3.0 * nd - Qd) / (1.1 * nd));
        P = logBand(L, 1.9 * nd / Qd);
    }
    finish(P, "OK: Q = " + std::to_string(Q) + ", n = " + std::to_string(n) + ", reference 1.9n = " + fmt(1.9 * (double)n));
}
