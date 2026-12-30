// Problem 48: sphere packing in the unit cube; radius inferred from the centres.
#include "common.h"
using namespace cc;

static double round12(long double v) {
    char buf[64];
    snprintf(buf, sizeof buf, "%.12Lf", v);
    return strtod(buf, nullptr);
}

void run(const char* inPath, const char* outPath, const char*) {
    Input in(inPath);
    long long n = in.ll();
    if (n < 1 || n > 2000000) { printf("INTERNAL: unsupported n\n"); done(0.0); }

    // stored baseline B: cubic grid radius 1/(2*ceil(n^(1/3))) (exact integer ceiling), rounded to 12 decimals
    long long c = 1;
    while (c * c * c < n) c++;
    double B = round12(1.0L / (2.0L * (long double)c));
    // stored comparison radius R = (4*sqrt(2)*n)^(-1/3) (fcc density), rounded to 12 decimals
    long double Rl = powl(4.0L * sqrtl(2.0L) * (long double)n, -1.0L / 3.0L);
    double Rr = round12(Rl);

    Reader R;
    if (!R.open(outPath)) invalid("cannot open output");
    std::vector<double> P((size_t)n * 3);
    const double TOL = 1e-12;
    for (long long i = 0; i < n * 3; i++) {
        double v;
        if (!rd_real(R, v)) invalid("missing / malformed / non-finite coordinate");
        if (v < -TOL || v > 1.0 + TOL) invalid("coordinate outside [0,1]");
        P[i] = v;
    }
    if (!R.rest_blank()) invalid("extra content after n triples");

    // radius from the centres
    double bd = 1e300;                       // min distance to the cube boundary
    for (long long i = 0; i < n; i++)
        for (int k = 0; k < 3; k++) {
            double v = P[3 * i + k];
            bd = std::min(bd, std::min(v, 1.0 - v));
        }
    double rho = bd;
    if (n >= 2) {
        std::vector<int> ord((size_t)n);
        for (int i = 0; i < n; i++) ord[i] = i;
        std::sort(ord.begin(), ord.end(), [&](int a, int b) { return P[3 * a] < P[3 * b]; });
        double best2 = 1e300;                // min squared distance
        double bestd = 1e300;
        for (long long a = 0; a < n && best2 > 0; a++) {
            const double* pa = &P[3 * (size_t)ord[a]];
            for (long long b = a + 1; b < n; b++) {
                const double* pb = &P[3 * (size_t)ord[b]];
                double dx = pb[0] - pa[0];
                if (dx >= bestd) break;      // sorted by x: no closer pair further along
                double dy = pb[1] - pa[1], dz = pb[2] - pa[2];
                double d2 = dx * dx + dy * dy + dz * dz;
                if (d2 < best2) { best2 = d2; bestd = std::sqrt(d2); }
            }
        }
        rho = std::min(rho, 0.5 * std::sqrt(best2));
    }
    printf("rho=%.15g B=%.12f R=%.12f\n", rho, B, Rr);
    double pts;
    if (Rr <= B + 1e-15) {
        pts = (rho + 1e-18 >= Rr) ? 60.0 : 0.0;
    } else {
        double L = 60.0 * std::max(0.0, (rho - B) / (Rr - B));
        if (L <= 60.0) pts = L;
        else pts = std::min(100.0, 60.0 + ln_(rho / Rr));
    }
    done(pts);
}
