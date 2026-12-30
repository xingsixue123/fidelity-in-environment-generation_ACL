#include <bits/stdc++.h>
using namespace std;

struct Node {
    char c;
    int val, pri, sz, sum, mn, mx;
    Node *l, *r;
    Node(char ch, int p) : c(ch), val(ch == '(' ? 1 : -1), pri(p), sz(1),
                           sum(val), mn(min(0, val)), mx(max(0, val)), l(nullptr), r(nullptr) {}
};

static int sz(Node* t) { return t ? t->sz : 0; }
static int sum(Node* t) { return t ? t->sum : 0; }
static void upd(Node* t) {
    if (!t) return;
    t->sz = 1 + sz(t->l) + sz(t->r);
    t->sum = t->val + sum(t->l) + sum(t->r);
    int base = sum(t->l);
    int mn = 0, mx = 0;
    mn = min(mn, t->l ? t->l->mn : 0);
    mx = max(mx, t->l ? t->l->mx : 0);
    mn = min(mn, base + t->val);
    mx = max(mx, base + t->val);
    if (t->r) {
        mn = min(mn, base + t->val + t->r->mn);
        mx = max(mx, base + t->val + t->r->mx);
    }
    t->mn = mn; t->mx = mx;
}

static Node* merge(Node* a, Node* b) {
    if (!a) return b;
    if (!b) return a;
    if (a->pri > b->pri) {
        a->r = merge(a->r, b);
        upd(a); return a;
    } else {
        b->l = merge(a, b->l);
        upd(b); return b;
    }
}

static void split(Node* t, int k, Node*& a, Node*& b) {
    if (!t) { a = b = nullptr; return; }
    if (sz(t->l) >= k) {
        split(t->l, k, a, t->l);
        b = t; upd(b);
    } else {
        split(t->r, k - sz(t->l) - 1, t->r, b);
        a = t; upd(a);
    }
}

static char kth(Node* t, int k) {
    while (t) {
        int ls = sz(t->l);
        if (k < ls) t = t->l;
        else if (k == ls) return t->c;
        else { k -= ls + 1; t = t->r; }
    }
    return 0;
}

static int prefixSum(Node* t, int k) {
    int res = 0;
    while (t) {
        int ls = sz(t->l);
        if (k <= ls) t = t->l;
        else {
            res += sum(t->l) + t->val;
            k -= ls + 1;
            if (k == 0) break;
            t = t->r;
        }
    }
    return res;
}

static int findFirstPrefix(Node* t, int& acc, int need) {
    if (!t) return -1;
    int start = acc;
    if (need < start + t->mn || need > start + t->mx) return -1;
    if (start == need) return 0;
    int ls = sz(t->l);
    if (t->l) {
        int r = findFirstPrefix(t->l, acc, need);
        if (r >= 0) return r;
    }
    acc = start + sum(t->l) + t->val;
    if (acc == need) return ls + 1;
    if (t->r) {
        int r = findFirstPrefix(t->r, acc, need);
        if (r >= 0) return ls + 1 + r;
    }
    acc = start + t->sum;
    return -1;
}

static int matchClose(Node*& root, int x) {
    int bal = prefixSum(root, x);
    int start = x + 2;
    if (start > root->sz) return -1;
    Node *A, *B;
    split(root, start, A, B);
    int acc = 0;
    int need = bal - sum(A);
    int off = (need == 0 ? 0 : findFirstPrefix(B, acc, need));
    root = merge(A, B);
    if (off < 0) return -1;
    return start + off - 1;
}

