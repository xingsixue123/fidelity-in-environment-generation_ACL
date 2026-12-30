// Problem 205: bracket-sequence transformation.  Simulates the operations on an implicit treap.
// No reference file needed (a = 1.9 n, baseline 3 n are fixed by the statement).
#include "common.h"
#include <random>

static const int INF = 1 << 29;
static std::vector<int> lc, rc, szv, smv, mnv;
static std::vector<unsigned> pri;
static std::vector<signed char> valv;
static std::vector<int> freeList;
static int newNode(int v, std::mt19937& rng) {
    int id;
    if (!freeList.empty()) { id = freeList.back(); freeList.pop_back(); }
    else {
        id = (int)lc.size();
        lc.push_back(0); rc.push_back(0); szv.push_back(0); smv.push_back(0); mnv.push_back(0); pri.push_back(0); valv.push_back(0);
    }
    lc[id] = rc[id] = 0; szv[id] = 1; valv[id] = (signed char)v; smv[id] = v; mnv[id] = v; pri[id] = rng();
    return id;
}
static inline void pull(int t) {
    int l = lc[t], r = rc[t];
    szv[t] = szv[l] + 1 + szv[r];
    int s1 = smv[l] + valv[t];
    smv[t] = s1 + smv[r];
    int m = std::min(mnv[l], s1);
    if (r) m = std::min(m, s1 + mnv[r]);
    mnv[t] = m;
}
static void split(int t, int k, int& a, int& b) { // first k elements -> a
    if (!t) { a = b = 0; return; }
    if (szv[lc[t]] >= k) {
        b = t;
        split(lc[t], k, a, lc[t]);
        pull(t);
    } else {
        a = t;
        split(rc[t], k - szv[lc[t]] - 1, rc[t], b);
        pull(t);
    }
}
static int merge(int a, int b) {
    if (!a) return b;
    if (!b) return a;
    if (pri[a] > pri[b]) { rc[a] = merge(rc[a], b); pull(a); return a; }
    lc[b] = merge(a, lc[b]); pull(b); return b;
}
static int root = 0;
static std::mt19937 rng(12345);
static int len() { return szv[root]; }
static int prefixSum(int k) { // sum of first k elements
    int t = root, s = 0;
    while (t && k > 0) {
        int ls = szv[lc[t]];
        if (k <= ls) t = lc[t];
        else { s += smv[lc[t]] + valv[t]; k -= ls + 1; t = rc[t]; }
    }
    return s;
}
static int charAt(int i) {
    int t = root;
    while (t) {
        int ls = szv[lc[t]];
        if (i < ls) t = lc[t];
        else if (i == ls) return valv[t];
        else { i -= ls + 1; t = rc[t]; }
    }
    return 0;
}
static int findFirst(int t, int base, int pre, int lo, int target) {
    if (!t) return -1;
    if (base + szv[t] <= lo) return -1;
    if (base >= lo && pre + mnv[t] > target) return -1;
    int l = lc[t];
    int r = findFirst(l, base, pre, lo, target);
    if (r >= 0) return r;
    int idx = base + szv[l];
    int p = pre + smv[l] + valv[t];
    if (idx >= lo && p <= target) return idx;
    return findFirst(rc[t], idx + 1, p, lo, target);
}
static int matchOf(int i) { // s[i] must be '('
    int P = prefixSum(i);
    return findFirst(root, 0, 0, i, P);
}
static void insertChar(int pos, int v) {
    int a, b;
    split(root, pos, a, b);
    root = merge(merge(a, newNode(v, rng)), b);
}
static void eraseChar(int pos) {
    int a, b, c, d;
    split(root, pos, a, b);
    split(b, 1, c, d);
    freeList.push_back(c);
    root = merge(a, d);
}
static void collect(int t, std::vector<signed char>& out) {
    // iterative in-order
    std::vector<int> st;
    int cur = t;
    while (cur || !st.empty()) {
        while (cur) { st.push_back(cur); cur = lc[cur]; }
        cur = st.back(); st.pop_back();
        out.push_back(valv[cur]);
        cur = rc[cur];
    }
}

