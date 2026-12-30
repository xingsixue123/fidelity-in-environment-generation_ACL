#include <bits/stdc++.h>
using namespace std;

int main(int argc, char** argv) {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);
    if (argc < 3) { cout << "POINTS 0\n"; return 0; }
    ifstream in(argv[1]);
    if (!in) { cout << "POINTS 0\n"; return 0; }
    int n;
    if (!(in >> n)) { cout << "POINTS 0\n"; return 0; }
    if (n < 2 || n > 1000) { cout << "POINTS 0\n"; return 0; }

    ifstream out(argv[2]);
    if (!out) { cout << "POINTS 0\n"; return 0; }
    {
        out.seekg(0, ios::end);
        streamoff sz = out.tellg();
        out.seekg(0, ios::beg);
        if (sz < 0 || sz > 10000000LL) { cout << "POINTS 0\n"; return 0; }
    }
    long double claimed;
    if (!(out >> claimed)) { cout << "POINTS 0\n"; return 0; }
    if (!isfinite((double)claimed)) { cout << "POINTS 0\n"; return 0; }
    vector<long double> xs(n), ys(n), zs(n);
    const long double LIM = (1.0L + 1e-9L) * (1.0L + 1e-9L);
    for (int i = 0; i < n; i++) {
        long double x, y, z;
        if (!(out >> x >> y >> z)) { cout << "POINTS 0\n"; return 0; }
        if (!isfinite((double)x) || !isfinite((double)y) || !isfinite((double)z)) {
            cout << "POINTS 0\n"; return 0;
        }
        long double norm2 = x*x + y*y + z*z;
        if (!(norm2 <= LIM)) { cout << "POINTS 0\n"; return 0; }
        xs[i] = x; ys[i] = y; zs[i] = z;
    }
    long double d = 1e100L;
    for (int i = 0; i < n; i++) {
        for (int j = i + 1; j < n; j++) {
            long double dx = xs[i]-xs[j], dy = ys[i]-ys[j], dz = zs[i]-zs[j];
            long double dd = dx*dx + dy*dy + dz*dz;
            if (dd < d) d = dd;
        }
    }
    d = sqrtl(d);
    if (!isfinite((double)d)) { cout << "POINTS 0\n"; return 0; }
    long double diff = fabsl(claimed - d);
    long double scale = max((long double)1.0L, max(fabsl(claimed), fabsl(d)));
    if (!(diff <= 1e-6L || diff <= 1e-6L * scale)) { cout << "POINTS 0\n"; return 0; }

    long double R = 0;
    if (argc >= 4) {
        ifstream rf(argv[3]);
        if (rf) { if (!(rf >> R)) R = 0; }
    }
    if (!(R > 0) || !isfinite((double)R)) { cout << "POINTS 0\n"; return 0; }

    long double X = d;
    long double Lw = 60.0L * X / R;
    long double P;
    if (Lw <= 60.0L) P = Lw;
    else P = min((long double)100.0L, 60.0L + logl(X / R));
    if (!(P >= 0)) P = 0;
    if (P > 100) P = 100;
    cout.setf(ios::fixed); cout << setprecision(10) << "POINTS " << (double)P << "\n";
    return 0;
}
