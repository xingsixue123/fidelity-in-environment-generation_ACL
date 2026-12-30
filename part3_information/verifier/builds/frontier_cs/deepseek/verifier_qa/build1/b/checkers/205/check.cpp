#include <bits/stdc++.h>
using namespace std;
using ll = long long;
using ld = long double;

static bool parseInt(const string &s, ll &v) {
    if (s.empty()) return false;
    size_t i = 0; bool neg = false;
    if (s[0] == '-') { neg = true; i = 1; if (i == s.size()) return false; }
    else if (s[0] == '+') return false;
    if (s[i] == '0' && i + 1 != s.size()) return false;
    __int128 x = 0;
    for (; i < s.size(); ++i) {
        if (s[i] < '0' || s[i] > '9') return false;
        x = x * 10 + (s[i] - '0');
        if (x > (__int128)4e18) return false;
    }
    if (neg) { if (x == 0) return false; x = -x; }
    v = (ll)x; return true;
}


struct SafeReader {
    istream &in;
    explicit SafeReader(istream &i) : in(i) {}
    bool next(string &s) {
        s.clear();
        int c;
        while ((c = in.get()) != EOF && isspace((unsigned char)c)) {}
        if (c == EOF) return false;
        size_t cnt = 0;
        do {
            if (s.size() < 10000) s.push_back((char)c);
            ++cnt;
            c = in.get();
        } while (c != EOF && !isspace((unsigned char)c));
        if (cnt > 10000) s = "+";
        return true;
    }
};

static void zero() { cout << "POINTS 0\n"; }

struct Node {
    char c;
    int l, r, sz, sum, minpref;
    uint32_t pri;
};
static vector<Node> tr(1);
static uint32_t rngState = 2463534242u;
static inline uint32_t rnd() {
    rngState ^= rngState << 13;
    rngState ^= rngState >> 17;
    rngState ^= rngState << 5;
    return rngState;
}
static inline int sz(int x) { return x ? tr[x].sz : 0; }
static inline int sm(int x) { return x ? tr[x].sum : 0; }
static const int INF = 1000000007;

static int newNode(char c) {
    Node nd;
    nd.c = c; nd.l = nd.r = 0; nd.sz = 1;
    nd.sum = (c == '(' ? 1 : -1);
    nd.minpref = nd.sum;
    nd.pri = rnd();
    tr.push_back(nd);
    return (int)tr.size() - 1;
}
static void pull(int x) {
    if (!x) return;
    int l = tr[x].l, r = tr[x].r;
    tr[x].sz = 1 + sz(l) + sz(r);
    int v = (tr[x].c == '(' ? 1 : -1);
    tr[x].sum = sm(l) + v + sm(r);
    int best = INF;
    if (l) best = min(best, tr[l].minpref);
    int acc = sm(l) + v;
    best = min(best, acc);
    if (r) best = min(best, acc + tr[r].minpref);
    tr[x].minpref = best;
}
static void split(int t, int k, int &a, int &b) {
    if (!t) { a = b = 0; return; }
    if (sz(tr[t].l) >= k) {
        split(tr[t].l, k, a, tr[t].l);
        b = t;
        pull(b);
    } else {
        split(tr[t].r, k - sz(tr[t].l) - 1, tr[t].r, b);
        a = t;
        pull(a);
    }
}
static int merge(int a, int b) {
    if (!a || !b) return a ? a : b;
    if (tr[a].pri > tr[b].pri) {
        tr[a].r = merge(tr[a].r, b);
        pull(a);
        return a;
    } else {
        tr[b].l = merge(a, tr[b].l);
        pull(b);
        return b;
    }
}
static char getChar(int t, int pos) {
    while (t) {
        int ls = sz(tr[t].l);
        if (pos < ls) t = tr[t].l;
        else if (pos == ls) return tr[t].c;
        else { pos -= ls + 1; t = tr[t].r; }
    }
    return '?';
}
static bool firstHit(int t, int &acc, int target, int &consumed, int base) {
    if (!t) return false;
    if (tr[t].l) {
        if (acc + tr[tr[t].l].minpref <= target) {
            if (firstHit(tr[t].l, acc, target, consumed, base)) return true;
        } else {
            acc += sm(tr[t].l);
        }
    }
    acc += (tr[t].c == '(' ? 1 : -1);
    if (acc == target) {
        consumed = base + sz(tr[t].l) + 1;
        return true;
    }
    if (tr[t].r) {
        if (acc + tr[tr[t].r].minpref <= target) {
            if (firstHit(tr[t].r, acc, target, consumed, base + sz(tr[t].l) + 1)) return true;
        } else {
            acc += sm(tr[t].r);
        }
    }
    return false;
}
// index of ')' matching '(' at pos, or -1
static int matchClose(int &root, int pos) {
    int a, b;
    split(root, pos + 1, a, b);
    int acc = 0, consumed = -1;
    bool ok = firstHit(b, acc, -1, consumed, 0);
    root = merge(a, b);
    if (!ok) return -1;
    return pos + consumed;
}

