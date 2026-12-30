// Checker for problem 225 (set merging with g(A) < f(B)).
// usage: check <input> <contestant output> <reference (unused)>
// Output: cnt_E ; cnt_E-n lines "u v" ; q integers k_i. Whitespace is free, extra non-whitespace
// output => invalid. Sets are verified through two independent additive 64-bit random hashes plus
// min / max / size (the merge condition forces the parts to be disjoint, so the hash of a union is
// the sum of the hashes).
#include <bits/stdc++.h>
using namespace std;

static void finish(double pts, const string& msg) {
    printf("%s\n", msg.c_str());
    if (pts < 0) pts = 0;
    if (pts > 100) pts = 100;
    printf("POINTS %.6f\n", pts);
    exit(0);
}

struct Tok {
    string buf; size_t p = 0;
    bool load(const char* fn, size_t cap) {
        FILE* f = fopen(fn, "rb");
        if (!f) return false;
        if (fseek(f, 0, SEEK_END) != 0) { fclose(f); return false; }
        long sz = ftell(f);
        if (sz < 0 || (size_t)sz > cap) { fclose(f); return false; }
        fseek(f, 0, SEEK_SET);
        buf.resize((size_t)sz);
        size_t got = sz > 0 ? fread(&buf[0], 1, (size_t)sz, f) : 0;
        fclose(f);
        buf.resize(got);
        return true;
    }
    static bool ws(char c) { return c == ' ' || c == '\n' || c == '\r' || c == '\t' || c == '\v' || c == '\f'; }
    void skipws() { while (p < buf.size() && ws(buf[p])) p++; }
    bool atEnd() { skipws(); return p >= buf.size(); }
    bool nextInt(long long& out) {
        skipws();
        if (p >= buf.size()) return false;
        size_t q = p; bool neg = false;
        if (buf[q] == '-') { neg = true; q++; }
        if (q >= buf.size() || !isdigit((unsigned char)buf[q])) return false;
        long long v = 0; int cnt = 0;
        while (q < buf.size() && isdigit((unsigned char)buf[q])) {
            v = v * 10 + (buf[q] - '0'); q++;
            if (++cnt > 17) return false;
        }
        if (q < buf.size() && !ws(buf[q])) return false;
        p = q; out = neg ? -v : v;
        return true;
    }
};

static unsigned long long sm(unsigned long long& s) {
    unsigned long long z = (s += 0x9e3779b97f4a7c15ULL);
    z = (z ^ (z >> 30)) * 0xbf58476d1ce4e5b9ULL;
    z = (z ^ (z >> 27)) * 0x94d049bb133111ebULL;
    return z ^ (z >> 31);
}

int main(int argc, char** argv) {
    if (argc < 3) { printf("usage\nPOINTS 0\n"); return 0; }
    Tok in, out;
    if (!in.load(argv[1], 1 << 27)) { printf("cannot read input\nPOINTS 0\n"); return 0; }
    long long n, q;
    if (!in.nextInt(n) || !in.nextInt(q)) { printf("bad input\nPOINTS 0\n"); return 0; }
    vector<int> a(n + 1);
    for (int i = 1; i <= n; i++) { long long t; in.nextInt(t); a[i] = (int)t; }
    vector<int> ql(q), qr(q);
    for (int i = 0; i < q; i++) { long long l, r; in.nextInt(l); in.nextInt(r); ql[i] = (int)l; qr[i] = (int)r; }

    unsigned long long seed = 0x1234567ULL ^ ((unsigned long long)n << 20) ^ (unsigned long long)q;
    for (int i = 1; i <= n; i++) seed = seed * 1000003ULL + a[i];
    vector<unsigned long long> H1(n + 1), H2(n + 1);
    for (int v = 1; v <= n; v++) { H1[v] = sm(seed); H2[v] = sm(seed); }
    // prefix hashes of the permutation
    vector<unsigned long long> P1(n + 1, 0), P2(n + 1, 0);
    for (int i = 1; i <= n; i++) { P1[i] = P1[i - 1] + H1[a[i]]; P2[i] = P2[i - 1] + H2[a[i]]; }

    if (!out.load(argv[2], 1 << 26)) finish(0, "output unreadable or too large");
    long long cntE;
    if (!out.nextInt(cntE)) finish(0, "missing/invalid cnt_E");
    if (cntE < n || cntE > 2200000) finish(0, "cnt_E out of range [n, 2.2e6]");
    vector<unsigned short> mn(cntE + 1), mx(cntE + 1), sz(cntE + 1);
    vector<unsigned long long> h1(cntE + 1), h2(cntE + 1);
    for (int i = 1; i <= n; i++) {
        mn[i] = mx[i] = (unsigned short)a[i];
        sz[i] = 1; h1[i] = H1[a[i]]; h2[i] = H2[a[i]];
    }
    long long cur = n;
    for (long long i = n; i < cntE; i++) {
        long long u, v;
        if (!out.nextInt(u) || !out.nextInt(v)) finish(0, "missing/invalid merge operation");
        if (u < 1 || u > cur || v < 1 || v > cur) finish(0, "merge operand out of range");
        if (!(mx[u] < mn[v])) finish(0, "merge violates g(S_u) < f(S_v)");
        cur++;
        mn[cur] = mn[u]; mx[cur] = mx[v]; sz[cur] = sz[u] + sz[v];
        h1[cur] = h1[u] + h1[v]; h2[cur] = h2[u] + h2[v];
    }
    for (int i = 0; i < q; i++) {
        long long k;
        if (!out.nextInt(k)) finish(0, "missing/invalid requirement set id");
        if (k < 1 || k > cntE) finish(0, "requirement set id out of range");
        int l = ql[i], r = qr[i];
        if ((int)sz[k] != r - l + 1 || h1[k] != P1[r] - P1[l - 1] || h2[k] != P2[r] - P2[l - 1])
            finish(0, "a requirement set is wrong");
    }
    if (!out.atEnd()) finish(0, "extra non-whitespace output after the complete answer");
    double c = (double)cntE;
    double Plow = 100.0 * (1.0 - c / 2200000.0);
    double P;
    if (Plow <= 60.0) P = max(0.0, Plow);
    else P = min(100.0, 60.0 + log(880000.0 / c));
    char buf[100]; snprintf(buf, sizeof buf, "valid, cnt_E=%lld", cntE);
    finish(P, buf);
}
