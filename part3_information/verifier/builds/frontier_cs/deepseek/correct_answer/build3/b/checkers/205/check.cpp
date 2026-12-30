#include <bits/stdc++.h>
using namespace std;

static void done(double p) {
    if (!isfinite(p)) p = 0;
    p = max(0.0, min(100.0, p));
    cout << "POINTS " << fixed << setprecision(12) << p << "\n";
}

struct Node {
    char c;
    int sz;
    int sum;
    int minpref;
    uint32_t pri;
    Node *l, *r;
    Node(char ch, uint32_t p) : c(ch), sz(1), sum(ch == '(' ? 1 : -1),
        minpref(ch == '(' ? 1 : -1), pri(p), l(nullptr), r(nullptr) {}
};

static uint32_t rng_state = 712367821u;
static uint32_t rng_next() {
    rng_state ^= rng_state << 13;
    rng_state ^= rng_state >> 17;
    rng_state ^= rng_state << 5;
    return rng_state;
}

static int sz(Node* t) { return t ? t->sz : 0; }
static int sumNode(Node* t) { return t ? t->sum : 0; }
static int minPref(Node* t) { return t ? t->minpref : INT_MAX / 4; }
static int valNode(Node* t) { return t->c == '(' ? 1 : -1; }

static void pull(Node* t) {
    if (!t) return;
    t->sz = 1 + sz(t->l) + sz(t->r);
    t->sum = sumNode(t->l) + valNode(t) + sumNode(t->r);
    int best = INT_MAX / 4;
    if (t->l) best = min(best, minPref(t->l));
    int cur = sumNode(t->l) + valNode(t);
    best = min(best, cur);
    if (t->r) best = min(best, cur + minPref(t->r));
    t->minpref = best;
}

static Node* mergeNode(Node* a, Node* b) {
    if (!a) return b;
    if (!b) return a;
    if (a->pri > b->pri) {
        a->r = mergeNode(a->r, b);
        pull(a);
        return a;
    } else {
        b->l = mergeNode(a, b->l);
        pull(b);
        return b;
    }
}

static pair<Node*, Node*> splitNode(Node* t, int k) {
    if (!t) return {nullptr, nullptr};
    if (sz(t->l) >= k) {
        auto pr = splitNode(t->l, k);
        t->l = pr.second;
        pull(t);
        return {pr.first, t};
    } else {
        auto pr = splitNode(t->r, k - sz(t->l) - 1);
        t->r = pr.first;
        pull(t);
        return {t, pr.second};
    }
}

static Node* mergeList(const vector<Node*>& v) {
    Node* r = nullptr;
    for (Node* x : v) r = mergeNode(r, x);
    return r;
}

static char charAt(Node* t, int idx) {
    while (t) {
        int ls = sz(t->l);
        if (idx < ls) t = t->l;
        else if (idx == ls) return t->c;
        else { idx -= ls + 1; t = t->r; }
    }
    return 0;
}

static int prefixSum(Node* t, int k) {
    int res = 0;
    while (t && k > 0) {
        int ls = sz(t->l);
        if (k <= ls) t = t->l;
        else {
            res += sumNode(t->l) + valNode(t);
            k -= ls + 1;
            t = t->r;
        }
    }
    return res;
}

static int firstLe(Node* t, int carry, int target) {
    if (!t) return -1;
    if (t->l && carry + minPref(t->l) <= target)
        return firstLe(t->l, carry, target);
    carry += sumNode(t->l);
    int cur = carry + valNode(t);
    if (cur <= target) return sz(t->l) + 1;
    carry = cur;
    if (t->r) {
        int off = firstLe(t->r, carry, target);
        if (off != -1) return sz(t->l) + 1 + off;
    }
    return -1;
}

static int findClose(Node*& root, int pos) {
    if (pos < 0 || pos >= sz(root) || charAt(root, pos) != '(') return -1;
    int before = prefixSum(root, pos);
    auto pr = splitNode(root, pos + 1);
    int off = firstLe(pr.second, before + 1, before);
    root = mergeNode(pr.first, pr.second);
    if (off < 0) return -1;
    return pos + off;
}

static Node* makeNode(char c) { return new Node(c, rng_next()); }

