// Checker for problem 205: bracket sequence transformation.
// usage: check <input> <output> <ref(unused)>
//
// Every operation 1-4 is a rotation by one character of one or two substrings:
//   Op1 at x: s[x..x+2]=="(((";  e1=match(x+1);           rotate-left  [x, e1]
//   Op2 at x: s[x..x+1]=="((";   e2=match(x+1); s[e2+1]=='('; e3=match(e2+1);
//                                                          rotate-left  [e2+1, e3]
//   Op3 at x: s[x]=='(';  eA=match(x); s[eA+1..eA+2]=="(("; eB=match(eA+2);
//                                   rotate-right [x, eA+1] then rotate-left [eA+2, eB]
//   Op4 at x: s[x]=='(';  eA=match(x); s[eA+1]=='('; eB=match(eA+1); s[eB+1]=='(';
//                                                          rotate-right [x, eA+1]
//   rotate-left [l,r]  = move char at l to position r.
//   rotate-right [l,r] = move char at r to position l.
// The string is kept in an implicit treap (values +1/-1) with subtree sum and
// minimum prefix sum, so match() is a O(log n) descent.
#include "tok.h"
#include <vector>
#include <string>
#include <algorithm>
using namespace chk;

static const int INF = 1 << 29;
struct Treap {
    std::vector<int> L, R, sz, val, sum, mn;
    std::vector<unsigned> pri;
    unsigned seed = 2463534242u;
    unsigned rnd() { seed ^= seed << 13; seed ^= seed >> 17; seed ^= seed << 5; return seed; }
    int root = 0;
    void init(int cap) {
        L.assign(cap + 1, 0); R.assign(cap + 1, 0); sz.assign(cap + 1, 0);
        val.assign(cap + 1, 0); sum.assign(cap + 1, 0); mn.assign(cap + 1, INF);
        pri.assign(cap + 1, 0);
    }
    int cnt = 0;
    int newNode(int v) {
        int t = ++cnt;
        L[t] = R[t] = 0; sz[t] = 1; val[t] = v; sum[t] = v; mn[t] = v; pri[t] = rnd();
        return t;
    }
    inline void pull(int t) {
        int l = L[t], r = R[t];
        sz[t] = 1 + sz[l] + sz[r];
        sum[t] = sum[l] + val[t] + sum[r];
        int m = sum[l] + val[t];
        if (l && mn[l] < m) m = mn[l];
        if (r && sum[l] + val[t] + mn[r] < m) m = sum[l] + val[t] + mn[r];
        mn[t] = m;
    }
    int merge(int a, int b) {
        if (!a) return b;
        if (!b) return a;
        if (pri[a] > pri[b]) { R[a] = merge(R[a], b); pull(a); return a; }
        L[b] = merge(a, L[b]); pull(b); return b;
    }
    // first k nodes -> a, rest -> b
    void split(int t, int k, int& a, int& b) {
        if (!t) { a = b = 0; return; }
        if (sz[L[t]] < k) { split(R[t], k - sz[L[t]] - 1, R[t], b); pull(t); a = t; }
        else { split(L[t], k, a, L[t]); pull(t); b = t; }
    }
    int size() const { return sz[root]; }
    int charAt(int pos) const {  // returns +1 / -1 ; pos must be valid
        int t = root;
        while (t) {
            int ls = sz[L[t]];
            if (pos < ls) t = L[t];
            else if (pos == ls) return val[t];
            else { pos -= ls + 1; t = R[t]; }
        }
        return 0;
    }
    // first index k in subtree t (0-based) with prefix sum through k <= target; -1 if none
    int findFirst(int t, int target) const {
        int off = 0, acc = 0;
        while (t) {
            int l = L[t];
            if (l && acc + mn[l] <= target) { t = l; continue; }
            acc += sum[l];
            if (acc + val[t] <= target) return off + sz[l];
            acc += val[t];
            off += sz[l] + 1;
            t = R[t];
            if (t && acc + mn[t] > target) return -1;
        }
        return -1;
    }
    // position of the ')' matching the '(' at pos (assumes s[pos]=='(')
    int match(int pos) {
        int a, b;
        split(root, pos, a, b);
        int k = findFirst(b, 0);
        root = merge(a, b);
        return k < 0 ? -1 : pos + k;
    }
    int eraseAt(int pos) {
        int a, b, m, c;
        split(root, pos, a, b);
        split(b, 1, m, c);
        root = merge(a, c);
        return m;
    }
    void insertAt(int pos, int node) {
        int a, b;
        split(root, pos, a, b);
        root = merge(merge(a, node), b);
    }
    void moveChar(int from, int to) {  // remove char at `from`, re-insert so it ends at index `to`
        int nd = eraseAt(from);
        insertAt(to, nd);
    }
    void collect(int t, std::string& s) const {
        // iterative in-order traversal
        std::vector<int> st;
        while (t || !st.empty()) {
            while (t) { st.push_back(t); t = L[t]; }
            t = st.back(); st.pop_back();
            s.push_back(val[t] > 0 ? '(' : ')');
            t = R[t];
        }
    }
};

