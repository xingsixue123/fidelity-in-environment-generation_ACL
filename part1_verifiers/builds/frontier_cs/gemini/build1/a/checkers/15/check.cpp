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

}  // namespace

int main(int argc, char** argv) {
    if (argc < 3) finish(0.0);

    FastReader in(argv[1]);
    if (!in.ok()) finish(0.0);

    // Max valid output: m <= 4000 pairs of ints -> ~50KB. Cap at 16MB.
    FastReader out(argv[2], 16ULL << 20);
    if (!out.ok()) finish(0.0);

    long long n_ll = 0;
    if (!in.read_ll(n_ll) || n_ll < 3 || n_ll > 1000) finish(0.0);
    int n = static_cast<int>(n_ll);

    std::vector<int> p(n);
    for (int i = 0; i < n; ++i) {
        long long v = 0;
        if (!in.read_ll(v) || v < 1 || v > n) finish(0.0);
        p[i] = static_cast<int>(v);
    }

    // Target lexicographically smallest reachable permutation in <= 4n operations:
    // - For n >= 4, every permutation can reach [1, 2, ..., n] within 4n operations.
    // - For n == 3, only (x=1, y=1) is valid, swapping p[0] and p[2] and keeping p[1] fixed.
    std::vector<int> target(n);
    if (n == 3) {
        if (p[0] < p[2]) {
            target = p;
        } else {
            target = {p[2], p[1], p[0]};
        }
    } else {
        for (int i = 0; i < n; ++i) target[i] = i + 1;
    }

    long long m_ll = 0;
    if (!out.read_ll(m_ll) || m_ll < 0 || m_ll > 4LL * n) finish(0.0);
    int m = static_cast<int>(m_ll);

    std::vector<int> tmp(n);
    for (int op = 0; op < m; ++op) {
        long long x_ll = 0, y_ll = 0;
        if (!out.read_ll(x_ll) || !out.read_ll(y_ll)) finish(0.0);
        if (x_ll <= 0 || y_ll <= 0 || x_ll + y_ll >= n) finish(0.0);
        int x = static_cast<int>(x_ll);
        int y = static_cast<int>(y_ll);
        int mid = n - x - y;
        // [Prefix(x) | Middle(mid) | Suffix(y)] -> [Suffix(y) | Middle(mid) | Prefix(x)]
        std::memcpy(tmp.data(), p.data() + x + mid, sizeof(int) * y);
        std::memcpy(tmp.data() + y, p.data() + x, sizeof(int) * mid);
        std::memcpy(tmp.data() + y + mid, p.data(), sizeof(int) * x);
        p.swap(tmp);
    }

    if (out.has_more_tokens()) finish(0.0);

    if (p != target) finish(0.0);

    if (m == 0) finish(100.0);

    int a_int = 2 * n + 1;
    if (m >= a_int) {
        double L_val = 60.0 * std::max(0.0, static_cast<double>(4 * n - m) / static_cast<double>(2 * n - 1));
        finish(L_val);
    } else {
        double P = std::min(100.0, 60.0 + std::log(static_cast<double>(a_int) / static_cast<double>(m)));
        finish(P);
    }
}
