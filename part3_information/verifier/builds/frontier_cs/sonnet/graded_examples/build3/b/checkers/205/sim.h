// Implicit treap over a +1/-1 sequence supporting: char access, matching-bracket search,
// insert, erase.  Used by the problem-205 checker (and by my own test generators).
#pragma once
#include <bits/stdc++.h>

struct BracketSeq {
    struct Node { int l = 0, r = 0, sz = 0; unsigned pri = 0; int val = 0, sum = 0, mn = 0; };
    std::vector<Node> t;     // t[0] is the null node
    std::vector<int> freeList;
    int root = 0;
    std::mt19937 rng{712367};

    BracketSeq() { t.reserve(1 << 19); t.emplace_back(); }

    int newNode(int v) {
        Node nd;
        nd.sz = 1; nd.pri = rng(); nd.val = v; nd.sum = v; nd.mn = v;
        if (!freeList.empty()) {
            int id = freeList.back(); freeList.pop_back();
            t[id] = nd;
            return id;
        }
        t.push_back(nd);
        return (int)t.size() - 1;
    }
    void pull(int x) {
        Node& n = t[x];
        const Node& L = t[n.l];
        const Node& R = t[n.r];
        n.sz = L.sz + R.sz + 1;
        n.sum = L.sum + n.val + R.sum;
        int m = n.l ? L.mn : INT_MAX;
        int mid = L.sum + n.val;
        if (mid < m) m = mid;
        if (n.r) { int c = mid + R.mn; if (c < m) m = c; }
        n.mn = m;
    }
    // split first k elements -> a, rest -> b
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

    void build(const std::string& s) {
        root = 0;
        for (char c : s) root = merge(root, newNode(c == '(' ? 1 : -1));
    }
    // 0-indexed char access; caller guarantees 0 <= i < size()
    char at(int i) const {
        int x = root;
        while (x) {
            int ls = t[t[x].l].sz;
            if (i < ls) x = t[x].l;
            else if (i == ls) return t[x].val == 1 ? '(' : ')';
            else { i -= ls + 1; x = t[x].r; }
        }
        return '?';
    }
    // sum of first k elements
    int prefix(int k) const {
        int x = root, acc = 0;
        while (x && k > 0) {
            int ls = t[t[x].l].sz;
            if (k <= ls) x = t[x].l;
            else { acc += t[t[x].l].sum + t[x].val; k -= ls + 1; x = t[x].r; }
        }
        return acc;
    }
    // smallest j >= i with prefix(j+1) <= T ; -1 if none
    int findFirst(int x, int base, int acc, int i, int T) const {
        if (!x) return -1;
        const Node& n = t[x];
        if (base + n.sz <= i) return -1;
        if (base >= i && acc + n.mn > T) return -1;
        int r = findFirst(n.l, base, acc, i, T);
        if (r >= 0) return r;
        int idx = base + t[n.l].sz;
        int acc2 = acc + t[n.l].sum + n.val;
        if (idx >= i && acc2 <= T) return idx;
        return findFirst(n.r, idx + 1, acc2, i, T);
    }
    // index of the ')' matching the '(' at i (caller guarantees at(i)=='(')
    int match(int i) const {
        int T = prefix(i);
        return findFirst(root, 0, 0, i, T);
    }
    void insertAt(int i, char c) {   // 0 <= i <= size()
        int a, b;
        split(root, i, a, b);
        root = merge(merge(a, newNode(c == '(' ? 1 : -1)), b);
    }
    void eraseAt(int i) {            // 0 <= i < size()
        int a, b, c, d;
        split(root, i, a, b);
        split(b, 1, c, d);
        freeList.push_back(c);
        root = merge(a, d);
    }
    std::string str() const {
        std::string s;
        s.reserve(size());
        std::vector<int> st;
        int x = root;
        while (x || !st.empty()) {
            while (x) { st.push_back(x); x = t[x].l; }
            x = st.back(); st.pop_back();
            s.push_back(t[x].val == 1 ? '(' : ')');
            x = t[x].r;
        }
        return s;
    }

    // Apply operation op at position p. Returns false if not applicable.
    // Ops 1-4: pattern rewrite, ops 5/6: insert/remove "()".
    bool apply(int op, long long pp) {
        int len = size();
        if (pp < 0 || pp > len) return false;
        int p = (int)pp;
        if (op == 5) { insertAt(p, ')'); insertAt(p, '('); return true; }
        if (op == 6) {
            if (p + 1 >= len) return false;
            if (at(p) != '(' || at(p + 1) != ')') return false;
            eraseAt(p); eraseAt(p);
            return true;
        }
        if (p >= len || at(p) != '(') return false;
        if (op == 1) {
            if (p + 2 >= len) return false;
            if (at(p + 1) != '(' || at(p + 2) != '(') return false;
            int b = match(p + 1);
            eraseAt(p + 2);
            insertAt(b, '(');
            return true;
        }
        if (op == 2) {
            if (p + 1 >= len || at(p + 1) != '(') return false;
            int a = match(p + 1);
            if (a + 1 >= len || at(a + 1) != '(') return false;
            int b = match(a + 1);
            eraseAt(a + 1);
            insertAt(b, '(');
            return true;
        }
        if (op == 3) {
            int a = match(p);
            if (a + 2 >= len || at(a + 1) != '(' || at(a + 2) != '(') return false;
            int c = match(a + 2);
            eraseAt(a + 1);
            eraseAt(a + 1);
            insertAt(c - 1, '(');
            insertAt(p + 1, '(');
            return true;
        }
        if (op == 4) {
            int a = match(p);
            if (a + 1 >= len || at(a + 1) != '(') return false;
            int b = match(a + 1);
            if (b + 1 >= len || at(b + 1) != '(') return false;
            eraseAt(a + 1);
            insertAt(p + 1, '(');
            return true;
        }
        return false;
    }
};
