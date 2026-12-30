#include <bits/stdc++.h>
using namespace std;

struct Scanner {
    FILE* f = nullptr;
    static const int BUF = 1 << 16;
    vector<char> buf;
    int idx = 0, sz = 0;
    bool bad = false;
    Scanner(const char* path) {
        f = fopen(path, "rb");
        buf.resize(BUF);
    }
    ~Scanner() { if (f) fclose(f); }
    int getChar() {
        if (!f) return -1;
        if (idx >= sz) {
            sz = (int)fread(buf.data(), 1, BUF, f);
            idx = 0;
            if (sz <= 0) return -1;
        }
        return (unsigned char)buf[idx++];
    }
    bool nextToken(string& s, int maxlen = 128) {
        s.clear();
        int c;
        do { c = getChar(); if (c < 0) return false; } while (isspace(c));
        bool over = false;
        while (c >= 0 && !isspace(c)) { if ((int)s.size() < maxlen) s.push_back((char)c); else over = true; c = getChar(); }
        if (over) s.push_back('!');
        return true;
    }
    bool nextLong(long long& v) {
        string s;
        if (!nextToken(s, 80)) return false;
        errno = 0;
        char* e = nullptr;
        v = strtoll(s.c_str(), &e, 10);
        if (errno || e != s.c_str() + s.size() || s.empty()) return false;
        return true;
    }
    bool nextDouble(double& v) {
        string s;
        if (!nextToken(s, 256)) return false;
        errno = 0;
        char* e = nullptr;
        v = strtod(s.c_str(), &e);
        if (errno || e != s.c_str() + s.size() || s.empty() || !isfinite(v)) return false;
        return true;
    }
    bool hasExtra() {
        string s;
        return nextToken(s, 256);
    }
};

int main(int argc, char** argv) {
    if (argc < 3) { printf("POINTS 0\n"); return 0; }
    Scanner in(argv[1]);
    long long n64, m64;
    if (!in.nextLong(n64) || !in.nextLong(m64)) { printf("POINTS 0\n"); return 0; }
    if (n64 < 1 || m64 < 1 || n64 * m64 > 100000) { printf("POINTS 0\n"); return 0; }
    int n = (int)n64, m = (int)m64;
    long long nm = n64 * m64;

    Scanner out(argv[2]);
    long long k64;
    if (!out.nextLong(k64)) { printf("POINTS 0\n"); return 0; }
    if (k64 < 0 || k64 > nm) { printf("POINTS 0\n"); return 0; }
    int k = (int)k64;

    vector<char> seen(nm, 0);
    vector<vector<int>> rows(n);
    bool ok = true;
    for (int t = 0; t < k; t++) {
        long long r64, c64;
        if (!out.nextLong(r64) || !out.nextLong(c64)) { ok = false; break; }
        if (r64 < 1 || r64 > n || c64 < 1 || c64 > m) { ok = false; break; }
        int r = (int)(r64 - 1), c = (int)(c64 - 1);
        long long id = (long long)r * m + c;
        if (seen[id]) { ok = false; break; }
        seen[id] = 1;
        rows[r].push_back(c);
    }
    if (ok && out.hasExtra()) ok = false;
    if (!ok) { printf("POINTS 0\n"); return 0; }

    // Rectangle detection.
    // Count non-empty rows with at least two points: those are the only rows that can participate.
    int active = 0;
    for (int r = 0; r < n; r++) if (!rows[r].empty()) active++;
    if (active >= 2) {
        const int B = 120;
        vector<char> heavy(n, 0);
        vector<uint64_t> pairs;
        // Estimate total light pair count.
        long long totalPairs = 0;
        for (int r = 0; r < n; r++) {
            int c = (int)rows[r].size();
            if (c > B) heavy[r] = 1;
            else if (c >= 2) totalPairs += (long long)c * (c - 1) / 2;
        }
        if (totalPairs > 30000000LL) { printf("POINTS 0\n"); return 0; }
        pairs.reserve((size_t)totalPairs);
        for (int r = 0; r < n && ok; r++) {
            if (heavy[r] || rows[r].size() < 2) continue;
            auto& v = rows[r];
            for (size_t i = 0; i < v.size(); i++) {
                for (size_t j = i + 1; j < v.size(); j++) {
                    int a = v[i], b = v[j];
                    if (a > b) swap(a, b);
                    pairs.push_back((uint64_t)a * (uint64_t)m + (uint64_t)b);
                }
            }
        }
        sort(pairs.begin(), pairs.end());
        for (size_t i = 1; i < pairs.size(); i++) {
            if (pairs[i] == pairs[i - 1]) { ok = false; break; }
        }
        // Heavy rows: compare with every other row.
        if (ok) {
            for (int h = 0; h < n && ok; h++) {
                if (!heavy[h]) continue;
                vector<int> mark(m, 0);
                for (int c : rows[h]) mark[c] = 1;
                for (int r = 0; r < n && ok; r++) {
                    if (r == h) continue;
                    int cnt = 0;
                    for (int c : rows[r]) {
                        if (mark[c]) { cnt++; if (cnt >= 2) { ok = false; break; } }
                    }
                }
            }
        }
    }
    if (!ok) { printf("POINTS 0\n"); return 0; }

    // U = floor(min(n*sqrt(m)+m, m*sqrt(n)+n, n*m))
    long double sn = sqrtl((long double)n);
    long double sm = sqrtl((long double)m);
    long double u1 = (long double)n * sm + (long double)m;
    long double u2 = (long double)m * sn + (long double)n;
    long double u3 = (long double)n * (long double)m;
    long double U = min(u1, min(u2, u3));
    long double Uf = floorl(U + 1e-12L);
    if (Uf < 1.0L) Uf = 1.0L;

    long double x = (long double)k;
    long double a = 0.9L * Uf;
    long double L = 100.0L * min((long double)1.0, max((long double)0.0, x / (1.5L * Uf)));
    long double P;
    if (L <= 60.0L) {
        P = L;
    } else {
        long double r = x / a;
        P = 60.0L + logl(r);
    }
    if (P > 100.0L) P = 100.0L;
    if (P < 0.0L) P = 0.0L;
    printf("POINTS %.10Lf\n", P);
    return 0;
}
