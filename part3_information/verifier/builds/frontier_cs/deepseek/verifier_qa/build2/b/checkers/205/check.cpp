#include <bits/stdc++.h>
using namespace std;

static const long long MAX_BYTES = 64LL * 1024 * 1024;
static const int INF = 1000000000;

struct Node {
    int l = 0, r = 0, sz = 0, sum = 0, mn = INF;
    unsigned pri = 0;
    char c = 0;
};

static vector<Node> tr;
static unsigned rngState = 2463534242u;

static unsigned nextRand() {
    unsigned x = rngState;
    x ^= x << 13; x ^= x >> 17; x ^= x << 5;
    rngState = x;
    return x;
}

static inline int valOf(int t) { return tr[t].c == '(' ? 1 : -1; }

static void pull(int t) {
    if (!t) return;
    int L = tr[t].l, R = tr[t].r;
    int v = valOf(t);
    tr[t].sz = 1 + tr[L].sz + tr[R].sz;
    tr[t].sum = tr[L].sum + v + tr[R].sum;
    int best = INF;
    if (L) best = min(best, tr[L].mn);
    best = min(best, tr[L].sum + v);
    if (R) best = min(best, tr[L].sum + v + tr[R].mn);
    tr[t].mn = best;
}

static int newNode(char c) {
    tr.push_back(Node());
    int t = (int)tr.size() - 1;
    tr[t].l = tr[t].r = 0;
    tr[t].sz = 1;
    tr[t].sum = (c == '(' ? 1 : -1);
    tr[t].mn = tr[t].sum;
    tr[t].pri = nextRand();
    tr[t].c = c;
    return t;
}

static int mergeTreap(int a, int b) {
    if (!a) return b;
    if (!b) return a;
    if (tr[a].pri < tr[b].pri) {
        tr[a].r = mergeTreap(tr[a].r, b);
        pull(a);
        return a;
    } else {
        tr[b].l = mergeTreap(a, tr[b].l);
        pull(b);
        return b;
    }
}

static void splitTreap(int t, int k, int& a, int& b) {
    // first k nodes -> a
    if (!t) { a = b = 0; return; }
    int L = tr[t].l;
    int lsz = tr[L].sz;
    if (k <= lsz) {
        int x, y;
        splitTreap(L, k, x, y);
        tr[t].l = y;
        pull(t);
        a = x; b = t;
    } else {
        int x, y;
        splitTreap(tr[t].r, k - lsz - 1, x, y);
        tr[t].r = x;
        pull(t);
        a = t; b = y;
    }
}

static char kthChar(int t, int k) {
    while (t) {
        int lsz = tr[tr[t].l].sz;
        if (k < lsz) t = tr[t].l;
        else if (k == lsz) return tr[t].c;
        else { k -= lsz + 1; t = tr[t].r; }
    }
    return 0;
}

// Returns the first 0-based index p in subtree t such that
// cur + (sum of first p+1 characters) <= target, or -1.
static int findFirstLE(int t, long long cur, long long target) {
    if (!t) return -1;
    int L = tr[t].l;
    if (L && cur + (long long)tr[L].mn <= target)
        return findFirstLE(L, cur, target);
    long long after = cur + tr[L].sum;
    long long afterChar = after + valOf(t);
    if (afterChar <= target) return tr[L].sz;
    if (tr[t].r) {
        int rr = findFirstLE(tr[t].r, afterChar, target);
        if (rr >= 0) return tr[L].sz + 1 + rr;
    }
    return -1;
}

static int root = 0;

// For a '(' at position pos, return the index of its matching ')', or -1.
static int matchClose(int pos) {
    int a, b;
    splitTreap(root, pos + 1, a, b);
    int idx = findFirstLE(b, 0, -1);
    root = mergeTreap(a, b);
    if (idx < 0) return -1;
    return pos + 1 + idx;
}

static vector<int> splitCuts(int t, const vector<int>& cuts) {
    // cuts[0] is always 0.  Return the pieces so that parts[i] is the
    // character range [cuts[i], cuts[i+1]).
    vector<int> parts;
    int rest = t;
    int prev = 0;
    for (size_t i = 1; i < cuts.size(); ++i) {
        int c = cuts[i];
        if (c < prev) c = prev;
        int x, y;
        splitTreap(rest, c - prev, x, y);
        parts.push_back(x);
        rest = y;
        prev = c;
    }
    parts.push_back(rest);
    return parts;
}

static int buildABC(int A, int B, int C) {
    int r = 0;
    r = mergeTreap(r, newNode('('));
    r = mergeTreap(r, newNode('('));
    r = mergeTreap(r, A);
    r = mergeTreap(r, newNode(')'));
    r = mergeTreap(r, B);
    r = mergeTreap(r, newNode(')'));
    r = mergeTreap(r, newNode('('));
    r = mergeTreap(r, C);
    r = mergeTreap(r, newNode(')'));
    return r;
}

