// Checker for problem 205: parenthesis-sequence transformation with ops 1-6.
// usage: check <input> <output> <ref(unused)>
// Simulates the contestant's operations on an implicit treap (O(log n) per op).
//
// All of ops 1..4 turn their pattern into  ((A)B)(C)  and are implemented as
// one or two "rotations" of a contiguous segment:
//   op1  (((A)B)C)   : rotate-left  [x+2 .. close(x+1)]       '(' A ) B )  ->  A ) B ) '('
//   op2  ((A)(B)C)   : rotate-left  [close(x+1)+1 .. close(that)]  '(' B )  ->  B ) '('
//   op3  (A)((B)C)   : rotate-right [x+1 .. m+1]  (A ) '('  -> '(' A ) ), then op2-style rotate-left
//   op4  (A)(B)(C)   : rotate-right [x+1 .. close(x)+1]       A ) '('  ->  '(' A )
#include <bits/stdc++.h>
using namespace std;

static bool readAll(const char* path, size_t cap, string& s) {
    FILE* f = fopen(path, "rb");
    if (!f) return false;
    s.clear();
    char tmp[1 << 16];
    size_t r;
    while ((r = fread(tmp, 1, sizeof tmp, f)) > 0) {
        s.append(tmp, r);
        if (s.size() > cap) { fclose(f); return false; }
    }
    fclose(f);
    return true;
}
struct Tok {
    const string& s; size_t p = 0;
    explicit Tok(const string& s_) : s(s_) {}
    bool word(string& w) {
        while (p < s.size() && isspace((unsigned char)s[p])) p++;
        if (p >= s.size()) return false;
        size_t q = p;
        while (q < s.size() && !isspace((unsigned char)s[q])) q++;
        w.assign(s, p, q - p); p = q; return true;
    }
    bool integer(long long& v, bool& bad) {
        while (p < s.size() && isspace((unsigned char)s[p])) p++;
        if (p >= s.size()) return false;
        size_t q = p; bool neg = false;
        if (s[q] == '-' || s[q] == '+') { neg = s[q] == '-'; q++; }
        size_t d0 = q; long long x = 0;
        while (q < s.size() && isdigit((unsigned char)s[q])) {
            if (q - d0 > 17) { bad = true; return true; }
            x = x * 10 + (s[q] - '0'); q++;
        }
        if (q == d0 || (q < s.size() && !isspace((unsigned char)s[q]))) { bad = true; return true; }
        v = neg ? -x : x; p = q; return true;
    }
    bool atEnd() { while (p < s.size() && isspace((unsigned char)s[p])) p++; return p >= s.size(); }
};
static void fail(const string& why) {
    printf("invalid: %s\nPOINTS 0\n", why.c_str());
    exit(0);
}

