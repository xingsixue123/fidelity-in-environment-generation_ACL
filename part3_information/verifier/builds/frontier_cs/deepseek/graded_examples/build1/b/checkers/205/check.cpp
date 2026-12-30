#include <bits/stdc++.h>
using namespace std;

struct Node {
    char ch;
    int pri, l, r, sz, sum, mn;
};

static const int INF = 1000000000;
static vector<Node> tr;

static inline void upd(int t) {
    if (!t) return;
    int L = tr[t].l, R = tr[t].r;
    tr[t].sz = 1 + (L ? tr[L].sz : 0) + (R ? tr[R].sz : 0);
    tr[t].sum = (L ? tr[L].sum : 0) + (tr[t].ch == '(' ? 1 : -1) + (R ? tr[R].sum : 0);
    int mn = INF;
    int pre = 0;
    if (L) { mn = min(mn, tr[L].mn); pre += tr[L].sum; }
    pre += (tr[t].ch == '(' ? 1 : -1);
    mn = min(mn, pre);
    if (R) mn = min(mn, pre + tr[R].mn);
    tr[t].mn = mn;
}

static int newNode(char c) {
    Node x;
    x.ch = c;
    x.pri = (int)((unsigned)rand() * 2654435761u);
    x.l = x.r = 0;
    x.sz = 1;
    x.sum = (c == '(' ? 1 : -1);
    x.mn = x.sum;
    tr.push_back(x);
    return (int)tr.size() - 1;
}

static void split(int t, int k, int &a, int &b) {
    if (!t) { a = b = 0; return; }
    int L = tr[t].l;
    int ls = L ? tr[L].sz : 0;
    if (k <= ls) {
        split(L, k, a, tr[t].l);
        b = t;
        upd(b);
    } else {
        split(tr[t].r, k - ls - 1, tr[t].r, b);
        a = t;
        upd(a);
    }
}

static int merge(int a, int b) {
    if (!a) return b;
    if (!b) return a;
    if (tr[a].pri > tr[b].pri) {
        tr[a].r = merge(tr[a].r, b);
        upd(a);
        return a;
    } else {
        tr[b].l = merge(a, tr[b].l);
        upd(b);
        return b;
    }
}

static char charAt(int t, int k) {
    while (t) {
        int L = tr[t].l;
        int ls = L ? tr[L].sz : 0;
        if (k < ls) t = L;
        else if (k == ls) return tr[t].ch;
        else { k -= ls + 1; t = tr[t].r; }
    }
    return 0;
}

static int prefixBefore(int t, int k) {
    if (!t || k <= 0) return 0;
    int L = tr[t].l;
    int ls = L ? tr[L].sz : 0;
    if (k <= ls) return prefixBefore(L, k);
    int res = (L ? tr[L].sum : 0) + (tr[t].ch == '(' ? 1 : -1);
    if (k == ls + 1) return res;
    return res + prefixBefore(tr[t].r, k - ls - 1);
}

static int firstLE(int t, int acc, int target) {
    if (!t) return -1;
    int L = tr[t].l;
    if (L && (long long)acc + tr[L].mn <= target) return firstLE(L, acc, target);
    int ls = L ? tr[L].sz : 0;
    int val = acc + (L ? tr[L].sum : 0) + (tr[t].ch == '(' ? 1 : -1);
    if (val <= target) return ls;
    int R = tr[t].r;
    if (R) {
        int q = firstLE(R, val, target);
        if (q >= 0) return ls + 1 + q;
    }
    return -1;
}

// Returns the index of the ')' matching '(' at position l, or -1.
static int getClose(int &root, int l) {
    int pre = prefixBefore(root, l);
    int A, B;
    split(root, l + 1, A, B);
    int acc = tr[A].sum;          // prefix through position l
    int target = pre;             // need first prefix <= pre
    int off = firstLE(B, acc, target);
    root = merge(A, B);
    if (off < 0) return -1;
    return l + 1 + off;
}

static void collect(int t, string &s) {
    if (!t) return;
    collect(tr[t].l, s);
    s.push_back(tr[t].ch);
    collect(tr[t].r, s);
}

