#include <bits/stdc++.h>
using namespace std;

static void done(double p) {
    if (!isfinite(p)) p = 0;
    p = max(0.0, min(100.0, p));
    cout << "POINTS " << fixed << setprecision(12) << p << "\n";
}

int main(int argc, char** argv) {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);
    if (argc < 3) { done(0); return 0; }
    ifstream in(argv[1]), out(argv[2]);
    long long n, m;
    if (!(in >> n >> m) || n < 1 || m < 1 || n * m > 100000) { done(0); return 0; }

    long long k;
    if (!(out >> k) || k < 0 || k > n * m) { done(0); return 0; }
    vector<long long> keys;
    keys.reserve((size_t)k);
    vector<vector<int>> rows(n);
    for (long long i = 0; i < k; ++i) {
        long long r, c;
        if (!(out >> r >> c) || r < 1 || r > n || c < 1 || c > m) { done(0); return 0; }
        --r; --c;
        keys.push_back(r * m + c);
        rows[r].push_back((int)c);
    }
    string extra;
    if (out >> extra) { done(0); return 0; }
    sort(keys.begin(), keys.end());
    for (size_t i = 1; i < keys.size(); ++i) {
        if (keys[i] == keys[i - 1]) { done(0); return 0; }
    }

    for (auto &v : rows) sort(v.begin(), v.end());

    const long long PAIR_LIMIT = 3000000;
    long long totalPairs = 0;
    bool usePairs = true;
    for (auto &v : rows) {
        long long c = (long long)v.size();
        if (c >= 2) {
            totalPairs += c * (c - 1) / 2;
            if (totalPairs > PAIR_LIMIT) { usePairs = false; break; }
        }
    }

    if (usePairs) {
        vector<unsigned long long> enc;
        enc.reserve((size_t)totalPairs);
        for (auto &v : rows) {
            for (size_t a = 0; a < v.size(); ++a)
                for (size_t b = a + 1; b < v.size(); ++b)
                    enc.push_back(((unsigned long long)(unsigned)v[a] << 32) | (unsigned)v[b]);
        }
        sort(enc.begin(), enc.end());
        for (size_t i = 1; i < enc.size(); ++i) {
            if (enc[i] == enc[i - 1]) { done(0); return 0; }
        }
    } else {
        vector<int> active;
        for (int i = 0; i < (int)n; ++i) if (rows[i].size() >= 2) active.push_back(i);
        int A = (int)active.size();
        int W = (int)((m + 63) / 64);
        vector<vector<unsigned long long>> bits(A, vector<unsigned long long>(W, 0));
        for (int a = 0; a < A; ++a) {
            int r = active[a];
            for (int c : rows[r]) bits[a][c >> 6] |= 1ULL << (c & 63);
        }
        for (int a = 0; a < A; ++a) {
            for (int b = a + 1; b < A; ++b) {
                int cnt = 0;
                for (int w = 0; w < W; ++w) {
                    unsigned long long z = bits[a][w] & bits[b][w];
                    if (z) {
                        cnt += __builtin_popcountll(z);
                        if (cnt >= 2) { done(0); return 0; }
                    }
                }
            }
        }
    }

    long double nn = (long double)n, mm = (long double)m;
    long double U = floorl(min({nn * sqrtl(mm) + mm, mm * sqrtl(nn) + nn, nn * mm}));
    if (!(U > 0)) { done(0); return 0; }
    long double x = (long double)k;
    long double low = 100.0L * min((long double)1.0, max((long double)0.0, x / (1.5L * U)));
    long double p;
    if (low <= 60.0L) p = max((long double)0.0, low);
    else {
        long double r = x / (0.9L * U);
        p = 60.0L + logl(r);
    }
    done((double)p);
    return 0;
}
