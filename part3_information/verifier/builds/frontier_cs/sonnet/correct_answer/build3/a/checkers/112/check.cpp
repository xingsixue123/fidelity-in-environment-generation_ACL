// Checker for 112 "SphereSpread": n points in the unit ball maximising the minimum pairwise distance.
// Reference file: first token = stored reference distance R (60-point level). Score uses the *actual* minimum distance.
#include "ck.h"

int main(int argc, char** argv) {
    if (argc < 3) fail("usage");
    long long n;
    {
        string in;
        if (!readFile(argv[1], in, 1 << 20)) fail("cannot read input");
        Tok t(in);
        if (!t.nextInt(n) || n < 2 || n > 100000) fail("bad input");
    }
    // reference distance
    long double R = -1;
    {
        string rs;
        if (argc >= 4 && readFile(argv[3], rs, 1 << 20)) { Tok t(rs); long double v; if (t.nextReal(v) && v > 0) R = v; }
        if (R <= 0) {
            // fallback when no reference file is present: smooth fit of the reference values computed offline
            // (c(n) = R n^(1/3) ~ 1.855 + 1.235 (n^(-1/3) - 0.1) for n >= 13) and the Tammes values for tiny n
            static const double small[13] = {0, 0, 2.0, 1.7320508, 1.6329932, 1.4142136, 1.4142136, 1.2573, 1.2147, 1.1547, 1.0911, 1.0515, 1.0515};
            double nn = (double)n, u = pow(nn, -1.0 / 3.0);
            R = n <= 12 ? small[n] : (1.855 + 1.235 * (u - 0.1)) * u;
        }
    }
    string out;
    if (!readFile(argv[2], out, 16u << 20)) fail("output unreadable or too large");
    Tok t(out);
    long double claimed;
    if (!t.nextReal(claimed)) fail("missing min_dist");
    vector<array<long double, 3>> P(n);
    for (long long i = 0; i < n; i++)
        for (int k = 0; k < 3; k++)
            if (!t.nextReal(P[i][k])) fail("missing or malformed coordinate");
    if (!t.atEnd()) fail("trailing garbage");
    for (long long i = 0; i < n; i++) {
        long double s = P[i][0] * P[i][0] + P[i][1] * P[i][1] + P[i][2] * P[i][2];
        if (!(s <= 1.0L + 1e-9L)) fail("point outside the unit ball");
    }
    long double best = 1e30L;
    for (long long i = 0; i < n; i++)
        for (long long j = i + 1; j < n; j++) {
            long double dx = P[i][0] - P[j][0], dy = P[i][1] - P[j][1], dz = P[i][2] - P[j][2];
            long double d2 = dx * dx + dy * dy + dz * dz;
            if (d2 < best) best = d2;
        }
    long double X = sqrtl(best);
    long double err = fabsl(claimed - X);
    if (!(err <= 1e-6L || err <= 1e-6L * fabsl(X))) fail("claimed min_dist does not match the placement");
    double r = (double)(X / R), P_;
    double L = 60.0 * r;
    if (L <= 60.0) P_ = L;
    else P_ = min(100.0, 60.0 + log(r));
    char msg[160]; snprintf(msg, sizeof msg, "ok n=%lld X=%.9Lf R=%.9Lf", n, X, R);
    emit(P_, msg);
}
