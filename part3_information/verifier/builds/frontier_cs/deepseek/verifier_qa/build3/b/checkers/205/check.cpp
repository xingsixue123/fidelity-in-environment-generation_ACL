#include "common.hpp"

struct Node {
    char c;
    int val;
    int sz;
    int sum;
    int mn;
    uint32_t pr;
    Node *l, *r;
};

static vector<Node> pool;
static long long pool_limit = 0;
static uint64_t rng_state = 0x9e3779b97f4a7c15ULL;

static uint32_t rng32() {
    rng_state ^= rng_state << 13;
    rng_state ^= rng_state >> 7;
    rng_state ^= rng_state << 17;
    return (uint32_t)(rng_state >> 32);
}

static int sz(Node* t) { return t ? t->sz : 0; }
static int sm(Node* t) { return t ? t->sum : 0; }
static int mnp(Node* t) { return t ? t->mn : 0; }

static void pull(Node* t) {
    int ls = sm(t->l);
    int base = ls + t->val;
    int m = 0;
    if (t->l) m = min(m, t->l->mn);
    m = min(m, base);
    if (t->r) m = min(m, base + t->r->mn);
    t->sz = 1 + sz(t->l) + sz(t->r);
    t->sum = t->val + ls + sm(t->r);
    t->mn = m;
}

static Node* newNode(char c) {
    if ((long long)pool.size() >= pool_limit) return nullptr;
    pool.emplace_back();
    Node* t = &pool.back();
    t->c = c;
    t->val = (c == '(' ? 1 : -1);
    t->sz = 1;
    t->sum = t->val;
    t->mn = min(0, t->val);
    t->pr = rng32();
    t->l = t->r = nullptr;
    return t;
}

static void split(Node* t, int k, Node*& a, Node*& b) {
    if (!t) { a = b = nullptr; return; }
    if (sz(t->l) >= k) {
        Node* x;
        split(t->l, k, a, x);
        t->l = x;
        pull(t);
        b = t;
    } else {
        Node* x;
        split(t->r, k - sz(t->l) - 1, x, b);
        t->r = x;
        pull(t);
        a = t;
    }
}

