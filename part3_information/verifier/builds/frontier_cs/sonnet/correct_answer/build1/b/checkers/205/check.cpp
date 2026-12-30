// Checker for problem 205 "Sequence Transformation".
//
// usage: check <input> <contestant output> <reference (unused)>
//
// The contestant output is simulated operation by operation on the current parenthesis
// sequence.  The sequence lives in an implicit treap whose nodes carry (+1/-1) values and
// subtree (sum, min prefix sum), so that "char at index", "matching parenthesis of index",
// "insert char at index" and "delete char at index" are all O(log n).  Operations 1-4 are
// translated into a few char-level moves (see applyOp), which are cross-checked against a
// brute-force literal A/B/C parser in scratch/205.
//
// Score (statement): P_low = 60*max(0,(3n-Q)/(1.1n)); if P_low <= 60 keep it, else
// P = min(100, 60 + ln(1.9n/Q)); a valid Q = 0 gives 100.  Anything invalid gives 0.
#include <bits/stdc++.h>
using namespace std;

// ---------------------------------------------------------------------------------------
// implicit treap over the +1/-1 sequence
// ---------------------------------------------------------------------------------------
struct alignas(32) Node {
    int l, r, sz, sum, mn;  // mn = minimum over non-empty prefixes of the subtree (INF if empty)
    unsigned pr;
    int v;
};

static const int INF = 1 << 29;

struct Seq {
    vector<Node> T;
    vector<int> freeList;
    int cnt = 0, root = 0;
    mt19937 rng;

    Seq() : rng(712367u) {}

    int len() const { return T[root].sz; }

    void upd(int t) {
        Node &n = T[t];
        const Node &a = T[n.l];
        const Node &b = T[n.r];
        n.sz = a.sz + 1 + b.sz;
        int c = a.sum + n.v;
        n.sum = c + b.sum;
        int m = a.mn;
        if (c < m) m = c;
        int d = c + b.mn;
        if (d < m) m = d;
        n.mn = m;
    }
    int alloc(int v) {
        int t;
        if (!freeList.empty()) {
            t = freeList.back();
            freeList.pop_back();
        } else {
            t = ++cnt;
        }
        Node &n = T[t];
        n.l = n.r = 0;
        n.sz = 1;
        n.v = v;
        n.sum = v;
        n.mn = v;
        n.pr = rng();
        return t;
    }
    // build from a string of '(' / ')'; capacity = max number of simultaneously live nodes
    void build(const string &s, int capacity) {
        T.assign(capacity + 2, Node());
        T[0].l = T[0].r = 0;
        T[0].sz = 0;
        T[0].sum = 0;
        T[0].mn = INF;
        T[0].pr = 0;
        T[0].v = 0;
        freeList.clear();
        cnt = 0;
        root = 0;
        int m = (int)s.size();
        vector<int> st;
        st.reserve(m);
        for (int i = 0; i < m; i++) {
            int t = alloc(s[i] == '(' ? 1 : -1);
            int last = 0;
            while (!st.empty() && T[st.back()].pr < T[t].pr) {
                last = st.back();
                st.pop_back();
            }
            T[t].l = last;
            if (!st.empty()) T[st.back()].r = t;
            st.push_back(t);
        }
        if (m == 0) return;
        root = st[0];
        // post-order update
        vector<int> order;
        order.reserve(m);
        vector<int> stk;
        stk.push_back(root);
        while (!stk.empty()) {
            int t = stk.back();
            stk.pop_back();
            order.push_back(t);
            if (T[t].l) stk.push_back(T[t].l);
            if (T[t].r) stk.push_back(T[t].r);
        }
        for (int i = (int)order.size() - 1; i >= 0; i--) upd(order[i]);
    }