int main(int argc, char** argv) {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);
    if (argc < 3) { done(0); return 0; }
    ifstream in(argv[1]), out(argv[2]);
    int n;
    string s1, s2;
    if (!(in >> n >> s1 >> s2) || n < 1 || (int)s1.size() != 2 * n || (int)s2.size() != 2 * n) {
        done(0); return 0;
    }

    long long Q;
    if (!(out >> Q) || Q < 0 || Q > 3LL * n) { done(0); return 0; }
    Node* root = nullptr;
    for (char c : s1) root = mergeNode(root, makeNode(c));

    int used5 = 0, used6 = 0;
    for (long long qi = 0; qi < Q; ++qi) {
        long long op, xll;
        if (!(out >> op >> xll)) { done(0); return 0; }
        if (op < 1 || op > 6) { done(0); return 0; }
        if (xll < 0 || xll > 1000000000LL) { done(0); return 0; }
        int x = (int)xll;
        int len = sz(root);

        if (op == 5) {
            if (++used5 > 2 || x > len) { done(0); return 0; }
            auto pr = splitNode(root, x);
            root = mergeList({pr.first, makeNode('('), makeNode(')'), pr.second});
        } else if (op == 6) {
            if (++used6 > 2 || x < 0 || x + 2 > len) { done(0); return 0; }
            if (charAt(root, x) != '(' || charAt(root, x + 1) != ')') { done(0); return 0; }
            auto a = splitNode(root, x);
            auto b = splitNode(a.second, 2);
            root = mergeNode(a.first, b.second);
        } else if (op == 1) {
            if (x >= len || charAt(root, x) != '(') { done(0); return 0; }
            int y = findClose(root, x);
            if (y < 0 || x + 1 >= y || charAt(root, x + 1) != '(') { done(0); return 0; }
            int vStart = x + 1;
            int vEnd = findClose(root, vStart);
            if (vEnd < 0 || vEnd >= y) { done(0); return 0; }
            int aStart = vStart + 1;
            if (aStart >= vEnd || charAt(root, aStart) != '(') { done(0); return 0; }

            Node* cur = root;
            auto take = [&](int lenPart) -> Node* {
                auto pr = splitNode(cur, lenPart);
                cur = pr.second;
                return pr.first;
            };
            Node* P = take(x);
            Node* O1 = take(1);
            Node* V = take(vEnd - x);
            Node* C = take(y - vEnd - 1);
            Node* Y = take(1);
            root = mergeList({P, V, O1, C, Y, cur});
        } else if (op == 2) {
            if (x >= len || charAt(root, x) != '(') { done(0); return 0; }
            int y = findClose(root, x);
            if (y < 0 || x + 1 >= y || charAt(root, x + 1) != '(') { done(0); return 0; }
            int aEnd = findClose(root, x + 1);
            if (aEnd < 0 || aEnd + 1 >= y || charAt(root, aEnd + 1) != '(') { done(0); return 0; }
            int bEnd = findClose(root, aEnd + 1);
            if (bEnd < 0 || bEnd >= y) { done(0); return 0; }

            Node* cur = root;
            auto take = [&](int lenPart) -> Node* {
                auto pr = splitNode(cur, lenPart);
                cur = pr.second;
                return pr.first;
            };
            Node* P = take(x);
            Node* O1 = take(1);
            Node* P1 = take(aEnd - x);
            Node* O2 = take(1);
            Node* B = take(bEnd - aEnd - 2);
            Node* C2 = take(1);
            Node* C = take(y - bEnd - 1);
            Node* Y = take(1);
            root = mergeList({P, O1, P1, B, C2, O2, C, Y, cur});
        } else if (op == 3) {
            if (x >= len || charAt(root, x) != '(') { done(0); return 0; }
            int aEnd = findClose(root, x);
            if (aEnd < 0 || aEnd + 1 >= len || charAt(root, aEnd + 1) != '(') { done(0); return 0; }
            int y = findClose(root, aEnd + 1);
            if (y < 0 || aEnd + 2 >= y || charAt(root, aEnd + 2) != '(') { done(0); return 0; }
            int bEnd = findClose(root, aEnd + 2);
            if (bEnd < 0 || bEnd >= y) { done(0); return 0; }

            Node* cur = root;
            auto take = [&](int lenPart) -> Node* {
                auto pr = splitNode(cur, lenPart);
                cur = pr.second;
                return pr.first;
            };
            Node* P = take(x);
            Node* P1 = take(aEnd + 1 - x);
            Node* O2 = take(1);
            Node* Oinner = take(1);
            Node* B = take(bEnd - aEnd - 3);
            Node* C2 = take(1);
            Node* C = take(y - bEnd - 1);
            Node* Y2 = take(1);
            root = mergeList({P, O2, P1, B, C2, Oinner, C, Y2, cur});
        } else if (op == 4) {
            if (x >= len || charAt(root, x) != '(') { done(0); return 0; }
            int aEnd = findClose(root, x);
            if (aEnd < 0 || aEnd + 1 >= len || charAt(root, aEnd + 1) != '(') { done(0); return 0; }
            int bEnd = findClose(root, aEnd + 1);
            if (bEnd < 0 || bEnd + 1 >= len || charAt(root, bEnd + 1) != '(') { done(0); return 0; }
            int cEnd = findClose(root, bEnd + 1);
            if (cEnd < 0) { done(0); return 0; }

            Node* cur = root;
            auto take = [&](int lenPart) -> Node* {
                auto pr = splitNode(cur, lenPart);
                cur = pr.second;
                return pr.first;
            };
            Node* P = take(x);
            Node* P1 = take(aEnd + 1 - x);
            Node* O2 = take(1);
            root = mergeList({P, O2, P1, cur});
        }
    }
    string extra;
    if (out >> extra) { done(0); return 0; }

    string got;
    got.reserve(s1.size() + 4);
    function<void(Node*)> rec = [&](Node* t) {
        if (!t) return;
        rec(t->l);
        got.push_back(t->c);
        rec(t->r);
    };
    rec(root);
    if (got != s2) { done(0); return 0; }

    if (Q == 0) { done(100.0); return 0; }
    double low = 60.0 * max(0.0, (3.0 * (double)n - (double)Q) / (1.1 * (double)n));
    double p;
    if (low <= 60.0) p = max(0.0, low);
    else {
        double a = 1.9 * (double)n;
        double r = a / (double)Q;
        p = 60.0 + log(r);
    }
    done(p);
    return 0;
}
