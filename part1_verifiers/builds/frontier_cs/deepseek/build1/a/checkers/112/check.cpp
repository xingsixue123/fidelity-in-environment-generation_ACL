#include <bits/stdc++.h>
using namespace std;

static void pts(long double p) {
    if (!isfinite((double)p)) p = 0;
    if (p < 0) p = 0;
    if (p > 100) p = 100;
    cout.setf(ios::fixed);
    cout << setprecision(10) << "POINTS " << (double)p << "\n";
}

static long long fileSize(const char* path) {
    ifstream f(path, ios::binary | ios::ate);
    if (!f) return -1;
    return (long long)f.tellg();
}

int main(int argc, char** argv) {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);
    if (argc < 4) { pts(0); return 0; }
    if (fileSize(argv[2]) < 0 || fileSize(argv[2]) > 16'000'000) { pts(0); return 0; }
    ifstream in(argv[1]), out(argv[2]), ref(argv[3]);
    if (!in || !out || !ref) { pts(0); return 0; }

    int n;
    if (!(in >> n) || n < 2) { pts(0); return 0; }
    long double R;
    if (!(ref >> R) || !isfinite((double)R) || R <= 0) { pts(0); return 0; }

    long double X;
    if (!(out >> X) || !isfinite((double)X) || X < 0) { pts(0); return 0; }

    struct P { long double x, y, z; };
    vector<P> p(n);
    const long double epsLen = 1e-9L;
    for (int i = 0; i < n; ++i) {
        long double x, y, z;
        if (!(out >> x >> y >> z)) { pts(0); return 0; }
        if (!isfinite((double)x) || !isfinite((double)y) || !isfinite((double)z)) {
            pts(0); return 0;
        }
        p[i] = {x, y, z};
        long double d2 = x*x + y*y + z*z;
        long double d = sqrtl(max((long double)0, d2));
        if (d > 1.0L + epsLen) { pts(0); return 0; }
    }

    long double actual = 2.0L;
    for (int i = 0; i < n; ++i) {
        for (int j = 0; j < i; ++j) {
            long double dx = p[i].x - p[j].x;
            long double dy = p[i].y - p[j].y;
            long double dz = p[i].z - p[j].z;
            long double d = sqrtl(dx*dx + dy*dy + dz*dz);
            if (d < actual) actual = d;
        }
    }
    long double diff = fabsl(X - actual);
    if (diff > 1e-6L + 1e-6L * fabsl(actual)) { pts(0); return 0; }

    long double P;
    if (X <= 0) {
        P = 0;
    } else {
        long double low = 60.0L * X / R;
        if (low <= 60.0L) {
            P = low;
        } else {
            long double r = X / R;
            P = min((long double)100, 60.0L + logl(r));
        }
    }
    pts(P);
    return 0;
}