    void split(int t, int k, int &a, int &b) {  // first k elements -> a, rest -> b
        if (!t) {
            a = b = 0;
            return;
        }
        if (k <= T[T[t].l].sz) {
            b = t;
            split(T[t].l, k, a, T[t].l);
        } else {
            a = t;
            split(T[t].r, k - T[T[t].l].sz - 1, T[t].r, b);
        }
        upd(t);
    }
    int merge(int a, int b) {
        if (!a) return b;
        if (!b) return a;
        if (T[a].pr > T[b].pr) {
            T[a].r = merge(T[a].r, b);
            upd(a);
            return a;
        } else {
            T[b].l = merge(a, T[b].l);
            upd(b);
            return b;
        }
    }
    int insRec(int t, int pos, int nd) {
        if (!t) return nd;
        if (T[nd].pr > T[t].pr) {
            split(t, pos, T[nd].l, T[nd].r);
            upd(nd);
            return nd;
        }
        int ls = T[T[t].l].sz;
        if (pos <= ls)
            T[t].l = insRec(T[t].l, pos, nd);
        else
            T[t].r = insRec(T[t].r, pos - ls - 1, nd);
        upd(t);
        return t;
    }
    int delRec(int t, int pos) {
        int ls = T[T[t].l].sz;
        if (pos == ls) {
            int m = merge(T[t].l, T[t].r);
            freeList.push_back(t);
            return m;
        }
        if (pos < ls)
            T[t].l = delRec(T[t].l, pos);
        else
            T[t].r = delRec(T[t].r, pos - ls - 1);
        upd(t);
        return t;
    }
    // insert value v so that it ends up at index pos (0 <= pos <= len)
    void ins(int pos, int v) {
        int nd = alloc(v);
        root = insRec(root, pos, nd);
    }
    // delete the element at index pos (0 <= pos < len)
    void del(int pos) { root = delRec(root, pos); }

    // value (+1 for '(' , -1 for ')') at index i
    int at(int i) const {
        int t = root;
        while (true) {
            int ls = T[T[t].l].sz;
            if (i < ls)
                t = T[t].l;
            else if (i == ls)
                return T[t].v;
            else {
                i -= ls + 1;
                t = T[t].r;
            }
        }
    }

    // first index j >= st (relative to subtree t) at which the running sum, started with facc
    // before index st, becomes <= 0.  returns -1 if none (then facc includes the whole range)
    int facc;
    int findFirst(int t, int st) {
        if (!t) return -1;
        const Node &n = T[t];
        if (st >= n.sz) return -1;
        if (st <= 0 && facc + n.mn > 0) {
            facc += n.sum;
            return -1;
        }
        int ls = T[n.l].sz;
        if (st < ls) {
            int r = findFirst(n.l, st);
            if (r >= 0) return r;
        }
        if (st <= ls) {
            facc += n.v;
            if (facc <= 0) return ls;
        }
        int r = findFirst(n.r, st - ls - 1);
        return r >= 0 ? ls + 1 + r : -1;
    }
    // matching ')' of the '(' at index i; -1 if not found
    int match(int i) {
        facc = 0;
        return findFirst(root, i);
    }

    string dump() const {
        string out;
        out.reserve(len());
        vector<int> stk;
        int t = root;
        while (t || !stk.empty()) {
            while (t) {
                stk.push_back(t);
                t = T[t].l;
            }
            t = stk.back();
            stk.pop_back();
            out.push_back(T[t].v > 0 ? '(' : ')');
            t = T[t].r;
        }
        return out;
    }
};

