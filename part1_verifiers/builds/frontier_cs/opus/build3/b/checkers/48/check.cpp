// Checker for problem 48 (Sphere Packing in a Cube).
// Usage: check <input> <contestant output> <reference>
// Reference file: two reals "B R" (baseline radius, comparison radius).  If it is
// missing/unparseable, an embedded table keyed by n is used; if n is not in the
// table, B = R = 1/(2*ceil(cbrt(n))) (cubic grid) is used.
#include "checklib.h"
#include <map>
#include <utility>

using namespace std;

#ifndef GRID_THRESHOLD
#define GRID_THRESHOLD 8192   // n above this uses the cell-grid nearest-pair search
#endif

namespace {

// Embedded copy of the reference values (same as ref/<case>.ref), keyed by n.
#include "ref_table.h"

long long ceilCbrt(long long n) {
    long long k = (long long)std::cbrt((double)n);
    if (k < 1) k = 1;
    while (k * k * k < n) ++k;
    while (k > 1 && (k - 1) * (k - 1) * (k - 1) >= n) --k;
    return k;
}

// Strict-enough real parsing: anything strtod consumes completely ("standard real
// format parseable by C/C++"), finite.  Token length capped.
double readReal(chk::Reader& r, long long idx) {
    std::string t; bool tl = false;
    if (!r.token(t, 200, &tl)) chk::invalid(chk::fmt("output ended early: expected %lld more numbers", idx));
    if (tl) chk::invalid("number token too long");
    char* end = nullptr;
    errno = 0;
    double v = std::strtod(t.c_str(), &end);
    if (end == t.c_str() || *end != '\0') chk::invalid("not a real number: '" + t + "'");
    if (!std::isfinite(v)) chk::invalid("non-finite number: '" + t + "'");
    return v;
}

bool readRef(const char* path, double& B, double& R) {
    if (!path) return false;
    FILE* f = std::fopen(path, "rb");
    if (!f) return false;
    double b, r;
    int got = std::fscanf(f, "%lf %lf", &b, &r);
    std::fclose(f);
    if (got != 2 || !std::isfinite(b) || !std::isfinite(r) || b <= 0 || r <= 0) return false;
    B = b; R = r;
    return true;
}

inline double sq(double v) { return v * v; }
inline double dist2(const double* a, const double* b) {
    double dx = a[0] - b[0], dy = a[1] - b[1], dz = a[2] - b[2];
    return dx * dx + dy * dy + dz * dz;
}

}  // namespace

