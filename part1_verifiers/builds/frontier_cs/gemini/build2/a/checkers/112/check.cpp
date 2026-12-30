#include <algorithm>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <limits>
#include <vector>

namespace {

void fail() {
    std::printf("POINTS 0\n");
    std::exit(0);
}

void finish(double pts) {
    if (!std::isfinite(pts)) pts = 0.0;
    if (pts < 0.0) pts = 0.0;
    if (pts > 100.0) pts = 100.0;
    std::printf("POINTS %.10f\n", pts);
    std::exit(0);
}

class SafeReader {
    std::FILE* fp_;
    static constexpr size_t BUF_SZ = 1 << 16;
    unsigned char buf_[BUF_SZ];
    size_t pos_ = 0, len_ = 0;

    int next_byte() {
        if (pos_ >= len_) {
            len_ = std::fread(buf_, 1, BUF_SZ, fp_);
            pos_ = 0;
            if (len_ == 0) return -1;
        }
        return buf_[pos_++];
    }

    static bool is_ws(int c) {
        return c == ' ' || c == '\n' || c == '\r' || c == '\t' || c == '\v' || c == '\f';
    }

public:
    explicit SafeReader(std::FILE* fp) : fp_(fp) {}

    bool read_ll(long long& out, long long lo, long long hi) {
        int c = next_byte();
        while (c != -1 && is_ws(c)) c = next_byte();
        if (c == -1) return false;

        char tok[32];
        int tlen = 0;
        while (c != -1 && !is_ws(c)) {
            if (c == 0 || tlen >= 30) return false;
            tok[tlen++] = static_cast<char>(c);
            c = next_byte();
        }
        tok[tlen] = '\0';

        int i = 0;
        bool neg = false;
        if (tok[0] == '-') {
            neg = true;
            i = 1;
        }
        if (i >= tlen) return false;

        unsigned long long val = 0;
        const unsigned long long limit =
            neg ? (static_cast<unsigned long long>(std::numeric_limits<long long>::max()) + 1ULL)
                : static_cast<unsigned long long>(std::numeric_limits<long long>::max());

        for (; i < tlen; ++i) {
            if (tok[i] < '0' || tok[i] > '9') return false;
            unsigned long long d = static_cast<unsigned long long>(tok[i] - '0');
            if (val > (limit - d) / 10ULL) return false;
            val = val * 10ULL + d;
        }

        long long sval;
        if (neg) {
            if (val == static_cast<unsigned long long>(std::numeric_limits<long long>::max()) + 1ULL) {
                sval = std::numeric_limits<long long>::min();
            } else {
                sval = -static_cast<long long>(val);
            }
        } else {
            sval = static_cast<long long>(val);
        }
        if (sval < lo || sval > hi) return false;
        out = sval;
        return true;
    }

    bool read_ld(long double& out) {
        int c = next_byte();
        while (c != -1 && is_ws(c)) c = next_byte();
        if (c == -1) return false;

        char tok[80];
        int tlen = 0;
        while (c != -1 && !is_ws(c)) {
            if (c == 0 || tlen >= 72) return false;
            tok[tlen++] = static_cast<char>(c);
            c = next_byte();
        }
        tok[tlen] = '\0';

        // Strictly validate decimal floating-point syntax (reject hex floats, nan, inf).
        int i = 0;
        if (tok[i] == '+' || tok[i] == '-') i++;
        bool has_digit = false;
        while (i < tlen && tok[i] >= '0' && tok[i] <= '9') {
            has_digit = true;
            i++;
        }
        if (i < tlen && tok[i] == '.') {
            i++;
            while (i < tlen && tok[i] >= '0' && tok[i] <= '9') {
                has_digit = true;
                i++;
            }
        }
        if (!has_digit) return false;
        if (i < tlen && (tok[i] == 'e' || tok[i] == 'E')) {
            i++;
            if (i < tlen && (tok[i] == '+' || tok[i] == '-')) i++;
            bool exp_digit = false;
            while (i < tlen && tok[i] >= '0' && tok[i] <= '9') {
                exp_digit = true;
                i++;
            }
            if (!exp_digit) return false;
        }
        if (i != tlen) return false;

        char* endp = nullptr;
        long double val = std::strtold(tok, &endp);
        if (endp != tok + tlen || !std::isfinite(val)) return false;
        out = val;
        return true;
    }

