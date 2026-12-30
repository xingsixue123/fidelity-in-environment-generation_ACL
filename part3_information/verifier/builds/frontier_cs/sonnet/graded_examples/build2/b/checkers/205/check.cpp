// Checker for 205: transforming parenthesis sequences with local rotations (ops 1-4) and insert/remove "()" (ops 5,6)
// The sequence is kept in an implicit treap (value +1 for '(' and -1 for ')'), with subtree sum / min-prefix,
// so that every operation costs O(log n).
#include "tok.h"
#include <vector>
#include <algorithm>
#include <string>
#include <random>

struct Node {
    int l, r;
    unsigned pri;
    int sz, sum, mn;  // mn = minimum over non-empty prefixes of the subtree
    signed char v;
};
static std::vector<Node> T;  // index 0 is the null node

static inline void upd(int x) {
    Node& n = T[x];
    const Node& L = T[n.l];
    const Node& R = T[n.r];
    n.sz = L.sz + 1 + R.sz;
    n.sum = L.sum + n.v + R.sum;
    int m = n.v;
    if (n.l) m = std::min(L.mn, L.sum + n.v);
    if (n.r) m = std::min(m, L.sum + n.v + R.mn);
    n.mn = m;
}
static int merge(int a, int b) {
    if (!a) return b;
    if (!b) return a;
    if (T[a].pri > T[b].pri) {
        T[a].r = merge(T[a].r, b);
        upd(a);
        return a;
    } else {
        T[b].l = merge(a, T[b].l);
        upd(b);
        return b;
    }
}
// split first k elements into a, rest into b
static void split(int t, int k, int& a, int& b) {
    if (!t) { a = b = 0; return; }
    if (T[T[t].l].sz >= k) {
        b = t;
        split(T[t].l, k, a, T[t].l);
        upd(t);
    } else {
        a = t;
        split(T[t].r, k - T[T[t].l].sz - 1, T[t].r, b);
        upd(t);
    }
}
static int root = 0;
static int len() { return T[root].sz; }
static int at(int i) {  // value at index i (0-based), requires 0 <= i < len
    int t = root;
    while (t) {
        int ls = T[T[t].l].sz;
        if (i < ls) t = T[t].l;
        else if (i == ls) return T[t].v;
        else { i -= ls + 1; t = T[t].r; }
    }
    return 0;
}
// index (0-based) of the first element of subtree t where the running sum becomes <= 0
static int firstNonPos(int t) {
    int acc = 0, base = 0;
    while (t) {
        const Node& n = T[t];
        if (n.l && acc + T[n.l].mn <= 0) { t = n.l; continue; }
        acc += T[n.l].sum + n.v;
        base += T[n.l].sz;
        if (acc <= 0) return base;
        base += 1;
        t = n.r;
    }
    return -1;
}
// matching ')' of the '(' at index i (assumes at(i) == +1); returns -1 if none
static int matchOf(int i) {
    int a, b;
    split(root, i, a, b);
    int j = firstNonPos(b);
    root = merge(a, b);
    return j < 0 ? -1 : i + j;
}
// rotate the segment [l, r] left by one (first element goes to the end)
static void rotL(int l, int r) {
    int a, b, c, d;
    split(root, l, a, b);
    split(b, r - l + 1, c, d);
    int x, y;
    split(c, 1, x, y);
    root = merge(merge(a, merge(y, x)), d);
}
// rotate the segment [l, r] right by one (last element goes to the front)
static void rotR(int l, int r) {
    int a, b, c, d;
    split(root, l, a, b);
    split(b, r - l + 1, c, d);
    int x, y;
    split(c, r - l, x, y);
    root = merge(merge(a, merge(y, x)), d);
}
static std::mt19937 rng(712367);
static int newNode(int v) {
    Node n;
    n.l = n.r = 0;
    n.pri = rng();
    n.v = (signed char)v;
    n.sz = 1;
    n.sum = v;
    n.mn = v;
    T.push_back(n);
    return (int)T.size() - 1;
}

