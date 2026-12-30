// Problem 205: parenthesis sequence transformation. Usage: check <input> <output> <ref>
// The sequence is simulated in an implicit treap (sum / min-prefix aggregates give matching brackets).
#include "common.h"

namespace T {
const int MAXN = 400100;
int L[MAXN], Rr[MAXN], sz[MAXN], val[MAXN], sm[MAXN], mn[MAXN];
unsigned pri[MAXN];
int cnt = 0;
vector<int> freeNodes;
mt19937 rng(712367);
int newNode(int v) {
    int x;
    if (!freeNodes.empty()) { x = freeNodes.back(); freeNodes.pop_back(); } else x = ++cnt;
    L[x] = Rr[x] = 0; sz[x] = 1; val[x] = v; sm[x] = v; mn[x] = v; pri[x] = rng();
    return x;
}
inline void pull(int t) {
    int l = L[t], r = Rr[t];
    sz[t] = 1 + sz[l] + sz[r];
    sm[t] = sm[l] + val[t] + sm[r];
    int m = val[t] + sm[l];
    if (l) m = min(m, mn[l]);
    if (r) m = min(m, val[t] + sm[l] + mn[r]);
    mn[t] = m;
}
void split(int t, int k, int& a, int& b) {   // first k elements -> a
    if (!t) { a = b = 0; return; }
    if (sz[L[t]] >= k) { split(L[t], k, a, L[t]); b = t; pull(t); }
    else { split(Rr[t], k - sz[L[t]] - 1, Rr[t], b); a = t; pull(t); }
}
int merge(int a, int b) {
    if (!a) return b;
    if (!b) return a;
    if (pri[a] > pri[b]) { Rr[a] = merge(Rr[a], b); pull(a); return a; }
    L[b] = merge(a, L[b]); pull(b); return b;
}
int root = 0;
int len() { return sz[root]; }
int at(int i) {   // value (+1 / -1) at index i
    int t = root;
    while (t) {
        if (i < sz[L[t]]) t = L[t];
        else if (i == sz[L[t]]) return val[t];
        else { i -= sz[L[t]] + 1; t = Rr[t]; }
    }
    return 0;
}
// index of matching ')' for the '(' at index i (assumes at(i)==+1); -1 if none
int match(int i) {
    int a, b;
    split(root, i, a, b);
    int t = b, acc = 0, idx = 0, res = -1;
    while (t) {
        int l = L[t];
        if (l && acc + mn[l] <= 0) { t = l; continue; }
        acc += sm[l]; idx += sz[l];
        acc += val[t];
        if (acc <= 0) { res = idx; break; }
        idx++; t = Rr[t];
    }
    root = merge(a, b);
    return res < 0 ? -1 : i + res;
}
int eraseAt(int p) {
    int a, b, x, c;
    split(root, p, a, b);
    split(b, 1, x, c);
    root = merge(a, c);
    freeNodes.push_back(x);
    return x;
}
void insertAt(int p, int node) {
    int a, b;
    split(root, p, a, b);
    L[node] = Rr[node] = 0; pull(node);
    root = merge(merge(a, node), b);
}
void insertVal(int p, int v) { insertAt(p, newNode(v)); }
void toString(string& s) {
    s.clear();
    vector<int> st;
    int t = root;
    while (t || !st.empty()) {
        while (t) { st.push_back(t); t = L[t]; }
        t = st.back(); st.pop_back();
        s.push_back(val[t] > 0 ? '(' : ')');
        t = Rr[t];
    }
}
}  // namespace T

static bool validParen(const string& s) {
    int b = 0;
    for (char c : s) { b += c == '(' ? 1 : -1; if (b < 0) return false; }
    return b == 0;
}

