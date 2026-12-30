// Problem 205: transform parenthesis sequence s1 into s2 with the listed operations (treap simulation).
#include "common.h"
using namespace std;

// ---------------------------------------------------------------- implicit treap over +1/-1 values
struct Treap {
    struct Node { int l = 0, r = 0, pri, sz = 1; int val, sum, mn; };   // mn = min prefix sum inside subtree (over non-empty prefixes)
    vector<Node> t;
    vector<int> freeList;
    uint64_t rng = 88172645463325252ULL;
    int root = 0;
    Treap() { t.reserve(1 << 18); t.push_back(Node()); t[0].sz = 0; t[0].sum = 0; t[0].mn = 0; t[0].val = 0; t[0].pri = 0; }
    uint32_t rnd() { rng ^= rng << 13; rng ^= rng >> 7; rng ^= rng << 17; return (uint32_t)(rng >> 16); }
    int newNode(int v) {
        int id;
        if (!freeList.empty()) { id = freeList.back(); freeList.pop_back(); }
        else { id = (int)t.size(); t.push_back(Node()); }
        Node& n = t[id];
        n.l = n.r = 0; n.pri = (int)(rnd() & 0x7fffffff); n.sz = 1; n.val = v; n.sum = v; n.mn = v;
        return id;
    }
    void pull(int x) {
        Node& n = t[x];
        const Node &L = t[n.l], &R = t[n.r];
        n.sz = L.sz + 1 + R.sz;
        n.sum = L.sum + n.val + R.sum;
        int m = INT_MAX;
        if (n.l) m = L.mn;
        m = min(m, L.sum + n.val);
        if (n.r) m = min(m, L.sum + n.val + R.mn);
        n.mn = m;
    }
    // split first k elements into a, rest into b
    void split(int x, int k, int& a, int& b) {
        if (!x) { a = b = 0; return; }
        if (t[t[x].l].sz >= k) {
            b = x;
            split(t[x].l, k, a, t[x].l);
            pull(x);
        } else {
            a = x;
            split(t[x].r, k - t[t[x].l].sz - 1, t[x].r, b);
            pull(x);
        }
    }
    int merge(int a, int b) {
        if (!a) return b;
        if (!b) return a;
        if (t[a].pri > t[b].pri) { t[a].r = merge(t[a].r, b); pull(a); return a; }
        t[b].l = merge(a, t[b].l); pull(b); return b;
    }
    int size() const { return t[root].sz; }
    // build from balanced array in O(n) via stack-free recursive build on sorted priorities: simple approach, sequential merge
    void build(const string& s) {
        // linear-time Cartesian-tree build using a stack
        vector<int> st;
        root = 0;
        for (char c : s) {
            int x = newNode(c == '(' ? 1 : -1);
            int last = 0;
            while (!st.empty() && t[st.back()].pri < t[x].pri) { last = st.back(); st.pop_back(); pull(last); }
            t[x].l = last;
            if (!st.empty()) t[st.back()].r = x;
            st.push_back(x);
        }
        // fix aggregates bottom-up along the stack (right spine) and everything below: do a post-order pull
        // iterative post-order
        if (st.empty()) { root = 0; return; }
        root = st[0];
        vector<int> order;
        order.reserve(s.size());
        vector<int> stk{root};
        while (!stk.empty()) {
            int x = stk.back(); stk.pop_back();
            order.push_back(x);
            if (t[x].l) stk.push_back(t[x].l);
            if (t[x].r) stk.push_back(t[x].r);
        }
        for (int i = (int)order.size() - 1; i >= 0; i--) pull(order[i]);
    }
    // value at index i (0-based), -2 if out of range
    int at(int i) const {
        if (i < 0 || i >= t[root].sz) return -2;
        int x = root;
        while (x) {
            int ls = t[t[x].l].sz;
            if (i < ls) x = t[x].l;
            else if (i == ls) return t[x].val;
            else { i -= ls + 1; x = t[x].r; }
        }
        return -2;
    }
    // sum of the first k elements
    int prefix(int k) const {
        int x = root, acc = 0;
        while (x && k > 0) {
            int ls = t[t[x].l].sz;
            if (k <= ls) x = t[x].l;
            else {
                acc += t[t[x].l].sum + t[x].val;
                k -= ls + 1;
                x = t[x].r;
            }
        }
        return acc;
    }
    // first global index j >= lo with (global inclusive prefix sum through j) <= target ; -1 if none
    int findFirst(int x, int offset, int acc, int lo, int target) const {
        if (!x) return -1;
        const Node& n = t[x];
        if (offset + n.sz <= lo) return -1;
        if (offset >= lo && acc + n.mn > target) return -1;
        int r = findFirst(n.l, offset, acc, lo, target);
        if (r != -1) return r;
        int idx = offset + t[n.l].sz;
        int accL = acc + t[n.l].sum + n.val;
        if (idx >= lo && accL <= target) return idx;
        return findFirst(n.r, idx + 1, accL, lo, target);
    }
    // index of the ')' matching the '(' at index i (s[i] must be '(')
    int match(int i) const {
        int P = prefix(i);
        return findFirst(root, 0, 0, i, P);
    }
    void insertAt(int pos, char c) {
        int a, b;
        split(root, pos, a, b);
        root = merge(merge(a, newNode(c == '(' ? 1 : -1)), b);
    }
    void eraseAt(int pos) {
        int a, b, m, c;
        split(root, pos, a, b);
        split(b, 1, m, c);
        freeList.push_back(m);
        root = merge(a, c);
    }
    string toString() const {
        string s;
        s.reserve(t[root].sz);
        vector<int> stk;
        int x = root;
        while (x || !stk.empty()) {
            while (x) { stk.push_back(x); x = t[x].l; }
            x = stk.back(); stk.pop_back();
            s.push_back(t[x].val == 1 ? '(' : ')');
            x = t[x].r;
        }
        return s;
    }
};