int main(int argc, char** argv) {
    if (argc < 3) { emit_points(0); return 0; }
    FILE* fi = fopen(argv[1], "rb");
    if (!fi) reject("cannot open input");
    ll n;
    if (fscanf(fi, "%lld", &n) != 1) reject("bad input");
    std::string s1, s2;
    {
        static char buf[1 << 19];
        if (fscanf(fi, "%500000s", buf) != 1) reject("bad input"); s1 = buf;
        if (fscanf(fi, "%500000s", buf) != 1) reject("bad input"); s2 = buf;
    }
    fclose(fi);
    if ((ll)s1.size() != 2 * n || (ll)s2.size() != 2 * n) reject("bad input lengths");
    FILE* fo = fopen(argv[2], "rb");
    if (!fo) reject("cannot open output");
    Tok tk(fo);
    ll Q;
    if (!tk.next() || tk.tooLong || !parse_ll(tk.tok, Q)) reject("first token must be Q");
    if (Q < 0 || Q > 3 * n) reject("Q out of [0,3n]");
    // read all operations first (cheap), then simulate
    std::vector<int> ops(Q), xs(Q);
    int c5 = 0, c6 = 0;
    for (ll i = 0; i < Q; i++) {
        ll op, x;
        if (!tk.next() || tk.tooLong || !parse_ll(tk.tok, op)) reject("missing/bad op");
        if (!tk.next() || tk.tooLong || !parse_ll(tk.tok, x)) reject("missing/bad position");
        if (op < 1 || op > 6) reject("operation number not in 1..6");
        if (x < 0 || x > 2 * n + 4) reject("position out of range");
        if (op == 5 && ++c5 > 2) reject("op 5 used more than twice");
        if (op == 6 && ++c6 > 2) reject("op 6 used more than twice");
        ops[i] = (int)op; xs[i] = (int)x;
    }
    if (!tk.atEOF()) reject("extra tokens after Q operations");
    // build treap from s1 (Cartesian tree by priority, linear)
    {
        size_t N = s1.size();
        lc.assign(1, 0); rc.assign(1, 0); szv.assign(1, 0); smv.assign(1, 0); mnv.assign(1, INF); pri.assign(1, 0); valv.assign(1, 0);
        lc.reserve(N + 16); rc.reserve(N + 16); szv.reserve(N + 16); smv.reserve(N + 16); mnv.reserve(N + 16); pri.reserve(N + 16); valv.reserve(N + 16);
        std::vector<int> stk;
        for (size_t i = 0; i < N; i++) {
            int id = newNode(s1[i] == '(' ? 1 : -1, rng);
            int last = 0;
            while (!stk.empty() && pri[stk.back()] < pri[id]) { last = stk.back(); stk.pop_back(); pull(last); }
            lc[id] = last;
            if (!stk.empty()) rc[stk.back()] = id;
            stk.push_back(id);
        }
        // finalize pulls bottom-up along the right spine
        for (int i = (int)stk.size() - 1; i >= 0; i--) pull(stk[i]);
        root = stk.empty() ? 0 : stk[0];
        // nodes popped earlier were pulled when popped, but their ancestors changed later: recompute all in post-order
        std::vector<int> order; order.reserve(N);
        std::vector<int> st2;
        if (root) st2.push_back(root);
        while (!st2.empty()) { int t = st2.back(); st2.pop_back(); order.push_back(t); if (lc[t]) st2.push_back(lc[t]); if (rc[t]) st2.push_back(rc[t]); }
        for (int i = (int)order.size() - 1; i >= 0; i--) pull(order[i]);
    }
    char msg[160];
    for (ll qi = 0; qi < Q; qi++) {
        int op = ops[qi], x = xs[qi];
        int L = len();
        if (op == 5) {
            if (x > L) reject("op5 position beyond the end");
            insertChar(x, -1); insertChar(x, 1);   // "()" starting at x
            continue;
        }
        if (op == 6) {
            if (x + 1 >= L) reject("op6 position out of range");
            if (charAt(x) != 1 || charAt(x + 1) != -1) reject("op6: no \"()\" at the given position");
            eraseChar(x); eraseChar(x);
            continue;
        }
        if (x >= L) reject("position out of range");
        if (charAt(x) != 1) reject("pattern must start with '('");
        if (op == 1) {
            if (x + 2 >= L || charAt(x + 1) != 1 || charAt(x + 2) != 1) reject("op1 pattern not found");
            int b = matchOf(x + 1);
            if (b < 0) reject("internal: no match");
            eraseChar(x + 2);
            insertChar(b, 1);
        } else if (op == 2) {
            if (x + 1 >= L || charAt(x + 1) != 1) reject("op2 pattern not found");
            int a = matchOf(x + 1);
            if (a < 0 || a + 1 >= L || charAt(a + 1) != 1) reject("op2 pattern not found");
            int b = matchOf(a + 1);
            if (b < 0) reject("internal: no match");
            eraseChar(a + 1);
            insertChar(b, 1);
        } else if (op == 3) {
            int a = matchOf(x);
            if (a < 0 || a + 2 >= L || charAt(a + 1) != 1 || charAt(a + 2) != 1) reject("op3 pattern not found");
            int b = matchOf(a + 2);
            if (b < 0) reject("internal: no match");
            eraseChar(a + 2);
            eraseChar(a + 1);
            insertChar(b - 1, 1);
            insertChar(x + 1, 1);
        } else { // op 4
            int a = matchOf(x);
            if (a < 0 || a + 1 >= L || charAt(a + 1) != 1) reject("op4 pattern not found");
            int b = matchOf(a + 1);
            if (b < 0 || b + 1 >= L || charAt(b + 1) != 1) reject("op4 pattern not found");
            eraseChar(a + 1);
            insertChar(x + 1, 1);
        }
    }
    // compare with s2
    std::vector<signed char> fin;
    fin.reserve(len() + 1);
    collect(root, fin);
    if ((ll)fin.size() != 2 * n) reject("final length differs from 2n");
    for (ll i = 0; i < 2 * n; i++) {
        int want = s2[i] == '(' ? 1 : -1;
        if (fin[i] != want) { snprintf(msg, sizeof msg, "final string differs from s2 at index %lld", i); reject(msg); }
    }
    double P;
    double N = (double)n;
    if (Q == 0) P = 100.0;
    else {
        double Pl = 60.0 * std::max(0.0, (3.0 * N - (double)Q) / (1.1 * N));
        if (Pl <= 60.0) P = Pl;
        else P = std::min(100.0, 60.0 + log(1.9 * N / (double)Q));
    }
    printf("n=%lld Q=%lld ratio Q/n=%.4f\n", n, Q, (double)Q / N);
    finish(P);
}