int main(int argc, char** argv) {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);
    if (argc < 3) { cout << "POINTS 0\n"; return 0; }
    try {
        error_code ec; auto szf = filesystem::file_size(argv[2], ec);
        if (!ec && szf > 64ull * 1024 * 1024) { cout << "POINTS 0\n"; return 0; }
    } catch (...) {}

    ifstream in(argv[1]);
    int n;
    string s1, s2;
    if (!(in >> n >> s1 >> s2)) { cout << "POINTS 0\n"; return 0; }
    if (n < 1 || (int)s1.size() != 2 * n || (int)s2.size() != 2 * n) {
        cout << "POINTS 0\n"; return 0;
    }
    uint32_t seed = 712367821u;
    auto rnd = [&]() { seed ^= seed << 13; seed ^= seed >> 17; seed ^= seed << 5; return seed; };
    Node* root = nullptr;
    for (char c : s1) root = merge(root, new Node(c, (int)rnd()));
    int len = (int)s1.size();

    ifstream out(argv[2]);
    long long Q;
    if (!(out >> Q) || Q < 0 || Q > 3LL * n) { cout << "POINTS 0\n"; return 0; }
    int used5 = 0, used6 = 0;
    for (long long qi = 0; qi < Q; ++qi) {
        int op; long long xll;
        if (!(out >> op >> xll) || xll < 0 || xll > INT_MAX) { cout << "POINTS 0\n"; return 0; }
        int x = (int)xll;
        if (op >= 1 && op <= 4) {
            if (x < 0 || x >= len || kth(root, x) != '(') { cout << "POINTS 0\n"; return 0; }
        }
        if (op == 1) {
            if (x + 2 >= len || kth(root, x + 1) != '(' || kth(root, x + 2) != '(') {
                cout << "POINTS 0\n"; return 0;
            }
            int topclose = matchClose(root, x);
            int mclose = matchClose(root, x + 1);
            if (topclose < 0 || mclose < 0 || mclose >= topclose) { cout << "POINTS 0\n"; return 0; }
            Node *A,*X,*M,*C,*Y,*R;
            split(root, x, A, root);
            split(root, 1, X, root);
            split(root, mclose - x, M, root);
            split(root, topclose - mclose - 1, C, root);
            split(root, 1, Y, R);
            root = merge(merge(merge(merge(merge(A, M), X), C), Y), R);
        } else if (op == 2) {
            if (x + 1 >= len || kth(root, x + 1) != '(') { cout << "POINTS 0\n"; return 0; }
            int topclose = matchClose(root, x);
            int aclose = matchClose(root, x + 1);
            if (topclose < 0 || aclose < 0 || aclose >= topclose) { cout << "POINTS 0\n"; return 0; }
            int bopen = aclose + 1;
            if (bopen >= topclose || kth(root, bopen) != '(') { cout << "POINTS 0\n"; return 0; }
            int bclose = matchClose(root, bopen);
            if (bclose < 0 || bclose >= topclose) { cout << "POINTS 0\n"; return 0; }
            Node *A,*X,*GA,*BO,*B,*BC,*C,*Y,*R;
            split(root, x, A, root);
            split(root, 1, X, root);
            split(root, aclose - x, GA, root);
            split(root, 1, BO, root);
            split(root, bclose - bopen - 1, B, root);
            split(root, 1, BC, root);
            split(root, topclose - bclose - 1, C, root);
            split(root, 1, Y, R);
            root = merge(merge(merge(merge(merge(merge(merge(merge(A, X), GA), B), BC), BO), C), Y), R);
        } else if (op == 3) {
            int aclose = matchClose(root, x);
            if (aclose < 0) { cout << "POINTS 0\n"; return 0; }
            int y = aclose + 1;
            if (y + 1 >= len || kth(root, y) != '(' || kth(root, y + 1) != '(') {
                cout << "POINTS 0\n"; return 0;
            }
            int Yclose = matchClose(root, y);
            int inner = matchClose(root, y + 1);
            if (Yclose < 0 || inner < 0 || inner >= Yclose) { cout << "POINTS 0\n"; return 0; }
            Node *Pre,*GA,*Y,*Y1,*B,*IC,*C,*YC,*R;
            split(root, x, Pre, root);
            split(root, aclose - x + 1, GA, root);
            split(root, 1, Y, root);
            split(root, 1, Y1, root);
            split(root, inner - y - 2, B, root);
            split(root, 1, IC, root);
            split(root, Yclose - inner - 1, C, root);
            split(root, 1, YC, R);
            root = merge(merge(merge(merge(merge(merge(merge(merge(Pre, Y), GA), B), IC), Y1), C), YC), R);
        } else if (op == 4) {
            int aclose = matchClose(root, x);
            if (aclose < 0) { cout << "POINTS 0\n"; return 0; }
            int bopen = aclose + 1;
            if (bopen >= len || kth(root, bopen) != '(') { cout << "POINTS 0\n"; return 0; }
            int bclose = matchClose(root, bopen);
            if (bclose < 0) { cout << "POINTS 0\n"; return 0; }
            int cstart = bclose + 1;
            if (cstart >= len || kth(root, cstart) != '(') { cout << "POINTS 0\n"; return 0; }
            int cclose = matchClose(root, cstart);
            if (cclose < 0 || cclose >= len) { cout << "POINTS 0\n"; return 0; }
            Node *Pre,*GA,*BO,*B,*BC,*GC,*R;
            split(root, x, Pre, root);
            split(root, aclose - x + 1, GA, root);
            split(root, 1, BO, root);
            split(root, bclose - bopen - 1, B, root);
            split(root, 1, BC, root);
            split(root, cclose - cstart + 1, GC, R);
            root = merge(merge(merge(merge(merge(merge(Pre, BO), GA), B), BC), GC), R);
        } else if (op == 5) {
            if (x > len || ++used5 > 2) { cout << "POINTS 0\n"; return 0; }
            Node *A,*B;
            split(root, x, A, B);
            root = merge(merge(merge(A, new Node('(', (int)rnd())), new Node(')', (int)rnd())), B);
            len += 2;
        } else if (op == 6) {
            if (x + 1 >= len || kth(root, x) != '(' || kth(root, x + 1) != ')' || ++used6 > 2) {
                cout << "POINTS 0\n"; return 0;
            }
            Node *A,*P,*B;
            split(root, x, A, root);
            split(root, 2, P, B);
            root = merge(A, B);
            len -= 2;
        } else {
            cout << "POINTS 0\n"; return 0;
        }
    }
    string extra;
    if (out >> extra) { cout << "POINTS 0\n"; return 0; }
    if (len != (int)s2.size()) { cout << "POINTS 0\n"; return 0; }
    string got;
    got.reserve(len);
    function<void(Node*)> dfs = [&](Node* t) {
        if (!t) return;
        dfs(t->l); got.push_back(t->c); dfs(t->r);
    };
    dfs(root);
    if (got != s2) { cout << "POINTS 0\n"; return 0; }

    long double P;
    if (Q == 0) P = 100.0L;
    else {
        long double low = 60.0L * max((long double)0.0,
                            ((long double)3.0 * n - (long double)Q) / (1.1L * (long double)n));
        if (low <= 60.0L) P = low;
        else {
            long double r = (1.9L * (long double)n) / (long double)Q;
            P = min((long double)100.0, 60.0L + logl(r));
        }
    }
    P = max((long double)0.0, min((long double)100.0, P));
    cout.setf(ios::fixed); cout << setprecision(10) << "POINTS " << (double)P << "\n";
    return 0;
}
