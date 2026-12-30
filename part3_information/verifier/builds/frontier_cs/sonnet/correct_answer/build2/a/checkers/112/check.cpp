// Checker for problem 112 (SphereSpread): n points in the unit ball maximising the minimum pairwise distance.
// usage: check <input> <output> <reference>   (reference file: one real number R = stored reference distance)
#include "reader.h"
using namespace std;

int main(int argc, char** argv) {
    if (argc < 3) { emit_points(0); return 0; }
    try {
        Reader in(argv[1]);
        long long n;
        if (!in.readInt(n) || n < 2 || n > 100000) { puts("bad input"); emit_points(0); return 0; }
        // reference distance
        double R = -1;
        if (argc >= 4) {
            Reader rf(argv[3], 1 << 16);
            double v;
            if (rf.opened() && rf.readDouble(v) && v > 0) R = v;
        }
        if (R <= 0) { // fallback: density-0.6 estimate for packing n balls of radius d/2 into a ball of radius 1+d/2
            double q = cbrt(0.6 / (double)n); // (d/2)/(1+d/2)
            R = min(2.0, 2 * q / (1 - q));
        }
        Reader out(argv[2], 1 << 24);
        if (!out.opened()) { puts("cannot open output"); emit_points(0); return 0; }
        double claimed;
        if (!out.readDouble(claimed)) { puts("missing min_dist"); emit_points(0); return 0; }
        vector<array<long double, 3>> p(n);
        for (long long i = 0; i < n; i++)
            for (int k = 0; k < 3; k++) {
                double v;
                if (!out.readDouble(v)) { puts("missing or malformed coordinate"); emit_points(0); return 0; }
                p[i][k] = v;
            }
        if (!out.atEOF()) { puts("trailing garbage"); emit_points(0); return 0; }
        if (out.overflow) { puts("output too large"); emit_points(0); return 0; }
        for (long long i = 0; i < n; i++) {
            long double s = p[i][0] * p[i][0] + p[i][1] * p[i][1] + p[i][2] * p[i][2];
            if (!(s <= 1.0L + 1e-9L)) { printf("point %lld outside the unit sphere (r^2=%.12Lf)\n", i + 1, s); emit_points(0); return 0; }
        }
        long double best = 1e30L;
        for (long long i = 0; i < n; i++)
            for (long long j = i + 1; j < n; j++) {
                long double a = p[i][0] - p[j][0], b = p[i][1] - p[j][1], c = p[i][2] - p[j][2];
                long double s = a * a + b * b + c * c;
                if (s < best) best = s;
            }
        double X = (double)sqrtl(best);
        if (fabs(claimed - X) > 1e-6 * max(1.0, fabs(X))) {
            printf("claimed min_dist %.9f differs from actual %.9f\n", claimed, X); emit_points(0); return 0;
        }
        printf("n=%lld X=%.9f R=%.9f\n", n, X, R);
        if (!(X > 0)) { emit_points(0); return 0; }
        double L = 60.0 * X / R, P;
        if (L <= 60) P = L; else P = min(100.0, 60 + log(X / R));
        emit_points(P);
    } catch (...) {
        emit_points(0);
    }
    return 0;
}
