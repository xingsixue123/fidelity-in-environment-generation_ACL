// Checker for problem 27: grid points with no axis-parallel rectangle.
// usage: check <input> <output> <reference> (reference unused; scoring is formula based)
#include <bits/stdc++.h>
using namespace std;

static void finish(double p) {
    if (!(p >= 0)) p = 0;
    if (p > 100) p = 100;
    printf("POINTS %.6f\n", p);
    exit(0);
}
static void fail(const char* why) {
    printf("invalid: %s\n", why);
    finish(0);
}
static bool readFile(const char* path, string& s, size_t cap) {
    FILE* f = fopen(path, "rb");
    if (!f) return false;
    static char buf[1 << 16];
    size_t r;
    while ((r = fread(buf, 1, sizeof buf, f)) > 0) {
        if (s.size() + r > cap) { s.append(buf, cap - s.size()); fclose(f); return true; }
        s.append(buf, r);
    }
    fclose(f);
    return true;
}

int main(int argc, char** argv) {
    if (argc < 3) fail("usage");
    string in;
    readFile(argv[1], in, 1 << 20);
    long long n, m;
    {
        istringstream is(in);
        if (!(is >> n >> m) || n < 1 || m < 1) { printf("bad input\n"); finish(0); }
    }
    string out;
    if (!readFile(argv[2], out, 1u << 25)) fail("cannot open output");
    vector<long long> tok;
    {
        size_t i = 0, SZ = out.size();
        long long limit = 2 * n * m + 2;
        while (i < SZ) {
            while (i < SZ && isspace((unsigned char)out[i])) i++;
            if (i >= SZ) break;
            size_t j = i;
            bool neg = false;
            if (out[j] == '-' || out[j] == '+') { neg = out[j] == '-'; j++; }
            size_t d0 = j;
            long long v = 0;
            while (j < SZ && isdigit((unsigned char)out[j])) {
                if (j - d0 > 17) fail("number too long");
                v = v * 10 + (out[j] - '0');
                j++;
            }
            if (j == d0 || (j < SZ && !isspace((unsigned char)out[j]))) fail("non-integer token");
            tok.push_back(neg ? -v : v);
            i = j;
            if ((long long)tok.size() > limit) fail("too many tokens");
        }
    }
    if (tok.empty()) fail("empty output");
    long long k = tok[0];
    if (k < 0 || k > n * m) fail("k out of range");
    if ((long long)tok.size() != 1 + 2 * k) fail("token count does not match k");
    // small dimension s (indexes pairs), large dimension groups
    bool rowsSmall = n <= m;
    long long s = rowsSmall ? n : m, L = rowsSmall ? m : n;
    vector<vector<int>> groups(L);
    {
        unordered_set<long long> seen;
        seen.reserve(k * 2 + 1);
        for (long long t = 0; t < k; t++) {
            long long r = tok[1 + 2 * t], c = tok[2 + 2 * t];
            if (r < 1 || r > n || c < 1 || c > m) fail("coordinate out of range");
            if (!seen.insert((r - 1) * m + (c - 1)).second) fail("duplicate point");
            long long sm = rowsSmall ? r - 1 : c - 1, lg = rowsSmall ? c - 1 : r - 1;
            groups[lg].push_back((int)sm);
        }
    }
    vector<uint64_t> used((size_t)(s * s) / 64 + 1, 0);
    for (long long g = 0; g < L; g++) {
        auto& v = groups[g];
        sort(v.begin(), v.end());
        for (size_t a = 0; a < v.size(); a++)
            for (size_t b = a + 1; b < v.size(); b++) {
                size_t id = (size_t)v[a] * s + v[b];
                uint64_t& w = used[id >> 6];
                uint64_t bit = 1ULL << (id & 63);
                if (w & bit) fail("axis-parallel rectangle found");
                w |= bit;
            }
    }
    long double nn = n, mm = m;
    long double u1 = nn * sqrtl(mm) + mm, u2 = mm * sqrtl(nn) + nn, u3 = nn * mm;
    long double U = floorl(min(u1, min(u2, u3)));
    if (U < 1) U = 1;
    double x = (double)k, a = 0.9 * (double)U;
    double Lx = 100.0 * min(1.0, max(0.0, x / (1.5 * (double)U)));
    double P;
    if (Lx <= 60.0) P = Lx;
    else P = min(100.0, 60.0 + log(x / a));
    printf("valid k=%lld U=%.0Lf\n", k, U);
    finish(P);
}
