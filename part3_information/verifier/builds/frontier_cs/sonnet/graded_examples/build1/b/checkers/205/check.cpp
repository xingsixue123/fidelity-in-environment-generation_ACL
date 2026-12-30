// Checker for problem 205: Sequence Transformation (parenthesis sequences).
// usage: check <input> <output> <reference>   (reference unused: a = 1.9 n is formula based)
//
// Simulation: implicit treap over the current bracket string; each of ops 1-4 is a block move
// found with matching-bracket queries; ops 5/6 insert/remove "()".
#include <bits/stdc++.h>
using namespace std;

static void finish(double p) {
    if (!(p >= 0)) p = 0;
    if (p > 100) p = 100;
    printf("POINTS %.6f\n", p);
    exit(0);
}
static void fail(const char* why) {
    printf("invalid: %s\n", why);
    finish(0);
}
static bool readFile(const char* path, string& s, size_t cap) {
    FILE* f = fopen(path, "rb");
    if (!f) return false;
    static char buf[1 << 16];
    size_t r;
    while ((r = fread(buf, 1, sizeof buf, f)) > 0) {
        if (s.size() + r > cap) { s.append(buf, cap - s.size()); fclose(f); return true; }
        s.append(buf, r);
    }
    fclose(f);
    return true;
}

// ---------------- treap ----------------
struct Node {
    int l, r, sz, val, sum, mn;  // mn = minimum over non-empty prefixes of subtree sequence
    unsigned pri;
};
static vector<Node> T;
static mt19937 rng(712367);
static int newNode(int v) {
    Node nd;
    nd.l = nd.r = 0;
    nd.sz = 1;
    nd.val = v;
    nd.sum = v;
    nd.mn = v;
    nd.pri = rng();
    T.push_back(nd);
    return (int)T.size() - 1;
}
static inline void pull(int t) {
    Node& n = T[t];
    int sz = 1, sum = n.val, mn;
    int L = n.l, R = n.r;
    if (L) {
        sz += T[L].sz;
        mn = T[L].mn;
        sum = T[L].sum + n.val;
        mn = min(mn, T[L].sum + n.val);
    } else {
        mn = n.val;
    }
    if (R) {
        sz += T[R].sz;
        mn = min(mn, sum + T[R].mn);
        sum += T[R].sum;
    }
    n.sz = sz;
    n.sum = sum;
    n.mn = mn;
}
static int merge(int a, int b) {
    if (!a) return b;
    if (!b) return a;
    if (T[a].pri > T[b].pri) {
        T[a].r = merge(T[a].r, b);
        pull(a);
        return a;
    } else {
        T[b].l = merge(a, T[b].l);
        pull(b);
        return b;
    }
}
// split first k elements into a, rest into b
static void split(int t, int k, int& a, int& b) {
    if (!t) { a = b = 0; return; }
    int lsz = T[t].l ? T[T[t].l].sz : 0;
    if (k <= lsz) {
        split(T[t].l, k, a, T[t].l);
        b = t;
        pull(t);
    } else {
        split(T[t].r, k - lsz - 1, T[t].r, b);
        a = t;
        pull(t);
    }
}
static int sizeOf(int t) { return t ? T[t].sz : 0; }
// value at position k (0-indexed)
static int charAt(int t, int k) {
    while (t) {
        int lsz = T[t].l ? T[T[t].l].sz : 0;
        if (k < lsz) t = T[t].l;
        else if (k == lsz) return T[t].val;
        else { k -= lsz + 1; t = T[t].r; }
    }
    return 0;
}
// in the sequence rooted at t (starting with an open bracket), first index j such that prefix sum == 0; -1 if none
static int firstZero(int t) {
    if (!t || T[t].mn > 0) return -1;
    int idx = 0, acc = 0;
    while (t) {
        int L = T[t].l;
        if (L && acc + T[L].mn <= 0) { t = L; continue; }
        int lsz = L ? T[L].sz : 0;
        int lsum = L ? T[L].sum : 0;
        if (acc + lsum + T[t].val <= 0) return idx + lsz;
        idx += lsz + 1;
        acc += lsum + T[t].val;
        t = T[t].r;
    }
    return -1;
}
static int root = 0;
// matching index of the open bracket at position i (assumes s[i]=='('), -1 if not found
static int matchOf(int i) {
    int a, b;
    split(root, i, a, b);
    int j = firstZero(b);
    root = merge(a, b);
    if (j < 0) return -1;
    return i + j;
}
static void collect(int t, string& s) {
    // iterative in-order
    vector<int> st;
    int cur = t;
    while (cur || !st.empty()) {
        while (cur) { st.push_back(cur); cur = T[cur].l; }
        cur = st.back();
        st.pop_back();
        s.push_back(T[cur].val > 0 ? '(' : ')');
        cur = T[cur].r;
    }
}
// rebuild: root = A + B + C + ... from pieces given as [l,r) ranges of the old sequence
static void rearrange(const vector<array<int, 2>>& pieces, int oldLen) {
    // pieces are ranges [l, r) of the old sequence (r >= l); concatenated in order; they must partition [0, oldLen)
    // split old into the pieces by sorted boundaries
    vector<int> bounds;
    for (auto& p : pieces) { bounds.push_back(p[0]); bounds.push_back(p[1]); }
    sort(bounds.begin(), bounds.end());
    bounds.erase(unique(bounds.begin(), bounds.end()), bounds.end());
    // split into atomic segments between consecutive boundaries
    map<int, int> segRoot;  // start -> root of segment [start, nextBound)
    int rest = root;
    int base = 0;
    vector<int> bs;
    for (int b : bounds) if (b > 0 && b < oldLen) bs.push_back(b);
    int prev = 0;
    vector<pair<int, int>> segs;  // (start, root)
    for (int b : bs) {
        int a, c;
        split(rest, b - prev, a, c);
        segs.push_back({prev, a});
        rest = c;
        prev = b;
    }
    segs.push_back({prev, rest});
    (void)base;
    int res = 0;
    for (auto& p : pieces) {
        if (p[0] >= p[1]) continue;
        for (auto& sg : segs) {
            int st = sg.first;
            if (st >= p[0] && st < p[1]) res = merge(res, sg.second);
        }
    }
    root = res;
}