// ---------------- treap ----------------
static const int INF = 1000000000;
static vector<int> L, R, SZ, SUM, MN, VAL;
static vector<unsigned> PRI;
static int root = 0, nodeCnt = 0;
static mt19937 rng(712367);
static inline void pull(int t) {
    int l = L[t], r = R[t];
    SZ[t] = SZ[l] + SZ[r] + 1;
    SUM[t] = SUM[l] + VAL[t] + SUM[r];
    int m = SUM[l] + VAL[t];
    if (l && MN[l] < m) m = MN[l];
    if (r && SUM[l] + VAL[t] + MN[r] < m) m = SUM[l] + VAL[t] + MN[r];
    MN[t] = m;
}
static int newNode(int v) {
    int t = ++nodeCnt;
    if ((int)L.size() <= t) {
        size_t ns = max<size_t>(L.size() * 2, t + 16);
        L.resize(ns); R.resize(ns); SZ.resize(ns); SUM.resize(ns); MN.resize(ns); VAL.resize(ns); PRI.resize(ns);
    }
    L[t] = R[t] = 0; VAL[t] = v; PRI[t] = rng(); pull(t);
    return t;
}
static void split(int t, int k, int& a, int& b) {   // first k elements -> a
    if (!t) { a = b = 0; return; }
    if (SZ[L[t]] >= k) { split(L[t], k, a, L[t]); b = t; pull(t); }
    else { split(R[t], k - SZ[L[t]] - 1, R[t], b); a = t; pull(t); }
}
static int mergeT(int a, int b) {
    if (!a) return b;
    if (!b) return a;
    if (PRI[a] > PRI[b]) { R[a] = mergeT(R[a], b); pull(a); return a; }
    L[b] = mergeT(a, L[b]); pull(b); return b;
}
static int curLen() { return SZ[root]; }
static int charAt(int i) {      // +1 for '(' , -1 for ')'
    int t = root;
    while (t) {
        if (i < SZ[L[t]]) t = L[t];
        else if (i == SZ[L[t]]) return VAL[t];
        else { i -= SZ[L[t]] + 1; t = R[t]; }
    }
    return 0;
}
static int prefixSum(int cnt) {     // sum of the first cnt chars
    int t = root, s = 0;
    while (t && cnt > 0) {
        if (cnt <= SZ[L[t]]) t = L[t];
        else { s += SUM[L[t]] + VAL[t]; cnt -= SZ[L[t]] + 1; t = R[t]; }
    }
    return s;
}
// first global index >= from whose inclusive prefix sum is <= target
static int findFirst(int t, int off, int base, int from, int target) {
    if (!t) return -1;
    if (off + SZ[t] <= from) return -1;
    if (base + MN[t] > target) return -1;
    int res = findFirst(L[t], off, base, from, target);
    if (res >= 0) return res;
    int pos = off + SZ[L[t]], b2 = base + SUM[L[t]];
    if (pos >= from && b2 + VAL[t] <= target) return pos;
    return findFirst(R[t], pos + 1, b2 + VAL[t], from, target);
}
static int closeOf(int i) {     // s[i] must be '('; returns index of matching ')'
    int pre = prefixSum(i);
    return findFirst(root, 0, 0, i, pre);
}
// rotate segment [l,r] (inclusive) left by one: first char goes to the end
static void rotLeft(int l, int r) {
    int P, S, Q, F, Rest;
    split(root, l, P, S);
    split(S, r - l + 1, S, Q);
    split(S, 1, F, Rest);
    root = mergeT(mergeT(P, Rest), mergeT(F, Q));
}
// rotate segment [l,r] right by one: last char goes to the front
static void rotRight(int l, int r) {
    int P, S, Q, Rest, Lst;
    split(root, l, P, S);
    split(S, r - l + 1, S, Q);
    split(S, r - l, Rest, Lst);
    root = mergeT(mergeT(P, Lst), mergeT(Rest, Q));
}
int main(int argc, char** argv) {
    if (argc < 3) { printf("POINTS 0\n"); return 0; }
    string in, out;
    if (!readAll(argv[1], 8u << 20, in)) fail("cannot read input");
    long long n; string s1, s2;
    {
        Tok t(in); bool bad = false;
        if (!t.integer(n, bad) || bad || !t.word(s1) || !t.word(s2)) fail("bad input");
    }
    if ((long long)s1.size() != 2 * n || (long long)s2.size() != 2 * n) fail("bad input lengths");
    if (!readAll(argv[2], 128u << 20, out)) fail("output unreadable or too large");
    Tok t(out);
    long long Q; bool bad = false;
    if (!t.integer(Q, bad) || bad) fail("missing/invalid Q");
    if (Q < 0 || Q > 3 * n) fail("Q out of range [0,3n]");
    // build treap from s1 (Cartesian tree with random priorities, O(n))
    {
        int N = (int)s1.size();
        L.assign(N + 16, 0); R = L; SZ = L; SUM = L; MN = L; VAL = L; PRI.assign(N + 16, 0);
        MN[0] = INF;
        vector<int> st;
        for (int i = 0; i < N; i++) {
            int v = newNode(s1[i] == '(' ? 1 : -1);
            int last = 0;
            while (!st.empty() && PRI[st.back()] < PRI[v]) { last = st.back(); st.pop_back(); }
            L[v] = last;
            if (!st.empty()) R[st.back()] = v;
            st.push_back(v);
        }
        if (!st.empty()) {
            root = st[0];
            vector<int> order, stk{root};
            while (!stk.empty()) {
                int u = stk.back(); stk.pop_back(); order.push_back(u);
                if (L[u]) stk.push_back(L[u]);
                if (R[u]) stk.push_back(R[u]);
            }
            for (int i = (int)order.size() - 1; i >= 0; i--) pull(order[i]);
        }
    }
    int cnt5 = 0, cnt6 = 0;
    for (long long q = 0; q < Q; q++) {
        long long op, xx;
        if (!t.integer(op, bad) || bad) fail("bad op token at line " + to_string(q + 2));
        if (!t.integer(xx, bad) || bad) fail("bad x token at line " + to_string(q + 2));
        if (op < 1 || op > 6) fail("op out of range");
        int len = curLen();
        if (xx < 0 || xx > len) fail("x out of range");
        int x = (int)xx;
        auto ch = [&](int i) -> int { return (i >= 0 && i < len) ? charAt(i) : 0; };
        if (op == 5) {
            if (++cnt5 > 2) fail("op 5 used more than twice");
            int a, b; split(root, x, a, b);
            root = mergeT(mergeT(a, mergeT(newNode(1), newNode(-1))), b);
        } else if (op == 6) {
            if (++cnt6 > 2) fail("op 6 used more than twice");
            if (!(ch(x) == 1 && ch(x + 1) == -1)) fail("op 6 target is not \"()\"");
            int a, b, c; split(root, x, a, b); split(b, 2, b, c); root = mergeT(a, c);
        } else if (op == 1) {
            if (!(ch(x) == 1 && ch(x + 1) == 1 && ch(x + 2) == 1)) fail("op 1 pattern mismatch");
            int m1 = closeOf(x + 1);
            rotLeft(x + 2, m1);
        } else if (op == 2) {
            if (!(ch(x) == 1 && ch(x + 1) == 1)) fail("op 2 pattern mismatch");
            int m1 = closeOf(x + 1);
            if (ch(m1 + 1) != 1) fail("op 2 pattern mismatch");
            int m2 = closeOf(m1 + 1);
            rotLeft(m1 + 1, m2);
        } else if (op == 3) {
            if (ch(x) != 1) fail("op 3 pattern mismatch");
            int m = closeOf(x);
            if (!(ch(m + 1) == 1 && ch(m + 2) == 1)) fail("op 3 pattern mismatch");
            int mb = closeOf(m + 2);
            rotRight(x + 1, m + 1);
            rotLeft(m + 2, mb);
        } else { // op 4
            if (ch(x) != 1) fail("op 4 pattern mismatch");
            int m1 = closeOf(x);
            if (ch(m1 + 1) != 1) fail("op 4 pattern mismatch");
            int m2 = closeOf(m1 + 1);
            if (ch(m2 + 1) != 1) fail("op 4 pattern mismatch");
            rotRight(x + 1, m1 + 1);
        }
    }
    if (!t.atEnd()) fail("extra tokens after the Q operations");
    {
        string fin; fin.reserve(curLen());
        vector<int> stk; int u = root;
        while (u || !stk.empty()) {
            while (u) { stk.push_back(u); u = L[u]; }
            u = stk.back(); stk.pop_back();
            fin.push_back(VAL[u] == 1 ? '(' : ')');
            u = R[u];
        }
        if (fin != s2) fail("final sequence differs from s2");
    }
    double P;
    if (Q == 0) P = 100.0;
    else if (10 * Q >= 19 * n) {                       // P_low <= 60
        P = 60.0 * max(0.0, (3.0 * n - Q) / (1.1 * n));
    } else {
        P = min(100.0, 60.0 + log(1.9 * (double)n / (double)Q));
    }
    printf("valid Q=%lld n=%lld\nPOINTS %.9f\n", Q, n, P);
    return 0;
}
