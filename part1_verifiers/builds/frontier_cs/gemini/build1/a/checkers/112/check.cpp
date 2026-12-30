#include <algorithm>
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <limits>
#include <vector>

namespace {

[[noreturn]] void finish(double pts) {
    if (!std::isfinite(pts) || pts < 0.0) pts = 0.0;
    if (pts > 100.0) pts = 100.0;
    if (pts == 0.0) {
        std::puts("POINTS 0");
    } else if (pts == 100.0) {
        std::puts("POINTS 100");
    } else {
        std::printf("POINTS %.10f\n", pts);
    }
    std::exit(0);
}

class FastReader {
public:
    explicit FastReader(const char* path, size_t max_bytes = 0)
        : max_bytes_(max_bytes) {
        fp_ = std::fopen(path, "rb");
    }
    ~FastReader() {
        if (fp_) std::fclose(fp_);
    }
    bool ok() const { return fp_ != nullptr; }

    int next_char() {
        if (pos_ >= len_) {
            if (!fp_ || limit_exceeded_) return EOF;
            len_ = std::fread(buf_, 1, sizeof(buf_), fp_);
            pos_ = 0;
            if (len_ == 0) return EOF;
            total_bytes_ += len_;
            if (max_bytes_ > 0 && total_bytes_ > max_bytes_) {
                limit_exceeded_ = true;
                return EOF;
            }
        }
        return static_cast<unsigned char>(buf_[pos_++]);
    }

    static bool is_ws(int c) {
        return c == ' ' || c == '\t' || c == '\n' || c == '\r' || c == '\v' || c == '\f';
    }

    bool read_ll(long long& out) {
        int c = next_char();
        while (c != EOF && is_ws(c)) c = next_char();
        if (c == EOF) return false;

        bool neg = false;
        if (c == '-') {
            neg = true;
            c = next_char();
            if (c == EOF || c < '0' || c > '9') return false;
        }
        if (c < '0' || c > '9') return false;

        unsigned long long val = 0;
        const unsigned long long lim =
            neg ? (static_cast<unsigned long long>(std::numeric_limits<long long>::max()) + 1ULL)
                : static_cast<unsigned long long>(std::numeric_limits<long long>::max());
        int digits = 0;
        while (c != EOF && !is_ws(c)) {
            if (c < '0' || c > '9') return false;
            int d = c - '0';
            if (val > (lim - static_cast<unsigned long long>(d)) / 10ULL) return false;
            val = val * 10ULL + static_cast<unsigned long long>(d);
            if (++digits > 32) return false;
            c = next_char();
        }
        if (limit_exceeded_) return false;
        if (neg) {
            if (val == static_cast<unsigned long long>(std::numeric_limits<long long>::max()) + 1ULL) {
                out = std::numeric_limits<long long>::min();
            } else {
                out = -static_cast<long long>(val);
            }
        } else {
            out = static_cast<long long>(val);
        }
        return true;
    }

    bool read_ld(long double& out) {
        int c = next_char();
        while (c != EOF && is_ws(c)) c = next_char();
        if (c == EOF) return false;

        char tok[128];
        int len = 0;
        while (c != EOF && !is_ws(c)) {
            if (len >= 127) return false;
            // Reject hex floats and non-numeric identifiers (nan, inf).
            if (!((c >= '0' && c <= '9') || c == '+' || c == '-' || c == '.' || c == 'e' || c == 'E')) {
                return false;
            }
            tok[len++] = static_cast<char>(c);
            c = next_char();
        }
        if (limit_exceeded_ || len == 0) return false;
        tok[len] = '\0';

        char* end = nullptr;
        long double val = std::strtold(tok, &end);
        if (end != tok + len || !std::isfinite(val)) return false;
        out = val;
        return true;
    }

