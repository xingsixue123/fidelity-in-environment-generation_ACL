// Checker for problem 225: build sets by merging (g(A) < f(B)) so that q range-sets exist; minimise total set count.
#include <bits/stdc++.h>
using namespace std;
typedef unsigned long long ull;

static const size_t MAXBYTES = 80u << 20;  // valid output is ~ 30 MB
static bool readFile(const char* path, string& s, bool& tooBig) {
    FILE* f = fopen(path, "rb");
    if (!f) return false;
    tooBig = false;
    if (fseek(f, 0, SEEK_END) == 0) {
        long sz = ftell(f);
        if (sz >= 0) {
            if ((unsigned long)sz > MAXBYTES) { tooBig = true; fclose(f); return true; }
            s.resize((size_t)sz);
            rewind(f);
            size_t got = sz ? fread(&s[0], 1, (size_t)sz, f) : 0;
            s.resize(got);
            fclose(f);
            return true;
        }
        rewind(f);
    }
    char buf[1 << 16];
    size_t n;
    while ((n = fread(buf, 1, sizeof buf, f)) > 0) {
        if (s.size() + n > MAXBYTES) { tooBig = true; break; }
        s.append(buf, n);
    }
    fclose(f);
    return true;
}
struct Tok {
    const string& s;
    size_t p = 0;
    explicit Tok(const string& str) : s(str) {}
    bool nextInt(long long& v) {
        while (p < s.size() && isspace((unsigned char)s[p])) p++;
        if (p >= s.size()) return false;
        bool neg = false;
        size_t q = p;
        if (s[q] == '-' || s[q] == '+') { neg = s[q] == '-'; q++; }
        if (q >= s.size() || !isdigit((unsigned char)s[q])) return false;
        long long x = 0;
        int digs = 0;
        while (q < s.size() && isdigit((unsigned char)s[q])) {
            x = x * 10 + (s[q] - '0');
            if (++digs > 15) return false;
            q++;
        }
        if (q < s.size() && !isspace((unsigned char)s[q])) return false;
        p = q;
        v = neg ? -x : x;
        return true;
    }
    bool atEnd() {
        while (p < s.size() && isspace((unsigned char)s[p])) p++;
        return p >= s.size();
    }
};
static void fin(double pts, const string& why) {
    fprintf(stderr, "%s\n", why.c_str());
    printf("POINTS %.6f\n", pts);
    exit(0);
}
static ull splitmix(ull x) {
    x += 0x9e3779b97f4a7c15ULL;
    x = (x ^ (x >> 30)) * 0xbf58476d1ce4e5b9ULL;
    x = (x ^ (x >> 27)) * 0x94d049bb133111ebULL;
    return x ^ (x >> 31);
}

int main(int argc, char** argv) {
    if (argc < 3) fin(0, "usage");
    FILE* fi = fopen(argv[1], "r");
    if (!fi) fin(0, "cannot open input");
    int n, q;
    if (fscanf(fi, "%d %d", &n, &q) != 2) fin(0, "bad input");
    vector<int> a(n + 1);
    for (int i = 1; i <= n; i++)
        if (fscanf(fi, "%d", &a[i]) != 1) fin(0, "bad input");
    vector<int> L(q), R(q);
    for (int i = 0; i < q; i++)
        if (fscanf(fi, "%d %d", &L[i], &R[i]) != 2) fin(0, "bad input");
    fclose(fi);

    const long long LIM = 2200000;
    string out;
    bool big;
    if (!readFile(argv[2], out, big)) fin(0, "cannot open output");
    if (big) fin(0, "output too large");
    Tok t(out);
    long long cnt;
    if (!t.nextInt(cnt)) fin(0, "missing cnt");
    if (cnt < n || cnt > LIM) fin(0, "cnt out of range");

    // per set: min, max, size, two independent additive hashes of the element multiset
    vector<unsigned short> mn(cnt + 1), mx(cnt + 1), sz(cnt + 1);
    vector<ull> h1(cnt + 1), h2(cnt + 1);
    vector<ull> e1(n + 1), e2(n + 1);
    for (int v = 1; v <= n; v++) {
        e1[v] = splitmix((ull)v * 2 + 0x1234567ULL);
        e2[v] = splitmix((ull)v * 2 + 1 + 0x7654321ULL * 977);
    }
    for (int i = 1; i <= n; i++) {
        mn[i] = mx[i] = a[i];
        sz[i] = 1;
        h1[i] = e1[a[i]];
        h2[i] = e2[a[i]];
    }
    for (long long id = n + 1; id <= cnt; id++) {
        long long u, v;
        if (!t.nextInt(u) || !t.nextInt(v)) fin(0, "truncated operations");
        if (u < 1 || v < 1 || u >= id || v >= id) fin(0, "set id out of range in operation");
        if (!(mx[u] < mn[v])) fin(0, "merge condition g(S_u) < f(S_v) violated");
        mn[id] = mn[u];
        mx[id] = mx[v];
        sz[id] = sz[u] + sz[v];
        h1[id] = h1[u] + h1[v];
        h2[id] = h2[u] + h2[v];
    }
    vector<ull> p1(n + 1, 0), p2(n + 1, 0);
    for (int i = 1; i <= n; i++) {
        p1[i] = p1[i - 1] + e1[a[i]];
        p2[i] = p2[i - 1] + e2[a[i]];
    }
    for (int i = 0; i < q; i++) {
        long long k;
        if (!t.nextInt(k)) fin(0, "missing answer id");
        if (k < 1 || k > cnt) fin(0, "answer id out of range");
        int l = L[i], r = R[i];
        if (sz[k] != r - l + 1 || h1[k] != p1[r] - p1[l - 1] || h2[k] != p2[r] - p2[l - 1])
            fin(0, "requirement " + to_string(i + 1) + " not satisfied");
    }
    if (!t.atEnd()) fin(0, "trailing tokens");
    double x = (double)cnt, P;
    double Plow = 100.0 * (1.0 - x / 2200000.0);
    if (Plow <= 60.0) P = max(0.0, Plow);
    else P = min(100.0, 60.0 + log(880000.0 / x));
    fprintf(stderr, "cnt=%lld\n", cnt);
    printf("POINTS %.6f\n", P);
    return 0;
}