static int cnt5 = 0, cnt6 = 0;
// apply one operation to the current sequence; returns nullptr on success, else a failure message
static const char* applyOp(long long op, long long xx) {
    int curLen = sizeOf(root);
    if (op < 1 || op > 6) return "bad op number";
    if (xx < 0 || xx > curLen) return "position out of range";
    int x = (int)xx;
    if (op == 5) {
        if (cnt5 + 1 > 2) return "op 5 used more than twice";
        cnt5++;
        int a, b;
        split(root, x, a, b);
        int o = newNode(1), c = newNode(-1);
        int pr = merge(o, c);
        root = merge(merge(a, pr), b);
        return nullptr;
    }
    if (op == 6) {
        if (cnt6 + 1 > 2) return "op 6 used more than twice";
        cnt6++;
        if (x + 1 >= curLen) return "op 6 out of range";
        if (charAt(root, x) != 1 || charAt(root, x + 1) != -1) return "op 6 target is not ()";
        int a, b, c;
        split(root, x, a, b);
        split(b, 2, b, c);
        root = merge(a, c);
        return nullptr;
    }
    if (x >= curLen) return "position out of range";
    if (charAt(root, x) != 1) return "pattern must start with (";
    vector<array<int, 2>> pcs;
    if (op == 1) {
        // ( ( ( A ) B ) C ) -> ( ( A ) B ) ( C )
        if (x + 2 >= curLen || charAt(root, x + 1) != 1 || charAt(root, x + 2) != 1) return "op1 pattern not found";
        int m1 = matchOf(x + 1);
        if (m1 < 0) return "op1 pattern not found";
        pcs = {{0, x}, {x + 1, m1 + 1}, {x, x + 1}, {m1 + 1, curLen}};
    } else if (op == 2) {
        // ( (A) (B) C ) -> ( (A) B ) ( C )
        if (x + 1 >= curLen || charAt(root, x + 1) != 1) return "op2 pattern not found";
        int z = matchOf(x + 1);
        if (z < 0 || z + 1 >= curLen || charAt(root, z + 1) != 1) return "op2 pattern not found";
        int w = matchOf(z + 1);
        if (w < 0) return "op2 pattern not found";
        pcs = {{0, z + 1}, {z + 2, w + 1}, {z + 1, z + 2}, {w + 1, curLen}};
    } else if (op == 3) {
        // (A) ( (B) C ) -> ( (A) B ) ( C )
        int c1 = matchOf(x);
        if (c1 < 0 || c1 + 2 >= curLen || charAt(root, c1 + 1) != 1 || charAt(root, c1 + 2) != 1) return "op3 pattern not found";
        int w = matchOf(c1 + 2);
        if (w < 0) return "op3 pattern not found";
        // old: [0,x) o1 A c1 o2 o3 B c3 rest ; new: o2 o1 A c1 B c3 o3 rest
        pcs = {{0, x}, {c1 + 1, c1 + 2}, {x, c1 + 1}, {c1 + 3, w + 1}, {c1 + 2, c1 + 3}, {w + 1, curLen}};
    } else {
        // (A)(B)(C) -> ((A)B)(C)
        int c1 = matchOf(x);
        if (c1 < 0 || c1 + 1 >= curLen || charAt(root, c1 + 1) != 1) return "op4 pattern not found";
        int c2 = matchOf(c1 + 1);
        if (c2 < 0 || c2 + 1 >= curLen || charAt(root, c2 + 1) != 1) return "op4 pattern not found";
        // old: [0,x) o1 A c1 o2 B c2 rest ; new: o2 o1 A c1 B c2 rest
        pcs = {{0, x}, {c1 + 1, c1 + 2}, {x, c1 + 1}, {c1 + 2, c2 + 1}, {c2 + 1, curLen}};
    }
    rearrange(pcs, curLen);
    return nullptr;
}