static bool isBalanced(const string& s) {
    long long b = 0;
    for (char c : s) {
        b += (c == '(') ? 1 : -1;
        if (b < 0) return false;
    }
    return b == 0;
}

int main(int argc, char** argv) {
    if (argc < 3) finish(0, "usage");
    FileTokens in;
    long long n;
    std::string s1, s2;
    if (!in.load(argv[1]) || !in.ll(n) || !in.word(s1) || !in.word(s2) || n < 1) finish(0, "bad input file");
    if ((long long)s1.size() != 2 * n || (long long)s2.size() != 2 * n || !isBalanced(s1) || !isBalanced(s2)) finish(0, "bad input strings");

    Out out(argv[2]);
    if (!out.f) invalid("cannot open output");
    long long Q;
    if (!out.nextInt(Q)) invalid("bad Q");
    if (Q < 0 || Q > 3 * n) invalid("Q out of [0,3n]");
    Treap T;
    T.build(s1);
    int c5 = 0, c6 = 0;
    for (long long k = 0; k < Q; k++) {
        long long op, xx;
        if (!out.nextInt(op) || !out.nextInt(xx)) invalid("missing/malformed operation");
        if (op < 1 || op > 6) invalid("operation id not in 1..6");
        int len = T.size();
        if (xx < 0 || xx > len) invalid("position out of range");
        int x = (int)xx;
        if (op == 5) {
            if (++c5 > 2) invalid("op 5 used more than twice");
            T.insertAt(x, '(');
            T.insertAt(x + 1, ')');
        } else if (op == 6) {
            if (++c6 > 2) invalid("op 6 used more than twice");
            if (T.at(x) != 1 || T.at(x + 1) != -1) invalid("op 6: no \"()\" at position");
            T.eraseAt(x);
            T.eraseAt(x);
        } else if (op == 1) {
            // p(((A)B)C)q -> p((A)B)(C)q : drop s[x], put '(' right after the ')' closing the 2nd paren
            if (T.at(x) != 1 || T.at(x + 1) != 1 || T.at(x + 2) != 1) invalid("op 1: pattern not found");
            int m2 = T.match(x + 1);
            T.eraseAt(x);
            T.insertAt(m2, '(');
        } else if (op == 2) {
            // p((A)(B)C)q -> p((A)B)(C)q
            if (T.at(x) != 1 || T.at(x + 1) != 1) invalid("op 2: pattern not found");
            int a = T.match(x + 1);
            if (T.at(a + 1) != 1) invalid("op 2: pattern not found");
            int b = a + 1;
            int c = T.match(b);
            T.eraseAt(b);
            T.insertAt(c, '(');
        } else if (op == 3) {
            // p(A)((B)C)q -> p((A)B)(C)q
            if (T.at(x) != 1) invalid("op 3: pattern not found");
            int a = T.match(x);
            if (T.at(a + 1) != 1 || T.at(a + 2) != 1) invalid("op 3: pattern not found");
            int b = T.match(a + 2);
            T.eraseAt(a + 1);
            T.eraseAt(a + 1);
            T.insertAt(b - 1, '(');
            T.insertAt(x, '(');
        } else {
            // p(A)(B)(C)q -> p((A)B)(C)q
            if (T.at(x) != 1) invalid("op 4: pattern not found");
            int a = T.match(x);
            if (T.at(a + 1) != 1) invalid("op 4: pattern not found");
            int b = T.match(a + 1);
            if (T.at(b + 1) != 1) invalid("op 4: pattern not found");
            T.eraseAt(a + 1);
            T.insertAt(x, '(');
        }
    }
    if (!out.onlyWhitespaceLeft()) invalid("trailing content after the last operation");
    if (T.toString() != s2) invalid("final sequence differs from s2");
    double P;
    if (Q == 0) P = 100.0;
    else {
        double q = (double)Q, nn = (double)n;
        double Plow = 60.0 * max(0.0, (3.0 * nn - q) / (1.1 * nn));
        if (Plow <= 60.0) P = max(0.0, Plow);
        else P = min(100.0, 60.0 + log(1.9 * nn / q));
    }
    char msg[200];
    snprintf(msg, sizeof msg, "valid Q=%lld n=%lld", Q, n);
    finish(P, msg);
}