    bool has_more_tokens() {
        int c = next_char();
        while (c != EOF && is_ws(c)) c = next_char();
        return c != EOF || limit_exceeded_;
    }

private:
    FILE* fp_ = nullptr;
    char buf_[1 << 16];
    size_t pos_ = 0;
    size_t len_ = 0;
    size_t total_bytes_ = 0;
    size_t max_bytes_ = 0;
    bool limit_exceeded_ = false;
};

// Fallback reference distance if reference file is empty or missing.
static double fallback_reference_dist(int n) {
    if (n == 2) return 2.0;
    if (n == 3) return std::sqrt(3.0);
    if (n == 4) return std::sqrt(8.0 / 3.0);
    // Quick FCC lattice packing inside unit ball.
    int R = static_cast<int>(std::cbrt(n * 3.0)) + 4;
    double best_d = 0.0;
    const double shifts[4][3] = {
        {0.0, 0.0, 0.0},
        {0.5, 0.5, 0.5},
        {0.5, 0.0, 0.0},
        {0.25, 0.25, 0.25},
    };
    std::vector<double> r2s;
    r2s.reserve(static_cast<size_t>((2 * R + 1) * (2 * R + 1) * (2 * R + 1) / 2 + 64));
    for (int s = 0; s < 4; ++s) {
        r2s.clear();
        for (int i = -R; i <= R; ++i) {
            for (int j = -R; j <= R; ++j) {
                for (int k = -R; k <= R; ++k) {
                    if (((i + j + k) & 1) != 0) continue;
                    double x = i - shifts[s][0];
                    double y = j - shifts[s][1];
                    double z = k - shifts[s][2];
                    r2s.push_back(x * x + y * y + z * z);
                }
            }
        }
        std::nth_element(r2s.begin(), r2s.begin() + (n - 1), r2s.end());
        double max_r = std::sqrt(r2s[n - 1]);
        if (max_r > 0.0) {
            best_d = std::max(best_d, std::sqrt(2.0) / max_r);
        }
    }
    return best_d;
}

}  // namespace

int main(int argc, char** argv) {
    if (argc < 3) finish(0.0);

    FastReader in(argv[1]);
    if (!in.ok()) finish(0.0);

    // Max valid output: 1 + 3000 floats -> ~100KB. Cap at 16MB.
    FastReader out(argv[2], 16ULL << 20);
    if (!out.ok()) finish(0.0);

    long long n_ll = 0;
    if (!in.read_ll(n_ll) || n_ll < 2 || n_ll > 1000) finish(0.0);
    int n = static_cast<int>(n_ll);

    long double claimed = 0.0L;
    if (!out.read_ld(claimed) || claimed < 0.0L) finish(0.0);

    struct Pt {
        long double x, y, z;
    };
    std::vector<Pt> pts(n);
    for (int i = 0; i < n; ++i) {
        long double x = 0.0L, y = 0.0L, z = 0.0L;
        if (!out.read_ld(x) || !out.read_ld(y) || !out.read_ld(z)) finish(0.0);
        // Guard against overflow before squaring.
        if (std::fabs(x) > 2.0L || std::fabs(y) > 2.0L || std::fabs(z) > 2.0L) finish(0.0);
        long double r = std::sqrt(x * x + y * y + z * z);
        if (r > 1.0L + 1e-9L) finish(0.0);
        pts[i] = {x, y, z};
    }

    if (out.has_more_tokens()) finish(0.0);

    // Compute exact actual minimum pairwise distance.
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
    long double actual_min = std::sqrt(min_d2);

    // Check claimed vs actual_min within abs/rel error 10^-6.
    long double tol = 1e-6L * std::max(1.0L, actual_min);
    if (std::fabs(claimed - actual_min) > tol) finish(0.0);

    // Load stored reference distance R > 0 from reference file (or fallback).
    double R = 0.0;
    if (argc >= 4) {
        FastReader ref(argv[3], 1ULL << 20);
        long double ref_val = 0.0L;
        if (ref.ok() && ref.read_ld(ref_val) && ref_val > 0.0L) {
            R = static_cast<double>(ref_val);
        }
    }
    if (!(R > 0.0) || !std::isfinite(R)) {
        R = fallback_reference_dist(n);
    }

    double X = static_cast<double>(actual_min);
    if (X <= 0.0) finish(0.0);

    double L_val = 60.0 * (X / R);
    if (L_val <= 60.0) {
        finish(L_val);
    } else {
        double P = std::min(100.0, 60.0 + std::log(X / R));
        finish(P);
    }
}