int main(int argc, char** argv) {
    if (argc < 3) chk::finish(0, "INTERNAL ERROR: usage: check <input> <output> [reference]");
    chk::Reader in;
    if (!in.open(argv[1], false)) chk::finish(0, "INTERNAL ERROR: cannot open input");
    long long n = in.readInt(1, 10000000, "n");

    // ---- reference values
    double B = -1, R = -1;
    const char* refSrc = "ref file";
    if (!readRef(argc >= 4 ? argv[3] : nullptr, B, R)) {
        bool found = false;
        for (const auto& e : kRefTable) if (e.n == n) { B = e.B; R = e.R; found = true; break; }
        if (found) refSrc = "embedded table";
        else { B = R = 1.0 / (2.0 * (double)ceilCbrt(n)); refSrc = "cubic-grid fallback"; }
    }

    // ---- contestant output
    chk::Reader out;
    if (!out.open(argv[2], true)) chk::invalid("cannot open contestant output");
    std::vector<double> P((size_t)n * 3);
    const double TOL = 1e-12;
    for (long long i = 0; i < 3 * n; ++i) {
        double v = readReal(out, 3 * n - i);
        if (v < -TOL || v > 1.0 + TOL)
            chk::invalid(chk::fmt("center %lld has coordinate %.17g outside [0,1]", i / 3 + 1, v));
        P[(size_t)i] = v;
    }
    out.expectEof();

    // ---- r(C) = min( 1/2 min_{i!=j} |ci-cj| , min_i dist(ci, faces) )
    double face = 1e300;
    for (long long i = 0; i < 3 * n; ++i) {
        double v = P[(size_t)i];
        face = std::min(face, std::min(v, 1.0 - v));
    }
    double best2 = 1e300;   // min squared pairwise distance found
    bool shortcutZero = false;
    if (n >= 2 && n <= GRID_THRESHOLD) {
        for (long long i = 0; i < n; ++i) {
            const double* a = &P[(size_t)i * 3];
            for (long long j = i + 1; j < n; ++j) {
                double d = dist2(a, &P[(size_t)j * 3]);
                if (d < best2) best2 = d;
            }
        }
    } else if (n > GRID_THRESHOLD) {
        // Density bound: n disjoint spheres of radius r inside the unit cube satisfy
        // n*(4/3)*pi*r^3 <= 1.  Hence if (1/2)dmin <= face, then dmin <= 2*rmax and every
        // such pair lies in adjacent cells of a grid with cell size g >= 2*rmax.
        // If no pair is that close, r(C) = face exactly (see notes).
        double rmax = std::cbrt(3.0 / (4.0 * M_PI * (double)n)) * 1.01;
        double g = 2.0 * rmax;
        long long K = (long long)std::ceil((1.0 + 2 * TOL) / g) + 1;
        if (K < 1) K = 1;
        // Pigeonhole guard against adversarial clustering: a cell holding more than k^3 points
        // contains two points at distance <= sqrt(3)*g/k < 2*Tlow, so r(C) < Tlow and the score is 0.
        double Tlow = std::min(B, R) * (1.0 - 1e-9);
        long long kk = (long long)std::floor(std::sqrt(3.0) * g / (2.0 * Tlow)) + 1;
        long long CAP = kk * kk * kk;
        auto cellOf = [&](double v) {
            long long c = (long long)std::floor((v + TOL) / g);
            if (c < 0) c = 0;
            if (c >= K) c = K - 1;
            return c;
        };
        size_t ncell = (size_t)(K * K * K);
        std::vector<int> cnt(ncell + 1, 0), order((size_t)n);
        std::vector<long long> cid((size_t)n);
        for (long long i = 0; i < n; ++i) {
            long long cx = cellOf(P[i * 3]), cy = cellOf(P[i * 3 + 1]), cz = cellOf(P[i * 3 + 2]);
            cid[i] = (cx * K + cy) * K + cz;
            cnt[(size_t)cid[i] + 1]++;
        }
        for (size_t c = 0; c < ncell; ++c) {
            if (cnt[c + 1] > CAP) { shortcutZero = true; break; }
            cnt[c + 1] += cnt[c];
        }
        if (!shortcutZero) {
            std::vector<int> pos(cnt.begin(), cnt.end() - 1);
            for (long long i = 0; i < n; ++i) order[(size_t)pos[(size_t)cid[i]]++] = (int)i;
            for (long long cx = 0; cx < K; ++cx)
                for (long long cy = 0; cy < K; ++cy)
                    for (long long cz = 0; cz < K; ++cz) {
                        size_t c = (size_t)((cx * K + cy) * K + cz);
                        for (int a = cnt[c]; a < cnt[c + 1]; ++a) {
                            const double* pa = &P[(size_t)order[a] * 3];
                            for (int b = a + 1; b < cnt[c + 1]; ++b) {
                                double d = dist2(pa, &P[(size_t)order[b] * 3]);
                                if (d < best2) best2 = d;
                            }
                            for (int dx = -1; dx <= 1; ++dx)
                                for (int dy = -1; dy <= 1; ++dy)
                                    for (int dz = -1; dz <= 1; ++dz) {
                                        // visit each unordered pair of distinct cells once
                                        if (dx < 0 || (dx == 0 && (dy < 0 || (dy == 0 && dz <= 0)))) continue;
                                        long long nx = cx + dx, ny = cy + dy, nz = cz + dz;
                                        if (nx < 0 || ny < 0 || nz < 0 || nx >= K || ny >= K || nz >= K) continue;
                                        size_t c2 = (size_t)((nx * K + ny) * K + nz);
                                        for (int b = cnt[c2]; b < cnt[c2 + 1]; ++b) {
                                            double d = dist2(pa, &P[(size_t)order[b] * 3]);
                                            if (d < best2) best2 = d;
                                        }
                                    }
                        }
                    }
        }
    }

    double rho;
    if (shortcutZero) {
        chk::finish(0.0, chk::fmt("OK (valid) but some centers are clustered so densely that r(C) < %.6g <= baseline; points 0", min(B, R)));
    }
    double halfMin = (best2 >= 1e299) ? 1e300 : 0.5 * std::sqrt(best2);
    rho = std::min(halfMin, face);

    double Pts;
    if (R <= B + 1e-15) {
        Pts = (rho + 1e-18 >= R) ? 60.0 : 0.0;
    } else {
        double Lx = 60.0 * std::max(0.0, (rho - B) / (R - B));
        Pts = chk::bandScore(Lx, rho / R);
    }
    chk::finish(Pts, chk::fmt("OK: n=%lld rho=%.17g B=%.17g R=%.17g (%s)", n, rho, B, R, refSrc));
}
