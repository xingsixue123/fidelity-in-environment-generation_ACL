#include <algorithm>
#include <cerrno>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <fstream>
#include <limits>
#include <string>
#include <vector>

namespace {

void finish(double pts) {
    if (!std::isfinite(pts) || pts <= 0.0) {
        std::printf("POINTS 0\n");
    } else if (pts >= 100.0) {
        std::printf("POINTS 100\n");
    } else {
        std::printf("POINTS %.10f\n", pts);
    }
    std::exit(0);
}

class FastTokenScanner {
public:
    explicit FastTokenScanner(const char* path) {
        fp_ = std::fopen(path, "rb");
    }
    ~FastTokenScanner() {
        if (fp_) std::fclose(fp_);
    }
    bool ok() const { return fp_ != nullptr; }

    bool read_double(double& out) {
        int c = skip_ws();
        if (c == EOF) return false;
        char tok[128];
        int n = 0;
        while (c != EOF && !is_ws(c)) {
            if (n >= 120) return false;
            // Reject hex floats, nan, inf, and non-printable chars.
            if (!((c >= '0' && c <= '9') || c == '.' || c == '+' || c == '-' || c == 'e' || c == 'E')) {
                return false;
            }
            tok[n++] = static_cast<char>(c);
            c = next_char();
        }
        tok[n] = '\0';
        char* endptr = nullptr;
        errno = 0;
        double val = std::strtod(tok, &endptr);
        if (endptr != tok + n) return false;
        if (!std::isfinite(val)) return false;
        // ERANGE on underflow (val == 0) is fine; overflow gives HUGE_VAL (already caught by !isfinite).
        out = val;
        return true;
    }

    bool expect_eof() {
        return skip_ws() == EOF;
    }

private:
    static bool is_ws(int c) {
        return c == ' ' || c == '\n' || c == '\r' || c == '\t' || c == '\v' || c == '\f';
    }
    int next_char() {
        if (pos_ >= len_) {
            len_ = std::fread(buf_, 1, sizeof(buf_), fp_);
            pos_ = 0;
            if (len_ == 0) return EOF;
        }
        return static_cast<unsigned char>(buf_[pos_++]);
    }
    int skip_ws() {
        int c = next_char();
        while (c != EOF && is_ws(c)) c = next_char();
        return c;
    }

    FILE* fp_ = nullptr;
    char buf_[65536];
    size_t pos_ = 0;
    size_t len_ = 0;
};

// Fallback FCC lattice distance if no reference file is provided.
double fallback_reference(int n) {
    if (n == 2) return 2.0;
    if (n == 3) return std::sqrt(3.0);
    if (n == 4) return std::sqrt(8.0 / 3.0);
    // Construct a deterministic centered FCC lattice inside unit ball and compute exact min distance.
    int bound = static_cast<int>(std::ceil(std::cbrt(static_cast<double>(n) * 3.0))) + 3;
    std::vector<double> r2s;
    r2s.reserve(static_cast<size_t>((2 * bound + 1) * (2 * bound + 1) * (2 * bound + 1) / 2));
    for (int x = -bound; x <= bound; ++x) {
        for (int y = -bound; y <= bound; ++y) {
            for (int z = -bound; z <= bound; ++z) {
                if (((x + y + z) & 1) == 0) {
                    double dx = x - 0.123;
                    double dy = y - 0.234;
                    double dz = z - 0.345;
                    r2s.push_back(dx * dx + dy * dy + dz * dz);
                }
            }
        }
    }
    std::nth_element(r2s.begin(), r2s.begin() + (n - 1), r2s.end());
    double rmax = std::sqrt(r2s[n - 1]);
    return std::sqrt(2.0) / rmax;
}

}  // namespace

int main(int argc, char** argv) {
    if (argc < 3) finish(0.0);

    std::ifstream fin(argv[1]);
    if (!fin) finish(0.0);
    int n = 0;
    if (!(fin >> n) || n < 2 || n > 1000) finish(0.0);

    double R = -1.0;
    if (argc >= 4) {
        std::ifstream fref(argv[3]);
        double val = 0.0;
        if (fref && (fref >> val) && std::isfinite(val) && val > 0.0) {
            R = val;
        }
    }
    if (!(R > 0.0)) {
        R = fallback_reference(n);
    }

    FastTokenScanner fout(argv[2]);
    if (!fout.ok()) finish(0.0);

    double claimed_min_dist = 0.0;
    if (!fout.read_double(claimed_min_dist) || claimed_min_dist < 0.0) finish(0.0);

    struct Pt {
        double x, y, z;
    };
    std::vector<Pt> pts(n);
    for (int i = 0; i < n; ++i) {
        if (!fout.read_double(pts[i].x) || !fout.read_double(pts[i].y) || !fout.read_double(pts[i].z)) {
            finish(0.0);
        }
        // Check point lies within or on the unit sphere with tolerance 1e-9.
        long double lx = pts[i].x, ly = pts[i].y, lz = pts[i].z;
        long double r = std::sqrt(lx * lx + ly * ly + lz * lz);
        if (!std::isfinite(r) || r > 1.0L + 1e-9L) {
            finish(0.0);
        }
    }

    if (!fout.expect_eof()) finish(0.0);

    // Compute exact minimum pairwise distance.
    long double min_d2 = std::numeric_limits<long double>::infinity();
    for (int i = 0; i < n; ++i) {
        long double xi = pts[i].x, yi = pts[i].y, zi = pts[i].z;
        for (int j = i + 1; j < n; ++j) {
            long double dx = xi - pts[j].x;
            long double dy = yi - pts[j].y;
            long double dz = zi - pts[j].z;
            long double d2 = dx * dx + dy * dy + dz * dz;
            if (d2 < min_d2) min_d2 = d2;
        }
    }
    double actual = static_cast<double>(std::sqrt(min_d2));
    if (!std::isfinite(actual) || actual < 0.0) finish(0.0);

    // Verify claimed min_dist matches actual within absolute or relative error 1e-6.
    double tol = 1e-6 * std::max(1.0, actual);
    if (std::fabs(claimed_min_dist - actual) > tol) {
        finish(0.0);
    }

    // Scoring:
    // X = actual (verified against claimed_min_dist within tolerance), R > 0 stored reference.
    // L = 60 * X / R; P = L if L <= 60 else min(100, 60 + ln(X / R)).
    double X = actual;
    if (X <= 0.0) {
        finish(0.0);
    }
    if (X <= R) {
        finish(60.0 * (X / R));
    } else {
        double ratio = X / R;
        finish(std::min(100.0, 60.0 + std::log(ratio)));
    }
}