    bool eof_after_ws() {
        int c = next_byte();
        while (c != -1 && is_ws(c)) c = next_byte();
        return c == -1;
    }
};

// Fast fallback reference distance if no reference file is supplied (e.g., unseen n).
long double fallback_ref_distance(int n) {
    if (n <= 2) return 2.0L;
    if (n == 3) return std::sqrt(3.0L);
    if (n == 4) return std::sqrt(8.0L / 3.0L);
    const double s2 = std::sqrt(2.0);
    std::vector<double> d2;
    d2.reserve(4000);
    int R = 14;
    for (int i = -R; i <= R; ++i) {
        for (int j = -R; j <= R; ++j) {
            for (int k = -R; k <= R; ++k) {
                if (((i + j + k) & 1) == 0) {
                    double x = i / s2, y = j / s2, z = k / s2;
                    d2.push_back(x * x + y * y + z * z);
                }
            }
        }
    }
    std::nth_element(d2.begin(), d2.begin() + n - 1, d2.end());
    double rmax = std::sqrt(d2[n - 1]);
    return static_cast<long double>(1.0 / rmax);
}

struct Pt {
    long double x, y, z;
};

} // namespace

int main(int argc, char** argv) {
    if (argc < 3) fail();

    std::FILE* fin = std::fopen(argv[1], "rb");
    std::FILE* fout = std::fopen(argv[2], "rb");
    if (!fin || !fout) {
        if (fin) std::fclose(fin);
        if (fout) std::fclose(fout);
        fail();
    }

    SafeReader in(fin);
    long long n_ll = 0;
    if (!in.read_ll(n_ll, 2, 1000)) fail();
    int n = static_cast<int>(n_ll);
    std::fclose(fin);

    long double ref_R = 0.0L;
    bool have_ref = false;
    if (argc >= 4) {
        std::FILE* fref = std::fopen(argv[3], "rb");
        if (fref) {
            SafeReader rr(fref);
            long double tmp = 0.0L;
            if (rr.read_ld(tmp) && tmp > 0.0L) {
                ref_R = tmp;
                have_ref = true;
            }
            std::fclose(fref);
        }
    }
    if (!have_ref) {
        ref_R = fallback_ref_distance(n);
    }

    SafeReader out(fout);
    long double claimed = 0.0L;
    if (!out.read_ld(claimed) || claimed < 0.0L) fail();

    std::vector<Pt> pts(n);
    for (int i = 0; i < n; ++i) {
        if (!out.read_ld(pts[i].x) || !out.read_ld(pts[i].y) || !out.read_ld(pts[i].z)) {
            fail();
        }
        // Prevent overflow before squaring and verify point lies within/on unit sphere (tol 1e-9).
        if (std::fabs(pts[i].x) > 2.0L || std::fabs(pts[i].y) > 2.0L || std::fabs(pts[i].z) > 2.0L) {
            fail();
        }
        long double norm = std::sqrt(pts[i].x * pts[i].x + pts[i].y * pts[i].y + pts[i].z * pts[i].z);
        if (norm > 1.0L + 1e-9L) fail();
    }
    if (!out.eof_after_ws()) fail();
    std::fclose(fout);

    long double best_d2 = std::numeric_limits<long double>::infinity();
    for (int i = 0; i < n; ++i) {
        long double xi = pts[i].x, yi = pts[i].y, zi = pts[i].z;
        for (int j = i + 1; j < n; ++j) {
            long double dx = xi - pts[j].x;
            long double dy = yi - pts[j].y;
            long double dz = zi - pts[j].z;
            long double d2 = dx * dx + dy * dy + dz * dz;
            if (d2 < best_d2) best_d2 = d2;
        }
    }
    long double actual = std::sqrt(best_d2);

    // Check claimed min_dist matches actual within 1e-6 (absolute or relative).
    long double tol = 1e-6L * std::max(1.0L, actual);
    if (std::fabs(claimed - actual) > tol) fail();

    double X = static_cast<double>(actual);
    double R = static_cast<double>(ref_R);

    double score = 0.0;
    if (X <= 0.0) {
        score = 0.0;
    } else if (X <= R) {
        score = std::max(0.0, 60.0 * (X / R));
    } else {
        score = std::min(100.0, 60.0 + std::log(X / R));
    }
    finish(score);
}