int main(int argc, char** argv) {
    if (argc < 3) finish(0, "usage");
    long long n;
    string s1, s2;
    {
        ifstream in(argv[1]);
        if (!(in >> n >> s1 >> s2)) finish(0, "bad input");
    }
    Buf ob = readFile(argv[2], 64u << 20);
    if (!ob.ok) fail("cannot open output");
    if (ob.tooBig) fail("output too large");
    Toks tk(ob);
    string_view t;
    long long Q;
    if (!tk.next(t) || !parseInt(t, Q)) fail("Q is not an integer");
    if (Q < 0 || Q > 3 * n) fail("Q out of range [0, 3n]");
    for (char c : s1) { T::root = T::merge(T::root, T::newNode(c == '(' ? 1 : -1)); }
    int c5 = 0, c6 = 0;
    using namespace T;
    for (long long q = 0; q < Q; ++q) {
        long long op, x;
        if (!tk.next(t) || !parseInt(t, op)) fail("missing/invalid op");
        if (!tk.next(t) || !parseInt(t, x)) fail("missing/invalid position");
        int len = T::len();
        if (op < 1 || op > 6) fail("op not in 1..6");
        if (op == 5) {
            if (++c5 > 2) fail("op 5 used more than twice");
            if (x < 0 || x > len) fail("op 5 position out of range");
            insertVal((int)x, 1);
            insertVal((int)x + 1, -1);
            continue;
        }
        if (op == 6) {
            if (++c6 > 2) fail("op 6 used more than twice");
            if (x < 0 || x + 1 >= len) fail("op 6 position out of range");
            if (at((int)x) != 1 || at((int)x + 1) != -1) fail("op 6: no '()' at position");
            eraseAt((int)x);
            eraseAt((int)x);
            continue;
        }
        if (x < 0 || x >= len) fail("position out of range");
        int xi = (int)x;
        if (at(xi) != 1) fail("pattern does not start with '('");
        if (op == 1) {
            // (((A)B)C) -> ((A)B)(C)
            if (xi + 2 >= len || at(xi + 1) != 1 || at(xi + 2) != 1) fail("op 1 pattern mismatch");
            int e2 = match(xi + 1);
            if (e2 < 0) fail("internal: no match");
            eraseAt(xi);
            insertVal(e2, 1);
        } else if (op == 2) {
            // ((A)(B)C) -> ((A)B)(C)
            if (xi + 1 >= len || at(xi + 1) != 1) fail("op 2 pattern mismatch");
            int cA = match(xi + 1);
            if (cA < 0 || cA + 1 >= len || at(cA + 1) != 1) fail("op 2 pattern mismatch");
            int cB = match(cA + 1);
            if (cB < 0) fail("internal: no match");
            eraseAt(cA + 1);
            insertVal(cB, 1);
        } else if (op == 3) {
            // (A)((B)C) -> ((A)B)(C)
            int cA = match(xi);
            if (cA < 0 || cA + 2 >= len || at(cA + 1) != 1 || at(cA + 2) != 1) fail("op 3 pattern mismatch");
            int cW = match(cA + 2);
            if (cW < 0) fail("internal: no match");
            eraseAt(cA + 1);
            eraseAt(cA + 1);
            insertVal(cW - 1, 1);
            insertVal(xi, 1);
        } else {
            // (A)(B)(C) -> ((A)B)(C)
            int cA = match(xi);
            if (cA < 0 || cA + 1 >= len || at(cA + 1) != 1) fail("op 4 pattern mismatch");
            int cB = match(cA + 1);
            if (cB < 0 || cB + 1 >= len || at(cB + 1) != 1) fail("op 4 pattern mismatch");
            eraseAt(cA + 1);
            insertVal(xi + 1, 1);
        }
    }
    if (!tk.atEnd()) fail("extra tokens after operations");
    string cur;
    T::toString(cur);
    if (cur != s2) fail("final sequence differs from s2");
    double a = 1.9 * (double)n;
    double P;
    if (Q == 0) P = 100;
    else {
        double Pl = 60.0 * max(0.0, (3.0 * n - Q) / (1.1 * n));
        if (Pl <= 60.0) P = Pl;
        else P = min(100.0, 60.0 + log(a / (double)Q));
    }
    char msg[200];
    snprintf(msg, sizeof msg, "valid: Q=%lld n=%lld", Q, n);
    finish(P, msg);
}
