#include <bits/stdc++.h>
using namespace std;

struct Scanner {
    FILE* f = nullptr;
    static const int BUF = 1 << 16;
    vector<char> buf;
    int idx = 0, sz = 0;
    Scanner(const char* path) { f = fopen(path, "rb"); buf.resize(BUF); }
    ~Scanner() { if (f) fclose(f); }
    int getChar() {
        if (!f) return -1;
        if (idx >= sz) { sz = (int)fread(buf.data(), 1, BUF, f); idx = 0; if (sz <= 0) return -1; }
        return (unsigned char)buf[idx++];
    }
    bool nextToken(string& s, int maxlen = 256) {
        s.clear(); int c;
        do { c = getChar(); if (c < 0) return false; } while (isspace(c));
        bool over = false;
        while (c >= 0 && !isspace(c)) { if ((int)s.size() < maxlen) s.push_back((char)c); else over = true; c = getChar(); }
        if (over) s.push_back('!');
        return true;
    }
    bool nextLong(long long& v) {
        string s; if (!nextToken(s, 80)) return false;
        errno = 0; char* e = nullptr; v = strtoll(s.c_str(), &e, 10);
        return !errno && e == s.c_str() + s.size() && !s.empty();
    }
    bool nextDouble(double& v) {
        string s; if (!nextToken(s, 256)) return false;
        errno = 0; char* e = nullptr; v = strtod(s.c_str(), &e);
        return !errno && e == s.c_str() + s.size() && !s.empty() && isfinite(v);
    }
    bool hasExtra() { string s; return nextToken(s, 256); }
};

static const int MAXNODE = 400005;
int lc[MAXNODE], rc[MAXNODE], szv[MAXNODE], sumv[MAXNODE], mpv[MAXNODE];
char chv[MAXNODE];
uint64_t prio[MAXNODE];
int nodecnt = 0;
mt19937_64 rng(712367821ULL);

int newNode(char c) {
    int t = ++nodecnt;
    lc[t] = rc[t] = 0;
    szv[t] = 1;
    sumv[t] = (c == '(' ? 1 : -1);
    mpv[t] = min(0, sumv[t]);
    chv[t] = c;
    prio[t] = rng();
    return t;
}
void pull(int t) {
    if (!t) return;
    int l = lc[t], r = rc[t];
    szv[t] = 1 + szv[l] + szv[r];
    sumv[t] = sumv[l] + (chv[t] == '(' ? 1 : -1) + sumv[r];
    mpv[t] = min(mpv[l], sumv[l] + (chv[t] == '(' ? 1 : -1) + mpv[r]);
}
void split(int t, int k, int& a, int& b) {
    if (!t) { a = b = 0; return; }
    if (szv[lc[t]] >= k) {
        split(lc[t], k, a, lc[t]);
        b = t; pull(b);
    } else {
        split(rc[t], k - szv[lc[t]] - 1, rc[t], b);
        a = t; pull(a);
    }
}
int merge(int a, int b) {
    if (!a || !b) return a | b;
    if (prio[a] > prio[b]) { rc[a] = merge(rc[a], b); pull(a); return a; }
    else { lc[b] = merge(a, lc[b]); pull(b); return b; }
}
int charAt(int t, int pos) {
    int k = pos;
    while (t) {
        int l = lc[t];
        if (szv[l] > k) t = l;
        else {
            k -= szv[l];
            if (k == 0) return chv[t];
            k--; t = rc[t];
        }
    }
    return 0;
}
int insertAt(int root, int pos, char c) {
    int a, b; split(root, pos, a, b);
    int nd = newNode(c);
    return merge(merge(a, nd), b);
}
int eraseAt(int root, int pos) {
    int a, b; split(root, pos, a, b);
    int m, c; split(b, 1, m, c);
    return merge(a, c);
}
int findFirstLE(int t, int target) {
    int cur = 0, cons = 0;
    while (t) {
        int l = lc[t];
        if (l && cur + mpv[l] <= target) { t = l; continue; }
        cur += sumv[l]; cons += szv[l];
        cur += (chv[t] == '(' ? 1 : -1); cons++;
        if (cur <= target) return cons;
        t = rc[t];
    }
    return -1;
}
// Returns matching close index for the '(' at pos, or -1.
int matchClose(int& root, int pos) {
    int a, b; split(root, pos + 1, a, b);
    int k = findFirstLE(b, -1);
    int res = (k < 0) ? -1 : (pos + k);
    root = merge(a, b);
    return res;
}
string inorder(int t) {
    string s;
    function<void(int)> dfs = [&](int x) {
        if (!x) return;
        dfs(lc[x]);
        s.push_back(chv[x]);
        dfs(rc[x]);
    };
    dfs(t);
    return s;
}