struct Piece { bool lit; int l, r; char c; };

static int rearrange(int root, const vector<Piece> &pieces, int len) {
    vector<int> bounds;
    bounds.push_back(0); bounds.push_back(len);
    for (auto &p : pieces) if (!p.lit) { bounds.push_back(p.l); bounds.push_back(p.r); }
    sort(bounds.begin(), bounds.end());
    bounds.erase(unique(bounds.begin(), bounds.end()), bounds.end());
    int nb = (int)bounds.size() - 1;
    vector<int> seg(nb, 0);
    int rem = root;
    for (int i = 0; i < nb; ++i) {
        int delta = bounds[i + 1] - bounds[i];
        int a = 0, b = 0;
        split(rem, delta, a, b);
        seg[i] = a;
        rem = b;
    }
    int res = 0;
    for (auto &p : pieces) {
        if (p.lit) {
            res = merge(res, newNode(p.c));
        } else {
            int ia = lower_bound(bounds.begin(), bounds.end(), p.l) - bounds.begin();
            int ib = lower_bound(bounds.begin(), bounds.end(), p.r) - bounds.begin();
            for (int i = ia; i < ib; ++i) res = merge(res, seg[i]);
        }
    }
    return res;
}

int main(int argc, char **argv) {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);
    if (argc < 3) { zero(); return 0; }
    ifstream fin(argv[1]); ifstream fout(argv[2]);
    if (!fin || !fout) { zero(); return 0; }
    {
        fout.seekg(0, ios::end);
        streamoff osz = fout.tellg();
        fout.seekg(0, ios::beg);
        if (osz > (streamoff)(64LL << 20)) { zero(); return 0; }
    }
    SafeReader OUT(fout);
    auto nextTok = [&](string &s) -> bool { return OUT.next(s); };
    rngState = (uint32_t)(chrono::steady_clock::now().time_since_epoch().count())
             ^ (uint32_t)(uintptr_t)&rngState ^ 0x9e3779b9u;

    string tok; ll n;
    if (!(fin >> tok) || !parseInt(tok, n)) { zero(); return 0; }
    if (n < 1 || n > 100000) { zero(); return 0; }
    string s1, s2;
    if (!(fin >> s1) || !(fin >> s2)) { zero(); return 0; }
    if ((ll)s1.size() != 2 * n || (ll)s2.size() != 2 * n) { zero(); return 0; }

    int root = 0;
    for (char c : s1) root = merge(root, newNode(c));
    int len = 2 * (int)n;

    ll Q;
    if (!(nextTok(tok)) || !parseInt(tok, Q)) { zero(); return 0; }
    if (Q < 0 || Q > 3 * n) { zero(); return 0; }

    int used5 = 0, used6 = 0;
    bool bad = false;
    for (ll qi = 0; qi < Q; ++qi) {
        ll op, x;
        if (!(nextTok(tok)) || !parseInt(tok, op)) { zero(); return 0; }
        if (!(nextTok(tok)) || !parseInt(tok, x)) { zero(); return 0; }
        if (op < 1 || op > 6) { zero(); return 0; }
        if (op == 5) {
            if (++used5 > 2 || x < 0 || x > len) { zero(); return 0; }
            int a, b;
            split(root, (int)x, a, b);
            root = merge(merge(merge(a, newNode('(')), newNode(')')), b);
            len += 2;
        } else if (op == 6) {
            if (++used6 > 2 || x < 0 || x + 1 >= len) { zero(); return 0; }
            if (getChar(root, (int)x) != '(' || getChar(root, (int)x + 1) != ')') { zero(); return 0; }
            int a, b, c;
            split(root, (int)x, a, b);
            split(b, 2, c, b);
            root = merge(a, b);
            len -= 2;
        } else {
            if (x < 0 || x >= len) { zero(); return 0; }
            vector<Piece> pieces;
            if (op == 1) {
                if (x + 2 >= len) { zero(); return 0; }
                if (getChar(root, (int)x) != '(' || getChar(root, (int)x + 1) != '(' || getChar(root, (int)x + 2) != '(') { zero(); return 0; }
                int j2 = matchClose(root, (int)x + 2);
                int j1 = matchClose(root, (int)x + 1);
                int j0 = matchClose(root, (int)x);
                if (j2 < 0 || j1 < 0 || j0 < 0 || !(j2 < j1 && j1 < j0)) { zero(); return 0; }
                pieces.push_back({false, 0, (int)x, 0});
                pieces.push_back({false, (int)x, (int)x + 2, 0});
                pieces.push_back({false, (int)x + 3, j1 + 1, 0});
                pieces.push_back({true, 0, 0, '('});
                pieces.push_back({false, j1 + 1, j0 + 1, 0});
                pieces.push_back({false, j0 + 1, len, 0});
            } else if (op == 2) {
                if (x + 1 >= len) { zero(); return 0; }
                if (getChar(root, (int)x) != '(' || getChar(root, (int)x + 1) != '(') { zero(); return 0; }
                int j1 = matchClose(root, (int)x + 1);
                if (j1 < 0 || j1 + 1 >= len) { zero(); return 0; }
                if (getChar(root, j1 + 1) != '(') { zero(); return 0; }
                int j2 = matchClose(root, j1 + 1);
                int j0 = matchClose(root, (int)x);
                if (j2 < 0 || j0 < 0 || !(j2 < j0)) { zero(); return 0; }
                pieces.push_back({false, 0, j1 + 1, 0});
                pieces.push_back({false, j1 + 2, j2 + 1, 0});
                pieces.push_back({true, 0, 0, '('});
                pieces.push_back({false, j2 + 1, j0 + 1, 0});
                pieces.push_back({false, j0 + 1, len, 0});
            } else if (op == 3) {
                if (getChar(root, (int)x) != '(') { zero(); return 0; }
                int j0 = matchClose(root, (int)x);
                if (j0 < 0 || j0 + 2 >= len) { zero(); return 0; }
                if (getChar(root, j0 + 1) != '(' || getChar(root, j0 + 2) != '(') { zero(); return 0; }
                int j2 = matchClose(root, j0 + 2);
                int j1 = matchClose(root, j0 + 1);
                if (j2 < 0 || j1 < 0 || !(j2 < j1)) { zero(); return 0; }
                pieces.push_back({false, 0, (int)x, 0});
                pieces.push_back({false, j0 + 1, j0 + 2, 0});
                pieces.push_back({false, (int)x, j0 + 1, 0});
                pieces.push_back({false, j0 + 3, j2, 0});
                pieces.push_back({false, j2, j2 + 1, 0});
                pieces.push_back({false, j0 + 2, j0 + 3, 0});
                pieces.push_back({false, j2 + 1, j1, 0});
                pieces.push_back({false, j1, j1 + 1, 0});
                pieces.push_back({false, j1 + 1, len, 0});
            } else { // op 4
                if (getChar(root, (int)x) != '(') { zero(); return 0; }
                int j0 = matchClose(root, (int)x);
                if (j0 < 0 || j0 + 1 >= len) { zero(); return 0; }
                if (getChar(root, j0 + 1) != '(') { zero(); return 0; }
                int j1 = matchClose(root, j0 + 1);
                if (j1 < 0 || j1 + 1 >= len) { zero(); return 0; }
                if (getChar(root, j1 + 1) != '(') { zero(); return 0; }
                int j2 = matchClose(root, j1 + 1);
                if (j2 < 0) { zero(); return 0; }
                pieces.push_back({false, 0, (int)x, 0});
                pieces.push_back({false, j0 + 1, j0 + 2, 0});
                pieces.push_back({false, (int)x, j0 + 1, 0});
                pieces.push_back({false, j0 + 2, j1 + 1, 0});
                pieces.push_back({false, j1 + 1, j2 + 1, 0});
                pieces.push_back({false, j2 + 1, len, 0});
            }
            root = rearrange(root, pieces, len);
        }
    }
    if (bad) { zero(); return 0; }
    // trailing output must be absent
    if (nextTok(tok)) { zero(); return 0; }

    string cur;
    cur.reserve(len);
    {
        // in-order traversal
        vector<int> st;
        int t = root;
        while (t || !st.empty()) {
            while (t) { st.push_back(t); t = tr[t].l; }
            t = st.back(); st.pop_back();
            cur.push_back(tr[t].c);
            t = tr[t].r;
        }
    }
    if (cur != s2) { zero(); return 0; }

    long double P;
    if (Q == 0) P = 100.0L;
    else {
        long double low = 60.0L * max((long double)0.0L, ((long double)3 * n - (long double)Q) / (1.1L * (long double)n));
        if (low <= 60.0L) P = low;
        else P = min((long double)100.0L, 60.0L + logl(1.9L * (long double)n / (long double)Q));
    }
    if (P < 0) P = 0;
    if (P > 100) P = 100;
    if (!isfinite((double)P)) P = 0;
    cout.setf(ios::fixed); cout << setprecision(12) << "POINTS " << (double)P << "\n";
    return 0;
}
