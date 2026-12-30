#include <algorithm>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <limits>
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

class FastScanner {
public:
    explicit FastScanner(const char* path) {
        fp_ = std::fopen(path, "rb");
    }
    ~FastScanner() {
        if (fp_) std::fclose(fp_);
    }
    bool ok() const { return fp_ != nullptr; }

    bool read_ll(long long& out) {
        int c = skip_ws();
        if (c == EOF) return false;
        bool neg = false;
        if (c == '-') {
            neg = true;
            c = next_char();
        }
        if (c < '0' || c > '9') return false;
        unsigned long long val = 0;
        int digits = 0;
        constexpr unsigned long long kMaxPos = static_cast<unsigned long long>(std::numeric_limits<long long>::max());
        constexpr unsigned long long kMaxNeg = kMaxPos + 1ULL;
        const unsigned long long lim = neg ? kMaxNeg : kMaxPos;
        while (c >= '0' && c <= '9') {
            if (++digits > 32) return false;
            unsigned long long d = static_cast<unsigned long long>(c - '0');
            if (val > (lim - d) / 10ULL) return false;
            val = val * 10ULL + d;
            c = next_char();
        }
        if (c != EOF && !is_ws(c)) return false;
        if (neg) {
            if (val == kMaxNeg) out = std::numeric_limits<long long>::min();
            else out = -static_cast<long long>(val);
        } else {
            out = static_cast<long long>(val);
        }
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

}  // namespace

int main(int argc, char** argv) {
    if (argc < 3) finish(0.0);

    FastScanner fin(argv[1]);
    FastScanner fout(argv[2]);
    if (!fin.ok() || !fout.ok()) finish(0.0);

    long long n_ll = 0;
    if (!fin.read_ll(n_ll) || n_ll < 1 || n_ll > 1000) finish(0.0);
    const int n = static_cast<int>(n_ll);

    std::vector<int> a(n);
    for (int i = 0; i < n; ++i) {
        long long v = 0;
        if (!fin.read_ll(v) || v < 1 || v > n) finish(0.0);
        a[i] = static_cast<int>(v);
    }

    long long x_ll = 0, m_ll = 0;
    if (!fout.read_ll(x_ll) || !fout.read_ll(m_ll)) finish(0.0);
    if (x_ll < 1 || x_ll > n) finish(0.0);
    if (m_ll < 0 || m_ll > 230LL * n) finish(0.0);

    const int x = static_cast<int>(x_ll);
    const long long m = m_ll;

    for (long long op = 0; op < m; ++op) {
        long long l_ll = 0, r_ll = 0, d_ll = 0;
        if (!fout.read_ll(l_ll) || !fout.read_ll(r_ll) || !fout.read_ll(d_ll)) finish(0.0);
        if (l_ll < 1 || r_ll > n || l_ll > r_ll || (r_ll - l_ll + 1) != x) finish(0.0);
        if (d_ll != 0 && d_ll != 1) finish(0.0);

        if (x > 1) {
            int l = static_cast<int>(l_ll - 1);
            int r = static_cast<int>(r_ll - 1);
            if (d_ll == 0) {
                // Left cyclic shift by 1: a[l] moves to a[r]
                int tmp = a[l];
                std::memmove(&a[l], &a[l + 1], static_cast<size_t>(x - 1) * sizeof(int));
                a[r] = tmp;
            } else {
                // Right cyclic shift by 1: a[r] moves to a[l]
                int tmp = a[r];
                std::memmove(&a[l + 1], &a[l], static_cast<size_t>(x - 1) * sizeof(int));
                a[l] = tmp;
            }
        }
    }

    if (!fout.expect_eof()) finish(0.0);

    for (int i = 0; i < n; ++i) {
        if (a[i] != i + 1) finish(0.0);
    }

    // Scoring: T = m, a = 23*n, P_low = 60 * max(0, (230*n - T) / (207*n)).
    if (m == 0) {
        finish(100.0);
    }
    const long long a_ref = 23LL * n;
    if (m >= a_ref) {
        double p_low = 60.0 * std::max(0.0, static_cast<double>(230LL * n - m) / static_cast<double>(207LL * n));
        finish(p_low);
    } else {
        double r = static_cast<double>(a_ref) / static_cast<double>(m);
        finish(std::min(100.0, 60.0 + std::log(r)));
    }
}