int main(int argc, char** argv) {
    if (argc < 3) { printf("usage\nPOINTS 0\n"); return 0; }
    long long n;
    std::string s1, s2;
    {
        FILE* f = fopen(argv[1], "r");
        if (!f || fscanf(f, "%lld", &n) != 1) { printf("bad input\nPOINTS 0\n"); return 0; }
        char* buf = (char*)malloc(2 * n + 16);
        if (fscanf(f, "%s", buf) != 1) { printf("bad input\nPOINTS 0\n"); return 0; }
        s1 = buf;
        if (fscanf(f, "%s", buf) != 1) { printf("bad input\nPOINTS 0\n"); return 0; }
        s2 = buf;
        free(buf);
        fclose(f);
    }
    Tok t;
    if (!t.open(argv[2])) fail("cannot open output");
    char b[64];
    if (t.next(b, sizeof b) != 1) fail("missing Q");
    long long Q;
    if (!parseLL(b, Q)) fail("Q is not an integer");
    if (Q < 0 || Q > 3 * n) fail("Q out of range (0..3n)");
    // build treap from s1 (linear-time Cartesian tree build with random priorities)
    int L0 = (int)s1.size();
    T.reserve(L0 + 8);
    T.push_back(Node{0, 0, 0, 0, 0, 0, 0});
    {
        std::vector<int> stk;
        for (int i = 0; i < L0; i++) {
            int x = newNode(s1[i] == '(' ? 1 : -1);
            int last = 0;
            while (!stk.empty() && T[stk.back()].pri < T[x].pri) {
                last = stk.back();
                stk.pop_back();
                upd(last);
            }
            T[x].l = last;
            if (!stk.empty()) T[stk.back()].r = x;
            stk.push_back(x);
        }
        // finalize: update from the top of the stack downward is wrong; recompute all by post-order
        // (iterative post-order over the tree)
        if (!stk.empty()) {
            root = stk[0];
            std::vector<int> order, st;
            st.push_back(root);
            while (!st.empty()) {
                int x = st.back();
                st.pop_back();
                order.push_back(x);
                if (T[x].l) st.push_back(T[x].l);
                if (T[x].r) st.push_back(T[x].r);
            }
            for (int i = (int)order.size() - 1; i >= 0; i--) upd(order[i]);
        }
    }
    int cnt5 = 0, cnt6 = 0;
    for (long long k = 0; k < Q; k++) {
        long long op, x;
        if (t.next(b, sizeof b) != 1 || !parseLL(b, op)) fail("missing / malformed op");
        if (t.next(b, sizeof b) != 1 || !parseLL(b, x)) fail("missing / malformed position");
        if (op < 1 || op > 6) fail("operation id out of range");
        int Ln = len();
        if (op == 5) {
            if (++cnt5 > 2) fail("op 5 used more than twice");
            if (x < 0 || x > Ln) fail("op 5 position out of range");
            int a, c;
            split(root, (int)x, a, c);
            root = merge(merge(a, merge(newNode(1), newNode(-1))), c);
            continue;
        }
        if (op == 6) {
            if (++cnt6 > 2) fail("op 6 used more than twice");
            if (x < 0 || x + 1 >= Ln) fail("op 6 position out of range");
            if (at((int)x) != 1 || at((int)x + 1) != -1) fail("op 6: no \"()\" at that position");
            int a, c, d;
            split(root, (int)x, a, c);
            split(c, 2, c, d);
            root = merge(a, d);
            continue;
        }
        if (x < 0 || x >= Ln) fail("position out of range");
        int xi = (int)x;
        if (at(xi) != 1) fail("pattern does not match (no '(' at position)");
        if (op == 1) {
            // ( ( ( A ) B ) C )
            if (xi + 2 >= Ln || at(xi + 1) != 1 || at(xi + 2) != 1) fail("op 1 pattern does not match");
            int bpos = matchOf(xi + 1);
            if (bpos < 0) fail("op 1 pattern does not match");
            rotL(xi + 2, bpos);
        } else if (op == 2) {
            // ( ( A ) ( B ) C )
            if (xi + 1 >= Ln || at(xi + 1) != 1) fail("op 2 pattern does not match");
            int a = matchOf(xi + 1);
            if (a < 0 || a + 1 >= Ln || at(a + 1) != 1) fail("op 2 pattern does not match");
            int bpos = matchOf(a + 1);
            if (bpos < 0) fail("op 2 pattern does not match");
            rotL(a + 1, bpos);
        } else if (op == 3) {
            // ( A ) ( ( B ) C )
            int a = matchOf(xi);
            if (a < 0 || a + 2 >= Ln || at(a + 1) != 1 || at(a + 2) != 1) fail("op 3 pattern does not match");
            int bpos = matchOf(a + 2);
            if (bpos < 0) fail("op 3 pattern does not match");
            rotR(xi + 1, a + 1);
            rotL(a + 2, bpos);
        } else {
            // ( A ) ( B ) ( C )
            int a = matchOf(xi);
            if (a < 0 || a + 1 >= Ln || at(a + 1) != 1) fail("op 4 pattern does not match");
            int bpos = matchOf(a + 1);
            if (bpos < 0 || bpos + 1 >= Ln || at(bpos + 1) != 1) fail("op 4 pattern does not match");
            rotR(xi + 1, a + 1);
        }
    }
    if (!t.atEof()) fail("extra tokens after the operations");
    // compare the final sequence with s2 (iterative in-order traversal)
    std::string cur;
    cur.reserve(len());
    {
        std::vector<int> st;
        int x = root;
        while (x || !st.empty()) {
            while (x) { st.push_back(x); x = T[x].l; }
            x = st.back();
            st.pop_back();
            cur.push_back(T[x].v > 0 ? '(' : ')');
            x = T[x].r;
        }
    }
    if (cur != s2) fail("final sequence differs from s2");
    double P;
    if (Q == 0) P = 100.0;
    else {
        double Pl = 60.0 * std::max(0.0, (3.0 * n - (double)Q) / (1.1 * n));
        if (Pl <= 60.0) P = Pl;
        else P = std::min(100.0, 60.0 + log(1.9 * (double)n / (double)Q));
    }
    printf("Q=%lld n=%lld Q/n=%.4f\n", Q, n, (double)Q / n);
    emit(P);
    return 0;
}