static void doReplace(int x, int e, const vector<int>& absCuts, int ia, int ib, int ic) {
    int pre, tmp, region, post;
    splitTreap(root, x, pre, tmp);
    splitTreap(tmp, e + 1 - x, region, post);
    vector<int> cuts;
    cuts.reserve(absCuts.size());
    for (int a : absCuts) cuts.push_back(a - x);
    vector<int> parts = splitCuts(region, cuts);
    int A = (ia < (int)parts.size()) ? parts[ia] : 0;
    int B = (ib < (int)parts.size()) ? parts[ib] : 0;
    int C = (ic < (int)parts.size()) ? parts[ic] : 0;
    int nr = buildABC(A, B, C);
    root = mergeTreap(mergeTreap(pre, nr), post);
}

static bool applyOp(int op, int x) {
    int len = tr[root].sz;
    if (op == 5) {
        if (x < 0 || x > len) return false;
        int a, b;
        splitTreap(root, x, a, b);
        int mid = mergeTreap(newNode('('), newNode(')'));
        root = mergeTreap(mergeTreap(a, mid), b);
        return true;
    }
    if (op == 6) {
        if (x < 0 || x + 1 >= len) return false;
        if (kthChar(root, x) != '(' || kthChar(root, x + 1) != ')') return false;
        int a, b, c;
        splitTreap(root, x, a, b);
        splitTreap(b, 2, b, c);
        root = mergeTreap(a, c);
        return true;
    }
    if (op < 1 || op > 4) return false;
    if (x < 0 || x >= len) return false;
    if (kthChar(root, x) != '(') return false;

    if (op == 1) {
        int e0 = matchClose(x);
        if (e0 < 0) return false;
        if (!(x + 1 < e0 && kthChar(root, x + 1) == '(')) return false;
        int eD = matchClose(x + 1);
        if (eD < 0 || eD >= e0) return false;
        if (!(x + 2 < eD && kthChar(root, x + 2) == '(')) return false;
        int eA = matchClose(x + 2);
        if (eA < 0 || eA >= eD) return false;
        doReplace(x, e0, {x, x + 1, x + 2, x + 3, eA, eA + 1, eD, eD + 1, e0, e0 + 1}, 3, 5, 7);
        return true;
    }
    if (op == 2) {
        int e0 = matchClose(x);
        if (e0 < 0) return false;
        if (!(x + 1 < e0 && kthChar(root, x + 1) == '(')) return false;
        int eA = matchClose(x + 1);
        if (eA < 0 || eA >= e0) return false;
        int pB = eA + 1;
        if (!(pB < e0 && kthChar(root, pB) == '(')) return false;
        int eB = matchClose(pB);
        if (eB < 0 || eB >= e0) return false;
        doReplace(x, e0, {x, x + 1, x + 2, eA, eA + 1, eA + 2, eB, eB + 1, e0, e0 + 1}, 2, 5, 7);
        return true;
    }
    if (op == 3) {
        int e1 = matchClose(x);
        if (e1 < 0) return false;
        int p = e1 + 1;
        if (!(p < len && kthChar(root, p) == '(')) return false;
        int e2 = matchClose(p);
        if (e2 < 0) return false;
        if (!(p + 1 < e2 && kthChar(root, p + 1) == '(')) return false;
        int eB = matchClose(p + 1);
        if (eB < 0 || eB >= e2) return false;
        doReplace(x, e2, {x, x + 1, e1, e1 + 1, e1 + 2, e1 + 3, eB, eB + 1, e2, e2 + 1}, 1, 5, 7);
        return true;
    }
    // op == 4
    int e1 = matchClose(x);
    if (e1 < 0) return false;
    int p2 = e1 + 1;
    if (!(p2 < len && kthChar(root, p2) == '(')) return false;
    int e2 = matchClose(p2);
    if (e2 < 0) return false;
    int p3 = e2 + 1;
    if (!(p3 < len && kthChar(root, p3) == '(')) return false;
    int e3 = matchClose(p3);
    if (e3 < 0) return false;
    doReplace(x, e3, {x, x + 1, e1, e1 + 1, e1 + 2, e2, e2 + 1, e2 + 2, e3, e3 + 1}, 1, 4, 7);
    return true;
}

static void collect(int t, string& s) {
    vector<int> st;
    int cur = t;
    while (cur || !st.empty()) {
        while (cur) { st.push_back(cur); cur = tr[cur].l; }
        cur = st.back(); st.pop_back();
        s.push_back(tr[cur].c);
        cur = tr[cur].r;
    }
}

static bool readAll(const string& path, string& out) {
    ifstream f(path, ios::binary);
    if (!f) return false;
    f.seekg(0, ios::end);
    long long sz = (long long)f.tellg();
    if (sz < 0 || sz > MAX_BYTES) return false;
    f.seekg(0, ios::beg);
    out.resize((size_t)sz);
    if (sz > 0) f.read(&out[0], sz);
    return (bool)f;
}