static Node* merge(Node* a, Node* b) {
    if (!a) return b;
    if (!b) return a;
    if (a->pr > b->pr) {
        a->r = merge(a->r, b);
        pull(a);
        return a;
    } else {
        b->l = merge(a, b->l);
        pull(b);
        return b;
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

static bool isChar(Node* t, int idx, char c) {
    if (idx < 0 || idx >= sz(t)) return false;
    return kth(t, idx) == c;
}

// First 1-based position at which the running sum equals 0, assuming the
// tree begins with '(' and is a valid parenthesis prefix.
static int firstZero(Node* t, int cur) {
    if (!t) return -1;
    if (t->l && cur + t->l->mn <= 0) {
        int z = firstZero(t->l, cur);
        if (z != -1) return z;
    }
    int before = cur + sm(t->l);
    if (before + t->val == 0) return sz(t->l) + 1;
    int after = before + t->val;
    if (t->r) {
        int z = firstZero(t->r, after);
        if (z != -1) return sz(t->l) + 1 + z;
    }
    return -1;
}

static int matchAt(Node*& root, int off) {
    if (off < 0 || off >= sz(root)) return -1;
    Node *L, *R;
    split(root, off, L, R);
    int res = -1;
    if (R && kth(R, 0) == '(') res = firstZero(R, 0);
    root = merge(L, R);
    return res;
}

// Extract the three balanced fragments A,B,C at the given offsets/lengths.
static bool extractABC(Node* lhs, int ao, int al, int bo, int bl,
                       int co, int cl, Node*& A, Node*& B, Node*& C) {
    if (al < 0 || bl < 0 || cl < 0) return false;
    if (ao < 0 || bo < ao + al || co < bo + bl) return false;
    int gap1 = bo - (ao + al);
    int gap2 = co - (bo + bl);
    if (ao + al + gap1 + bl + gap2 + cl + 1 != sz(lhs)) return false;
    Node *pre, *rest, *g1, *g2, *suf;
    split(lhs, ao, pre, rest);
    split(rest, al, A, rest);
    split(rest, gap1, g1, rest);
    split(rest, bl, B, rest);
    split(rest, gap2, g2, rest);
    split(rest, cl, C, suf);
    if (sz(suf) != 1 || kth(suf, 0) != ')') return false;
    return true;
}

static bool applyPattern(Node*& root, int x, int op) {
    if (x < 0 || x >= sz(root)) return false;
    Node *P, *R;
    split(root, x, P, R);
    if (!R || kth(R, 0) != '(') return false;

    bool ok = true;
    int ao = 0, al = 0, bo = 0, bl = 0, co = 0, cl = 0, lhslen = 0;

    if (op == 1) {
        if (sz(R) < 3 || !isChar(R, 1, '(') || !isChar(R, 2, '(')) ok = false;
        int L1 = -1, L2 = -1, L3 = -1;
        if (ok) {
            L1 = matchAt(R, 0);
            L2 = matchAt(R, 1);
            L3 = matchAt(R, 2);
            if (L1 < 0 || L2 < 0 || L3 < 0) ok = false;
        }
        if (ok) {
            if (L3 < 2 || L2 - L3 < 2 || L1 - L2 < 2) ok = false;
            else if (lhslen = L1, !isChar(R, L3 + 1, ')') || !isChar(R, L2, ')')) ok = false;
            else {
                ao = 3; al = L3 - 2;
                bo = L3 + 2; bl = L2 - L3 - 2;
                co = L2 + 1; cl = L1 - L2 - 2;
            }
        }
    } else if (op == 2) {
        if (sz(R) < 2 || !isChar(R, 1, '(')) ok = false;
        int MA = -1, MB = -1, L1 = -1;
        if (ok) {
            MA = matchAt(R, 1);
            L1 = matchAt(R, 0);
            if (MA < 0 || L1 < 0) ok = false;
        }
        if (ok) {
            if (!isChar(R, MA + 1, '(')) ok = false;
            else {
                MB = matchAt(R, MA + 1);
                if (MB < 0) ok = false;
            }
        }
        if (ok) {
            if (MA < 2 || MB < 2 || L1 - MA - MB < 2) ok = false;
            else if (!isChar(R, MA, ')') || !isChar(R, MA + MB, ')')) ok = false;
            else {
                lhslen = L1;
                ao = 2; al = MA - 2;
                bo = MA + 2; bl = MB - 2;
                co = MA + MB + 1; cl = L1 - MA - MB - 2;
            }
        }
    } else if (op == 3) {
        int LA = -1, MOuter = -1, MB = -1;
        if (sz(R) >= 2) {
            LA = matchAt(R, 0);
            if (LA < 0 || !isChar(R, LA, '(') || !isChar(R, LA + 1, '(')) ok = false;
            else {
                MOuter = matchAt(R, LA);
                MB = matchAt(R, LA + 1);
                if (MOuter < 0 || MB < 0) ok = false;
            }
        } else ok = false;
        if (ok) {
            if (LA < 2 || MB < 2 || MOuter - MB < 2) ok = false;
            else if (!isChar(R, LA - 1, ')') || !isChar(R, LA + MB, ')')) ok = false;
            else if (LA + MOuter > sz(R)) ok = false;
            else {
                lhslen = LA + MOuter;
                ao = 1; al = LA - 2;
                bo = LA + 2; bl = MB - 2;
                co = LA + MB + 1; cl = MOuter - MB - 2;
            }
        }
    } else if (op == 4) {
        int LA = matchAt(R, 0);
        int LB = -1, LC = -1;
        if (LA < 0 || !isChar(R, LA, '(')) ok = false;
        if (ok) {
            LB = matchAt(R, LA);
            if (LB < 0 || !isChar(R, LA + LB, '(')) ok = false;
        }
        if (ok) {
            LC = matchAt(R, LA + LB);
            if (LC < 0) ok = false;
        }
        if (ok) {
            if (LA < 2 || LB < 2 || LC < 2) ok = false;
            else if (LA + LB + LC > sz(R)) ok = false;
            else if (!isChar(R, LA - 1, ')') || !isChar(R, LA + LB - 1, ')') ||
                     !isChar(R, LA + LB + LC - 1, ')')) ok = false;
            else {
                lhslen = LA + LB + LC;
                ao = 1; al = LA - 2;
                bo = LA + 1; bl = LB - 2;
                co = LA + LB + 1; cl = LC - 2;
            }
        }
    } else {
        ok = false;
    }

    if (!ok || lhslen < 1 || lhslen > sz(R)) return false;

    Node *LHS, *Tail;
    split(R, lhslen, LHS, Tail);
    Node *A, *B, *C;
    if (!extractABC(LHS, ao, al, bo, bl, co, cl, A, B, C)) return false;

    Node* rhs = nullptr;
    rhs = merge(rhs, newNode('('));
    rhs = merge(rhs, newNode('('));
    rhs = merge(rhs, A);
    rhs = merge(rhs, newNode(')'));
    rhs = merge(rhs, B);
    rhs = merge(rhs, newNode(')'));
    rhs = merge(rhs, newNode('('));
    rhs = merge(rhs, C);
    rhs = merge(rhs, newNode(')'));
    if (!rhs) return false;
    root = merge(P, merge(rhs, Tail));
    return true;
}

int main(int argc, char** argv) {
    if (argc < 3) { print_points(0); return 0; }
    long long n = 0;
    string s1, s2;
    {
        ifstream in(argv[1]);
        if (!(in >> n >> s1 >> s2)) { print_points(0); return 0; }
    }
    if (n < 1 || s1.size() != (size_t)(2 * n) || s2.size() != (size_t)(2 * n)) {
        print_points(0); return 0;
    }

    string data;
    if (!read_whole_file(argv[2], data)) { print_points(0); return 0; }
    Tokenizer tok(data);
    string t;
    if (!tok.next(t)) { print_points(0); return 0; }
    long long Q;
    if (!parse_int_plain(t, Q) || Q < 0 || Q > 3 * n) { print_points(0); return 0; }

    pool_limit = 20LL * n + 64;
    pool.clear();
    pool.reserve((size_t)pool_limit);
    Node* root = nullptr;
    for (char c : s1) {
        Node* nd = newNode(c);
        if (!nd) { print_points(0); return 0; }
        root = merge(root, nd);
    }

    int used5 = 0, used6 = 0;
    for (long long qi = 0; qi < Q; ++qi) {
        string a, b;
        if (!tok.next(a) || !tok.next(b)) { print_points(0); return 0; }
        long long op, x;
        if (!parse_int_plain(a, op) || !parse_int_plain(b, x)) { print_points(0); return 0; }
        if (op < 1 || op > 6 || x < 0) { print_points(0); return 0; }
        if (op == 1 || op == 2 || op == 3 || op == 4) {
            if (x >= sz(root)) { print_points(0); return 0; }
            if (!applyPattern(root, (int)x, (int)op)) { print_points(0); return 0; }
        } else if (op == 5) {
            if (++used5 > 2 || x < 0 || x > sz(root)) { print_points(0); return 0; }
            Node *P, *R;
            split(root, (int)x, P, R);
            Node* ins = nullptr;
            ins = merge(ins, newNode('('));
            ins = merge(ins, newNode(')'));
            if (!ins) { print_points(0); return 0; }
            root = merge(P, merge(ins, R));
        } else {
            if (++used6 > 2) { print_points(0); return 0; }
            if (x + 1 >= sz(root)) { print_points(0); return 0; }
            if (kth(root, (int)x) != '(' || kth(root, (int)x + 1) != ')') {
                print_points(0); return 0;
            }
            Node *P, *R, *pair, *R2;
            split(root, (int)x, P, R);
            split(R, 2, pair, R2);
            root = merge(P, R2);
        }
    }
    string extra;
    if (tok.next(extra)) { print_points(0); return 0; }

    string got;
    got.reserve(s2.size());
    {
        vector<Node*> st;
        Node* cur = root;
        while (cur || !st.empty()) {
            while (cur) { st.push_back(cur); cur = cur->l; }
            cur = st.back(); st.pop_back();
            got.push_back(cur->c);
            cur = cur->r;
        }
    }
    if (got != s2) { print_points(0); return 0; }

    long double Qd = (long double)Q;
    long double Nd = (long double)n;
    long double P;
    if (Q == 0) P = 100.0L;
    else {
        long double low = 60.0L * max(0.0L, (3.0L * Nd - Qd) / (1.1L * Nd));
        if (low <= 60.0L) P = low;
        else P = min(100.0L, 60.0L + logl(1.9L * Nd / Qd));
    }
    print_points((double)P);
    return 0;
}
