#include <bits/stdc++.h>
using namespace std;

int main(int argc, char** argv) {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);
    if (argc < 3) { cout << "POINTS 0\n"; return 0; }
    try {
        error_code ec; auto sz = filesystem::file_size(argv[2], ec);
        if (!ec && sz > 64ull * 1024 * 1024) { cout << "POINTS 0\n"; return 0; }
    } catch (...) {}

    ifstream in(argv[1]);
    int n;
    if (!(in >> n) || n < 2) { cout << "POINTS 0\n"; return 0; }
    vector<long long> A(n), B(n);
    for (int i = 0; i < n; ++i) if (!(in >> A[i])) { cout << "POINTS 0\n"; return 0; }
    for (int i = 0; i < n; ++i) if (!(in >> B[i])) { cout << "POINTS 0\n"; return 0; }

    long long sa = accumulate(A.begin(), A.end(), 0LL);
    long long sb = accumulate(B.begin(), B.end(), 0LL);
    bool feasible = (sa == sb);
    if (n == 2) {
        vector<long long> T(2);
        T[0] = A[1] - 1;
        T[1] = A[0] + 1;
        feasible = (A == B || T == B);
    }

    ifstream out(argv[2]);
    string verdict;
    if (!(out >> verdict)) { cout << "POINTS 0\n"; return 0; }
    if (!feasible) {
        if (verdict != "No") { cout << "POINTS 0\n"; return 0; }
        string extra;
        if (out >> extra) { cout << "POINTS 0\n"; return 0; }
        cout << "POINTS 100\n";
        return 0;
    }
    if (verdict != "Yes") { cout << "POINTS 0\n"; return 0; }

    long long M;
    if (!(out >> M) || M < 0 || M > 10000000LL) { cout << "POINTS 0\n"; return 0; }
    vector<long long> cur = A;
    for (long long k = 0; k < M; ++k) {
        long long i, j;
        if (!(out >> i >> j) || i < 1 || j <= i || j > n) {
            cout << "POINTS 0\n"; return 0;
        }
        --i; --j;
        long long ai = cur[i], aj = cur[j];
        cur[i] = aj - 1;
        cur[j] = ai + 1;
    }
    string extra;
    if (out >> extra) { cout << "POINTS 0\n"; return 0; }
    if (cur != B) { cout << "POINTS 0\n"; return 0; }

    long long D = 0;
    for (int i = 0; i < n; ++i) D += max(0LL, A[i] - B[i]);
    long double mstd = (n >= 3 ? 4.0L * (long double)D : (A == B ? 0.0L : 1.0L));
    ifstream rf(argv[3]);
    string first;
    if (rf >> first) {
        if (first != "NO" && first != "No") {
            try { mstd = stold(first); } catch (...) {}
        }
    }

    long double P;
    if (mstd <= 0) {
        P = (M == 0 ? 100.0L : 0.0L);
    } else if (M == 0) {
        P = 100.0L; // valid zero-operation solution
    } else {
        long double low = 60.0L * max((long double)0.0,
                            ((long double)2.0 * mstd - (long double)M) / mstd);
        if (low <= 60.0L) P = low;
        else {
            long double r = mstd / (long double)M;
            P = min((long double)100.0, 60.0L + logl(r));
        }
    }
    P = max((long double)0.0, min((long double)100.0, P));
    cout.setf(ios::fixed); cout << setprecision(10) << "POINTS " << (double)P << "\n";
    return 0;
}
