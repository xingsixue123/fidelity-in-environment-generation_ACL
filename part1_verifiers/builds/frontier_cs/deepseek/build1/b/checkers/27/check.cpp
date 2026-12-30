#include <bits/stdc++.h>
using namespace std;

int main(int argc, char** argv) {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);
    if (argc < 3) { cout << "POINTS 0\n"; return 0; }
    // Avoid spending time on absurd adversarial output files.
    try {
        error_code ec;
        auto sz = filesystem::file_size(argv[2], ec);
        if (!ec && sz > 64ull * 1024 * 1024) { cout << "POINTS 0\n"; return 0; }
    } catch (...) {}

    ifstream in(argv[1]);
    long long n, m;
    if (!(in >> n >> m) || n <= 0 || m <= 0) { cout << "POINTS 0\n"; return 0; }
    ifstream out(argv[2]);
    long long k;
    if (!(out >> k) || k < 0 || (__int128)k > (__int128)n * m) {
        cout << "POINTS 0\n"; return 0;
    }

    // Use the smaller grid dimension as the row dimension.
    bool transposed = (n > m);
    long long A = min(n, m), B = max(n, m);
    vector<int> r(k), c(k);
    unordered_set<long long> used;
    used.reserve((size_t)k * 2 + 10);
    for (long long i = 0; i < k; ++i) {
        long long x, y;
        if (!(out >> x >> y) || x < 1 || x > n || y < 1 || y > m) {
            cout << "POINTS 0\n"; return 0;
        }
        long long rr, cc;
        if (!transposed) { rr = x - 1; cc = y - 1; }
        else            { rr = y - 1; cc = x - 1; }
        long long key = rr * B + cc;
        if (!used.insert(key).second) { cout << "POINTS 0\n"; return 0; }
        r[i] = (int)rr; c[i] = (int)cc;
    }
    string extra;
    if (out >> extra) { cout << "POINTS 0\n"; return 0; }

    int W = (int)((B + 63) / 64);
    vector<vector<uint64_t>> rows(A, vector<uint64_t>(W, 0));
    vector<int> nonempty;
    vector<char> has(A, 0);
    for (long long i = 0; i < k; ++i) {
        int rr = r[i], cc = c[i];
        rows[rr][cc >> 6] |= (1ull << (cc & 63));
        if (!has[rr]) { has[rr] = 1; nonempty.push_back(rr); }
    }
    for (size_t a = 0; a < nonempty.size(); ++a) {
        int i = nonempty[a];
        for (size_t b = a + 1; b < nonempty.size(); ++b) {
            int j = nonempty[b];
            int cnt = 0;
            for (int w = 0; w < W; ++w) {
                cnt += __builtin_popcountll(rows[i][w] & rows[j][w]);
                if (cnt >= 2) { cout << "POINTS 0\n"; return 0; }
            }
        }
    }

    long double nn = (long double)n, mm = (long double)m;
    long double U = floorl(min({nn * sqrtl(mm) + mm,
                                mm * sqrtl(nn) + nn,
                                nn * mm}));
    if (!(U > 0)) { cout << "POINTS 0\n"; return 0; }
    long double L = 100.0L * min((long double)1.0,
                                 max((long double)0.0, (long double)k / (1.5L * U)));
    long double P;
    if (L <= 60.0L) {
        P = L;
    } else {
        long double rho = (long double)k / (0.9L * U);
        P = min((long double)100.0, 60.0L + logl(rho));
    }
    P = max((long double)0.0, min((long double)100.0, P));
    cout.setf(ios::fixed); cout << setprecision(10) << "POINTS " << (double)P << "\n";
    return 0;
}