int main(int argc, char** argv) {
    if (argc < 3) { printf("POINTS 0\n"); return 0; }
    Scanner in(argv[1]);
    long long n64;
    if (!in.nextLong(n64) || n64 < 1 || n64 > 100000) { printf("POINTS 0\n"); return 0; }
    long long n = n64;
    string s1, s2;
    if (!in.nextToken(s1, 1000000) || !in.nextToken(s2, 1000000)) { printf("POINTS 0\n"); return 0; }
    if ((long long)s1.size() != 2*n || (long long)s2.size() != 2*n) { printf("POINTS 0\n"); return 0; }

    int root = 0;
    for (char c : s1) {
        if (c != '(' && c != ')') { printf("POINTS 0\n"); return 0; }
        root = insertAt(root, szv[root], c);
    }

    Scanner out(argv[2]);
    long long Q;
    if (!out.nextLong(Q)) { printf("POINTS 0\n"); return 0; }
    if (Q < 0 || Q > 3*n) { printf("POINTS 0\n"); return 0; }

    int used5 = 0, used6 = 0;
    bool ok = true;
    for (long long qi = 0; qi < Q; qi++) {
        long long op, x;
        if (!out.nextLong(op) || !out.nextLong(x)) { ok = false; break; }
        int len = szv[root];
        if (op == 1) {
            if (x < 0 || x + 2 >= len) { ok = false; break; }
            if (charAt(root, (int)x) != '(' || charAt(root, (int)x + 1) != '(' || charAt(root, (int)x + 2) != '(') { ok = false; break; }
            int mc1 = matchClose(root, (int)x + 1);
            if (mc1 < 0) { ok = false; break; }
            root = eraseAt(root, (int)x);
            root = insertAt(root, mc1, '(');
        } else if (op == 2) {
            if (x < 0 || x + 1 >= len) { ok = false; break; }
            if (charAt(root, (int)x) != '(' || charAt(root, (int)x + 1) != '(') { ok = false; break; }
            int mcX = matchClose(root, (int)x + 1);
            int Y = mcX + 1;
            if (mcX < 0 || Y >= len || charAt(root, Y) != '(') { ok = false; break; }
            int mcY = matchClose(root, Y);
            int mcO1 = matchClose(root, (int)x);
            if (mcY < 0 || mcO1 < 0 || !(mcY < mcO1)) { ok = false; break; }
            root = eraseAt(root, Y);
            root = insertAt(root, mcY, '(');
        } else if (op == 3) {
            if (x < 0 || x >= len) { ok = false; break; }
            if (charAt(root, (int)x) != '(') { ok = false; break; }
            int mcX = matchClose(root, (int)x);
            int Qopen = mcX + 1;
            if (mcX < 0 || Qopen + 1 >= len) { ok = false; break; }
            if (charAt(root, Qopen) != '(' || charAt(root, Qopen + 1) != '(') { ok = false; break; }
            int Qinner = Qopen + 1;
            int mcInner = matchClose(root, Qinner);
            int mcQ = matchClose(root, Qopen);
            if (mcInner < 0 || mcQ < 0 || !(mcInner < mcQ)) { ok = false; break; }
            root = eraseAt(root, Qinner);
            root = insertAt(root, (int)x, '(');
            root = eraseAt(root, mcX + 2);
            root = insertAt(root, mcInner, '(');
        } else if (op == 4) {
            if (x < 0 || x >= len) { ok = false; break; }
            if (charAt(root, (int)x) != '(') { ok = false; break; }
            int mcX = matchClose(root, (int)x);
            int Y = mcX + 1;
            if (mcX < 0 || Y >= len || charAt(root, Y) != '(') { ok = false; break; }
            int mcY = matchClose(root, Y);
            int Z = mcY + 1;
            if (mcY < 0 || Z >= len || charAt(root, Z) != '(') { ok = false; break; }
            root = eraseAt(root, Y);
            root = insertAt(root, (int)x, '(');
        } else if (op == 5) {
            if (x < 0 || x > len) { ok = false; break; }
            if (++used5 > 2) { ok = false; break; }
            root = insertAt(root, (int)x, '(');
            root = insertAt(root, (int)x + 1, ')');
        } else if (op == 6) {
            if (x < 0 || x + 1 >= len) { ok = false; break; }
            if (charAt(root, (int)x) != '(' || charAt(root, (int)x + 1) != ')') { ok = false; break; }
            if (++used6 > 2) { ok = false; break; }
            root = eraseAt(root, (int)x + 1);
            root = eraseAt(root, (int)x);
        } else {
            ok = false; break;
        }
    }
    if (ok && out.hasExtra()) ok = false;
    if (ok) {
        string res = inorder(root);
        if (res != s2) ok = false;
    }
    if (!ok) { printf("POINTS 0\n"); return 0; }

    double P;
    if (Q == 0) {
        P = 100.0;
    } else {
        long double nL = (long double)n, QL = (long double)Q;
        long double Plow = 60.0L * max((long double)0.0, (3.0L*nL - QL) / (1.1L*nL));
        if (Plow <= 60.0L) {
            P = (double)Plow;
        } else {
            long double r = (1.9L * nL) / QL;
            P = (double)min((long double)100.0L, 60.0L + logl(r));
        }
    }
    if (P > 100.0) P = 100.0;
    if (P < 0.0) P = 0.0;
    printf("POINTS %.10f\n", P);
    return 0;
}