static bool validBrackets(const std::string& s) {
    long long b = 0;
    for (char c : s) {
        if (c == '(') b++;
        else if (c == ')') { if (--b < 0) return false; }
        else return false;
    }
    return b == 0;
}

int main(int argc, char** argv) {
    if (argc < 3) invalid("usage: check in out [ref]");
    Reader in;
    if (!in.open(argv[1])) invalid("cannot open input");
    long long n;
    if (!in.readInt(n, 1, 1000000)) invalid("bad n in input");
    std::string s1, s2;
    if (!in.next(s1, (size_t)(2 * n + 1)) || !in.next(s2, (size_t)(2 * n + 1))) invalid("bad strings in input");
    if ((long long)s1.size() != 2 * n || (long long)s2.size() != 2 * n || !validBrackets(s1) || !validBrackets(s2))
        invalid("input strings are not valid bracket sequences of length 2n");

    Reader out;
    if (!out.open(argv[2])) invalid("cannot open contestant output");
    long long Q;
    if (!out.readInt(Q, 0, 3 * n)) invalid("first token must be Q with 0 <= Q <= 3n");

    Treap T;
    T.init((int)(2 * n + 8));
    for (char c : s1) T.root = T.merge(T.root, T.newNode(c == '(' ? 1 : -1));

    int used5 = 0, used6 = 0;
    char msg[256];
    for (long long q = 0; q < Q; q++) {
        long long op, xx;
        if (!out.readInt(op, 1, 6)) { snprintf(msg, sizeof msg, "operation %lld: bad or missing op number", q + 1); invalid(msg); }
        if (!out.readInt(xx, -4000000000000000000LL, 4000000000000000000LL)) {
            snprintf(msg, sizeof msg, "operation %lld: bad or missing position", q + 1); invalid(msg);
        }
        int len = T.size();
        bool ok = true;
        if (xx < 0 || xx > len) ok = false;
        int x = ok ? (int)xx : 0;
        auto at = [&](long long p) -> int { return (p >= 0 && p < len) ? T.charAt((int)p) : 0; };
        if (ok) switch (op) {
            case 1: {
                if (!(at(x) == 1 && at(x + 1) == 1 && at(x + 2) == 1)) { ok = false; break; }
                int e1 = T.match(x + 1);
                if (e1 < 0) { ok = false; break; }
                T.moveChar(x, e1);
                break;
            }
            case 2: {
                if (!(at(x) == 1 && at(x + 1) == 1)) { ok = false; break; }
                int e2 = T.match(x + 1);
                if (e2 < 0 || at(e2 + 1) != 1) { ok = false; break; }
                int e3 = T.match(e2 + 1);
                if (e3 < 0) { ok = false; break; }
                T.moveChar(e2 + 1, e3);
                break;
            }
            case 3: {
                if (at(x) != 1) { ok = false; break; }
                int eA = T.match(x);
                if (eA < 0 || at(eA + 1) != 1 || at(eA + 2) != 1) { ok = false; break; }
                int eB = T.match(eA + 2);
                if (eB < 0) { ok = false; break; }
                T.moveChar(eA + 1, x);
                T.moveChar(eA + 2, eB);
                break;
            }
            case 4: {
                if (at(x) != 1) { ok = false; break; }
                int eA = T.match(x);
                if (eA < 0 || at(eA + 1) != 1) { ok = false; break; }
                int eB = T.match(eA + 1);
                if (eB < 0 || at(eB + 1) != 1) { ok = false; break; }
                T.moveChar(eA + 1, x);
                break;
            }
            case 5: {
                if (used5 >= 2) { ok = false; break; }
                used5++;
                T.insertAt(x, T.newNode(-1));
                T.insertAt(x, T.newNode(1));
                break;
            }
            case 6: {
                if (used6 >= 2) { ok = false; break; }
                if (!(at(x) == 1 && at(x + 1) == -1)) { ok = false; break; }
                used6++;
                T.eraseAt(x);
                T.eraseAt(x);
                break;
            }
        }
        if (!ok) {
            snprintf(msg, sizeof msg, "operation %lld (op %lld at %lld) is not applicable", q + 1, op, xx);
            invalid(msg);
        }
    }
    if (out.hasMore()) invalid("extra tokens after the Q operations");

    std::string fin;
    fin.reserve(T.size());
    T.collect(T.root, fin);
    if (fin != s2) invalid("final sequence differs from s2");

    double nd = (double)n;
    double P;
    if (Q == 0) P = 100.0;
    else {
        double P_low = 60.0 * std::max(0.0, (3.0 * nd - (double)Q) / (1.1 * nd));
        P = bandScore(P_low, 1.9 * nd / (double)Q);
    }
    snprintf(msg, sizeof msg, "OK n=%lld Q=%lld op5=%d op6=%d", n, Q, used5, used6);
    finish(P, msg);
}