static bool readInts(const string &path, vector<long long> &out, size_t maxCount) {
    FILE *f = fopen(path.c_str(), "rb");
    if (!f) return false;
    out.clear();
    char buf[1 << 16];
    size_t nread;
    string tok;
    auto flush = [&]() -> bool {
        if (tok.empty()) return true;
        if (out.size() >= maxCount) return false;
        char *end = nullptr;
        errno = 0;
        long long v = strtoll(tok.c_str(), &end, 10);
        if (errno != 0 || end == tok.c_str() || *end != '\0') return false;
        out.push_back(v);
        tok.clear();
        return true;
    };
    while ((nread = fread(buf, 1, sizeof(buf), f)) > 0) {
        for (size_t i = 0; i < nread; ++i) {
            unsigned char c = (unsigned char)buf[i];
            if (isspace(c)) { if (!flush()) { fclose(f); return false; } }
            else { if (tok.size() > 40) { fclose(f); return false; } tok.push_back((char)c); }
        }
    }
    bool ok = flush();
    fclose(f);
    return ok;
}

int main(int argc, char **argv) {
    if (argc < 4) { printf("POINTS 0\n"); return 0; }
    ifstream fin(argv[1]);
    long long n;
    string s1, s2;
    if (!(fin >> n >> s1 >> s2)) { printf("POINTS 0\n"); return 0; }
    if (n < 1 || n > 100000 || (long long)s1.size() != 2 * n || (long long)s2.size() != 2 * n)
        { printf("POINTS 0\n"); return 0; }

    size_t maxTokens = (size_t)(1 + 2 * (3 * n + 1));
    vector<long long> out;
    if (!readInts(argv[2], out, maxTokens)) { printf("POINTS 0\n"); return 0; }
    if (out.empty()) { printf("POINTS 0\n"); return 0; }
    long long Q = out[0];
    if (Q < 0 || Q > 3 * n) { printf("POINTS 0\n"); return 0; }
    if ((long long)out.size() != 1 + 2 * Q) { printf("POINTS 0\n"); return 0; }

    tr.clear();
    tr.push_back(Node{0, 0, 0, 0, 0, 0, 0}); // index 0 null
    tr.reserve((size_t)(2 * n + 100));
    int root = 0;
    for (char c : s1) root = merge(root, newNode(c));

    int cnt5 = 0, cnt6 = 0;
    for (long long qi = 0; qi < Q; ++qi) {
        long long op = out[1 + 2 * qi];
        long long xx = out[2 + 2 * qi];
        if (op < 1 || op > 6) { printf("POINTS 0\n"); return 0; }
        int len = root ? tr[root].sz : 0;
        if (op <= 4) {
            if (xx < 0 || xx >= len) { printf("POINTS 0\n"); return 0; }
            int x = (int)xx;
            if (charAt(root, x) != '(') { printf("POINTS 0\n"); return 0; }

            if (op == 1) {
                int nclose = getClose(root, x);
                if (nclose < 0 || x + 1 >= nclose || charAt(root, x + 1) != '(')
                    { printf("POINTS 0\n"); return 0; }
                int mclose = getClose(root, x + 1);
                if (mclose < 0 || mclose >= nclose || x + 2 >= mclose || charAt(root, x + 2) != '(')
                    { printf("POINTS 0\n"); return 0; }
                int A, rest, Nspan, B;
                split(root, x, A, rest);
                split(rest, nclose - x + 1, Nspan, B);
                int s = nclose - x + 1;
                int mrel = mclose - x;
                int o1, M, rem, C, o2;
                split(Nspan, 1, o1, M);
                split(M, mrel, M, rem);
                int Clen = s - 1 - mrel;
                split(rem, Clen, C, o2);
                int t = merge(M, merge(o1, merge(C, o2)));
                root = merge(merge(A, t), B);
            } else if (op == 2) {
                int nclose = getClose(root, x);
                if (nclose < 0 || x + 1 >= nclose || charAt(root, x + 1) != '(')
                    { printf("POINTS 0\n"); return 0; }
                int xclose = getClose(root, x + 1);
                if (xclose < 0 || xclose + 1 >= nclose || charAt(root, xclose + 1) != '(')
                    { printf("POINTS 0\n"); return 0; }
                int yclose = getClose(root, xclose + 1);
                if (yclose < 0 || yclose >= nclose) { printf("POINTS 0\n"); return 0; }
                int A, rest, Nspan, B;
                split(root, x, A, rest);
                split(rest, nclose - x + 1, Nspan, B);
                int Xlen = xclose - x;
                int Ylen = yclose - xclose;
                int Clen = nclose - yclose - 1;
                int o1, X, Ypart, rem, C, o2;
                split(Nspan, 1, o1, X);
                split(X, Xlen, X, Ypart);
                split(Ypart, Ylen, Ypart, rem);
                int yopen, tmp, ycloseN;
                split(Ypart, 1, yopen, tmp);
                split(tmp, Ylen - 2, tmp, ycloseN);
                // B content of Y is tmp
                int Bpart = tmp;
                split(rem, Clen, C, o2);
                int t = merge(o1, merge(X, merge(Bpart, merge(o2, merge(yopen, merge(C, ycloseN))))));
                root = merge(merge(A, t), B);
            } else if (op == 3) {
                int xclose = getClose(root, x);
                if (xclose < 0 || xclose + 1 >= len || charAt(root, xclose + 1) != '(')
                    { printf("POINTS 0\n"); return 0; }
                int nstart = xclose + 1;
                int nclose = getClose(root, nstart);
                if (nclose < 0 || nstart + 1 >= nclose || charAt(root, nstart + 1) != '(')
                    { printf("POINTS 0\n"); return 0; }
                int zstart = nstart + 1;
                int zclose = getClose(root, zstart);
                if (zclose < 0 || zclose >= nclose) { printf("POINTS 0\n"); return 0; }
                int A, rest, span, B;
                split(root, x, A, rest);
                split(rest, nclose - x + 1, span, B);
                int Xlen = xclose - x + 1;
                int Blen = zclose - zstart - 1;
                int Clen = nclose - zclose - 1;
                int X, nopen, zopen, Bpart, zcloseN, C, ncloseN, rem;
                split(span, Xlen, X, rem);
                split(rem, 1, nopen, rem);
                split(rem, 1, zopen, rem);
                split(rem, Blen, Bpart, rem);
                split(rem, 1, zcloseN, rem);
                split(rem, Clen, C, ncloseN);
                int t = merge(nopen, merge(X, merge(Bpart, merge(ncloseN, merge(zopen, merge(C, zcloseN))))));
                root = merge(merge(A, t), B);
            } else {
                int xclose = getClose(root, x);
                if (xclose < 0 || xclose + 1 >= len || charAt(root, xclose + 1) != '(')
                    { printf("POINTS 0\n"); return 0; }
                int ystart = xclose + 1;
                int yclose = getClose(root, ystart);
                if (yclose < 0 || yclose + 1 >= len || charAt(root, yclose + 1) != '(')
                    { printf("POINTS 0\n"); return 0; }
                int zstart = yclose + 1;
                int zclose = getClose(root, zstart);
                if (zclose < 0) { printf("POINTS 0\n"); return 0; }
                int A, rest, span, B;
                split(root, x, A, rest);
                split(rest, zclose - x + 1, span, B);
                int Xlen = xclose - x + 1;
                int Blen = yclose - ystart - 1;
                int Zlen = zclose - zstart + 1;
                int X, yopen, Bpart, ycloseN, Z, rem;
                split(span, Xlen, X, rem);
                split(rem, 1, yopen, rem);
                split(rem, Blen, Bpart, rem);
                split(rem, 1, ycloseN, rem);
                split(rem, Zlen, Z, rem);
                int t = merge(yopen, merge(X, merge(Bpart, merge(ycloseN, Z))));
                root = merge(merge(A, t), B);
            }
        } else if (op == 5) {
            if (++cnt5 > 2) { printf("POINTS 0\n"); return 0; }
            if (xx < 0 || xx > len) { printf("POINTS 0\n"); return 0; }
            int A, B;
            split(root, (int)xx, A, B);
            int o = newNode('('), c = newNode(')');
            root = merge(A, merge(o, merge(c, B)));
        } else {
            if (++cnt6 > 2) { printf("POINTS 0\n"); return 0; }
            if (xx < 0 || xx + 1 >= len) { printf("POINTS 0\n"); return 0; }
            int x = (int)xx;
            if (charAt(root, x) != '(' || charAt(root, x + 1) != ')')
                { printf("POINTS 0\n"); return 0; }
            int A, rem, drop, B;
            split(root, x, A, rem);
            split(rem, 2, drop, B);
            root = merge(A, B);
        }
    }

    string res;
    res.reserve((size_t)(2 * n + 4));
    collect(root, res);
    if (res != s2) { printf("POINTS 0\n"); return 0; }

    double P;
    if (Q == 0) P = 100.0;
    else {
        double low = 60.0 * max(0.0, (3.0 * n - (double)Q) / (1.1 * (double)n));
        if (low <= 60.0) P = max(0.0, low);
        else {
            double aRef = 1.9 * (double)n;
            double r = aRef / (double)Q;
            P = min(100.0, 60.0 + log(r));
        }
    }
    if (!(P >= 0.0)) P = 0.0;
    if (P > 100.0) P = 100.0;
    printf("POINTS %.10f\n", P);
    return 0;
}