// ---------------------------------------------------------------------------------------
// operations.  Char-level translation (orig = indices before the operation):
//  op1  (((A)B)C)    : '(' at x+2 moves to just after b=match(x+1)
//  op2  ((A)(B)C)    : p=match(x+1), s[p+1]=='(' , m=match(p+1); '(' at p+1 moves to just after m
//  op3  (A)((B)C)    : q=match(x), s[q+1]=s[q+2]=='(' , m=match(q+2); '(' at q+1 moves to x,
//                      '(' at q+2 moves to just after m
//  op4  (A)(B)(C)    : q=match(x), s[q+1]=='(' , r=match(q+1), s[r+1]=='('; '(' at q+1 moves to x
// Edits are applied from right to left so the original indices stay valid.
// ---------------------------------------------------------------------------------------
static bool applyOp(Seq &S, int op, long long x) {
    long long len = S.len();
    if (op == 5) {
        if (x < 0 || x > len) return false;
        S.ins((int)x, 1);
        S.ins((int)x + 1, -1);
        return true;
    }
    if (op == 6) {
        if (x < 0 || x + 2 > len) return false;
        if (S.at((int)x) != 1 || S.at((int)x + 1) != -1) return false;
        S.del((int)x);
        S.del((int)x);
        return true;
    }
    if (op < 1 || op > 4) return false;
    if (x < 0 || x + 6 > len) return false;
    int xi = (int)x;
    if (S.at(xi) != 1) return false;
    if (op == 1) {
        if (S.at(xi + 1) != 1 || S.at(xi + 2) != 1) return false;
        int b = S.match(xi + 1);
        if (b < 0) return false;
        S.ins(b + 1, 1);
        S.del(xi + 2);
        return true;
    }
    if (op == 2) {
        if (S.at(xi + 1) != 1) return false;
        int p = S.match(xi + 1);
        if (p < 0 || p + 1 >= len) return false;
        if (S.at(p + 1) != 1) return false;
        int m = S.match(p + 1);
        if (m < 0) return false;
        S.ins(m + 1, 1);
        S.del(p + 1);
        return true;
    }
    int q = S.match(xi);
    if (q < 0) return false;
    if (op == 3) {
        if (q + 2 >= len) return false;
        if (S.at(q + 1) != 1 || S.at(q + 2) != 1) return false;
        int m = S.match(q + 2);
        if (m < 0) return false;
        S.ins(m + 1, 1);
        S.del(q + 2);
        S.del(q + 1);
        S.ins(xi, 1);
        return true;
    }
    // op 4
    if (q + 1 >= len) return false;
    if (S.at(q + 1) != 1) return false;
    int r = S.match(q + 1);
    if (r < 0 || r + 1 >= len) return false;
    if (S.at(r + 1) != 1) return false;
    S.del(q + 1);
    S.ins(xi, 1);
    return true;
}

// ---------------------------------------------------------------------------------------
// score
// ---------------------------------------------------------------------------------------
static double scoreOf(long long n, long long Q) {
    if (Q == 0) return 100.0;
    // P_low <= 60  <=>  (3n-Q)/(1.1n) <= 1  <=>  10*(3n-Q) <= 11n  (exact integer test)
    if (10 * (3 * n - Q) <= 11 * n) {
        double p = 60.0 * (double)(3 * n - Q) / (1.1 * (double)n);
        if (p < 0) p = 0;
        return p;
    }
    double r = 1.9 * (double)n / (double)Q;
    double p = 60.0 + log(r);
    if (p > 100.0) p = 100.0;
    return p;
}

// ---------------------------------------------------------------------------------------
// contestant output tokeniser
// ---------------------------------------------------------------------------------------
struct Tokenizer {
    FILE *f;
    unsigned char buf[1 << 16];
    size_t pos = 0, n = 0;
    explicit Tokenizer(FILE *ff) : f(ff) {}
    int get() {
        if (pos == n) {
            n = fread(buf, 1, sizeof buf, f);
            pos = 0;
            if (n == 0) return -1;
        }
        return buf[pos++];
    }
    static bool isWs(int c) { return c == ' ' || c == '\n' || c == '\r' || c == '\t' || c == '\v' || c == '\f'; }
    // returns 0 on EOF, 1 on a well-formed integer token (value in val, saturated at +-1e15),
    // -1 on a malformed token
    int next(long long &val) {
        int c;
        do {
            c = get();
        } while (c != -1 && isWs(c));
        if (c == -1) return 0;
        bool neg = false;
        if (c == '-' || c == '+') {
            neg = (c == '-');
            c = get();
        }
        int nd = 0;
        long long v = 0;
        while (c >= '0' && c <= '9') {
            nd++;
            if (nd > 40) return -1;
            v = v * 10 + (c - '0');
            if (v > 1000000000000000LL) v = 1000000000000000LL;
            c = get();
        }
        if (nd == 0) return -1;
        if (c != -1 && !isWs(c)) return -1;
        val = neg ? -v : v;
        return 1;
    }
};