static vector<string> splitWs(const string& s, size_t maxTokens) {
    vector<string> r;
    size_t i = 0, n = s.size();
    while (i < n) {
        while (i < n && (unsigned char)s[i] <= ' ') ++i;
        if (i >= n) break;
        size_t j = i;
        while (j < n && (unsigned char)s[j] > ' ') ++j;
        if (r.size() >= maxTokens) return {};
        r.emplace_back(s.substr(i, j - i));
        i = j;
    }
    return r;
}

static bool isIntTok(const string& s) {
    if (s.empty()) return false;
    size_t i = 0;
    if (s[0] == '-') {
        i = 1;
        if (i == s.size()) return false;
        if (s[i] == '0') return false;
    } else if (s[0] == '0') {
        return s.size() == 1;
    }
    for (size_t j = i; j < s.size(); ++j)
        if (s[j] < '0' || s[j] > '9') return false;
    return true;
}

static bool parseInt(const string& s, long long& v) {
    if (!isIntTok(s)) return false;
    bool neg = s[0] == '-';
    size_t i = neg ? 1 : 0;
    unsigned long long x = 0;
    const unsigned long long LIM = neg ? (unsigned long long)LLONG_MAX + 1ULL : (unsigned long long)LLONG_MAX;
    for (; i < s.size(); ++i) {
        unsigned d = (unsigned)(s[i] - '0');
        if (x > (LIM - d) / 10ULL) return false;
        x = x * 10ULL + d;
    }
    if (neg) v = (x == (unsigned long long)LLONG_MAX + 1ULL) ? LLONG_MIN : -(long long)x;
    else v = (long long)x;
    return true;
}

int main(int argc, char** argv) {
    try {
        if (argc < 3) { printf("POINTS 0.0000000000\n"); return 0; }
        string inpath = argv[1], outpath = argv[2];
        string inData, outData;
        if (!readAll(inpath, inData) || !readAll(outpath, outData)) {
            printf("POINTS 0.0000000000\n"); return 0;
        }
        auto it = splitWs(inData, 64);
        if (it.size() != 3) { printf("POINTS 0.0000000000\n"); return 0; }
        long long n;
        if (!parseInt(it[0], n) || n < 1 || n > 100000) {
            printf("POINTS 0.0000000000\n"); return 0;
        }
        const string& s1 = it[1];
        const string& s2 = it[2];
        if ((long long)s1.size() != 2 * n || (long long)s2.size() != 2 * n) {
            printf("POINTS 0.0000000000\n"); return 0;
        }
        for (char c : s1) if (c != '(' && c != ')') { printf("POINTS 0.0000000000\n"); return 0; }
        for (char c : s2) if (c != '(' && c != ')') { printf("POINTS 0.0000000000\n"); return 0; }

        tr.reserve((size_t)(20LL * n + 100));
        tr.push_back(Node());  // null node, index 0
        root = 0;
        for (char c : s1) root = mergeTreap(root, newNode(c));

        auto ot = splitWs(outData, 700000);
        if (ot.empty()) { printf("POINTS 0.0000000000\n"); return 0; }
        long long Qll;
        if (!parseInt(ot[0], Qll) || Qll < 0 || Qll > 3 * n) {
            printf("POINTS 0.0000000000\n"); return 0;
        }
        if ((long long)ot.size() != 1 + 2 * Qll) {
            printf("POINTS 0.0000000000\n"); return 0;
        }
        int Q = (int)Qll;
        int used5 = 0, used6 = 0;
        bool ok = true;
        for (int q = 0; q < Q; ++q) {
            long long opll, xll;
            if (!parseInt(ot[1 + 2 * q], opll) || !parseInt(ot[2 + 2 * q], xll)) {
                ok = false; break;
            }
            if (opll < 1 || opll > 6) { ok = false; break; }
            if (opll == 5) { if (++used5 > 2) { ok = false; break; } }
            if (opll == 6) { if (++used6 > 2) { ok = false; break; } }
            if (xll < INT_MIN || xll > INT_MAX) { ok = false; break; }
            if (!applyOp((int)opll, (int)xll)) { ok = false; break; }
        }
        if (!ok) { printf("POINTS 0.0000000000\n"); return 0; }

        string finalStr;
        collect(root, finalStr);
        if (finalStr != s2) { printf("POINTS 0.0000000000\n"); return 0; }

        double P;
        if (Q == 0) {
            P = 100.0;
        } else {
            double low = 60.0 * max(0.0, (3.0 * (double)n - (double)Q) / (1.1 * (double)n));
            if (low <= 60.0) P = max(0.0, low);
            else P = min(100.0, 60.0 + log(1.9 * (double)n / (double)Q));
        }
        if (!(P >= 0.0)) P = 0.0;
        if (P > 100.0) P = 100.0;
        printf("POINTS %.10f\n", P);
    } catch (...) {
        printf("POINTS 0.0000000000\n");
    }
    return 0;
}