int main(int argc, char** argv) {
    if (argc < 3) fail("usage");
    string in;
    readFile(argv[1], in, 1u << 26);
    long long n;
    string s1, s2;
    {
        istringstream is(in);
        if (!(is >> n >> s1 >> s2)) { printf("bad input\n"); finish(0); }
    }
    long long len = s1.size();
    if (n < 1 || (long long)s1.size() != 2 * n || (long long)s2.size() != 2 * n) { printf("bad input\n"); finish(0); }
    string out;
    if (!readFile(argv[2], out, 1u << 25)) fail("cannot open output");
    // tokenise integers
    vector<long long> tok;
    {
        size_t i = 0, S = out.size();
        while (i < S) {
            while (i < S && isspace((unsigned char)out[i])) i++;
            if (i >= S) break;
            size_t j = i;
            bool neg = false;
            if (out[j] == '-' || out[j] == '+') { neg = out[j] == '-'; j++; }
            size_t d0 = j;
            long long v = 0;
            while (j < S && isdigit((unsigned char)out[j])) {
                if (j - d0 > 17) fail("number too long");
                v = v * 10 + (out[j] - '0');
                j++;
            }
            if (j == d0) fail("non-integer token");
            if (j < S && !isspace((unsigned char)out[j])) fail("non-integer token");
            tok.push_back(neg ? -v : v);
            i = j;
            if (tok.size() > 2 * (size_t)(3 * n) + 8) fail("too many tokens");
        }
    }
    if (tok.empty()) fail("empty output");
    long long Q = tok[0];
    if (Q < 0 || Q > 3 * n) fail("Q out of range");
    if ((long long)tok.size() != 1 + 2 * Q) fail("token count does not match Q");
    // build treap from s1 by repeated merging
    T.reserve(len + 16);
    {
        Node z;
        z.l = z.r = 0; z.sz = 0; z.val = 0; z.sum = 0; z.mn = 0; z.pri = 0;
        T.push_back(z);  // null node 0
    }
    for (long long i = 0; i < len; i++) root = merge(root, newNode(s1[i] == '(' ? 1 : -1));
    for (long long q = 0; q < Q; q++) {
        const char* err = applyOp(tok[1 + 2 * q], tok[2 + 2 * q]);
        if (err) fail(err);
    }
    string fin;
    fin.reserve(sizeOf(root));
    collect(root, fin);
    if (fin != s2) fail("final sequence differs from s2");
    double P;
    if (Q == 0) P = 100.0;
    else {
        double pl = 60.0 * max(0.0, (3.0 * n - Q) / (1.1 * n));
        if (pl <= 60.0) P = pl;
        else P = min(100.0, 60.0 + log(1.9 * n / (double)Q));
    }
    printf("valid Q=%lld n=%lld\n", Q, n);
    finish(P);
}