static int fail(const char *msg) {
    printf("invalid: %s\n", msg);
    printf("POINTS 0\n");
    return 0;
}

#ifndef NO_MAIN
int main(int argc, char **argv) {
    if (argc < 3) {
        printf("usage: check input output [ref]\n");
        printf("POINTS 0\n");
        return 0;
    }
    // ---- read the input (guaranteed valid, but be defensive) ----
    string n_s, s1, s2;
    {
        FILE *fi = fopen(argv[1], "rb");
        if (!fi) return fail("cannot open input");
        string all;
        char tmp[1 << 16];
        size_t k;
        while ((k = fread(tmp, 1, sizeof tmp, fi)) > 0) {
            all.append(tmp, k);
            if (all.size() > (64u << 20)) break;
        }
        fclose(fi);
        size_t p = 0;
        auto tok = [&](string &out) {
            while (p < all.size() && (unsigned char)all[p] <= 32) p++;
            size_t b = p;
            while (p < all.size() && (unsigned char)all[p] > 32) p++;
            out.assign(all, b, p - b);
        };
        tok(n_s);
        tok(s1);
        tok(s2);
    }
    long long n = atoll(n_s.c_str());
    if (n < 1 || n > 5000000 || (long long)s1.size() != 2 * n || (long long)s2.size() != 2 * n)
        return fail("malformed input file");
    for (const string *sp : {&s1, &s2}) {
        int h = 0;
        for (char c : *sp) {
            if (c == '(') h++;
            else if (c == ')') h--;
            else return fail("malformed input file (chars)");
            if (h < 0) return fail("malformed input file (unbalanced)");
        }
        if (h != 0) return fail("malformed input file (unbalanced)");
    }

    // ---- contestant output ----
    FILE *fo = fopen(argv[2], "rb");
    if (!fo) return fail("cannot open output");
    Tokenizer tk(fo);
    long long Qv = 0;
    int r = tk.next(Qv);
    if (r <= 0) return fail("missing or malformed Q");
    if (Qv < 0 || Qv > 3 * n) return fail("Q out of range [0, 3n]");

    Seq S;
    S.build(s1, (int)(2 * n + 16));
    int used5 = 0, used6 = 0;
    for (long long i = 0; i < Qv; i++) {
        long long op, x;
        r = tk.next(op);
        if (r <= 0) return fail("missing or malformed op");
        r = tk.next(x);
        if (r <= 0) return fail("missing or malformed x");
        if (op < 1 || op > 6) return fail("op out of range");
        if (op == 5 && ++used5 > 2) return fail("op 5 used more than twice");
        if (op == 6 && ++used6 > 2) return fail("op 6 used more than twice");
        if (!applyOp(S, (int)op, x)) {
            printf("invalid: operation #%lld (op %lld at %lld) not applicable\n", i + 1, op, x);
            printf("POINTS 0\n");
            return 0;
        }
    }
    {
        long long dummy;
        r = tk.next(dummy);
        if (r != 0) return fail("trailing data after the last operation");
    }
    fclose(fo);
    if (S.len() != 2 * n) return fail("final length differs");
    string fin = S.dump();
    if (fin != s2) return fail("final sequence differs from s2");
    double pts = scoreOf(n, Qv);
    printf("valid: n=%lld Q=%lld Q/n=%.4f\n", n, Qv, (double)Qv / (double)n);
    printf("POINTS %.9f\n", pts);
    return 0;
}
#endif
