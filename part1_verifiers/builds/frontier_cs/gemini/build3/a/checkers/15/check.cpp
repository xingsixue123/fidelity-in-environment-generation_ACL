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
        int c = skip_ws();
        return c == EOF;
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
    if (!fin.read_ll(n_ll) || n_ll < 3 || n_ll > 1000) finish(0.0);
    const int n = static_cast<int>(n_ll);

    std::vector<int> p(n);
    for (int i = 0; i < n; ++i) {
        long long v = 0;
        if (!fin.read_ll(v) || v < 1 || v > n) finish(0.0);
        p[i] = static_cast<int>(v);
    }

    // Determine lexicographically smallest permutation reachable in <= 4n operations.
    // For n == 3, only (x=1, y=1) is legal, swapping p[0] and p[2].
    // For n >= 4, all permutations can be sorted to [1, 2, ..., n] within <= 4n operations.
    std::vector<int> target(n);
    if (n == 3) {
        std::vector<int> swapped = {p[2], p[1], p[0]};
        target = std::min(p, swapped);
    } else {
        for (int i = 0; i < n; ++i) target[i] = i + 1;
    }

    long long m_ll = 0;
    if (!fout.read_ll(m_ll) || m_ll < 0 || m_ll > 4LL * n) finish(0.0);
    const int m = static_cast<int>(m_ll);

    std::vector<int> cur = p;
    std::vector<int> nxt(n);
    for (int op = 0; op < m; ++op) {
        long long x_ll = 0, y_ll = 0;
        if (!fout.read_ll(x_ll) || !fout.read_ll(y_ll)) finish(0.0);
        if (x_ll <= 0 || y_ll <= 0 || x_ll + y_ll >= n) finish(0.0);
        int x = static_cast<int>(x_ll);
        int y = static_cast<int>(y_ll);
        int mid = n - x - y;
        // [Prefix (0..x-1) | Middle (x..x+mid-1) | Suffix (n-y..n-1)]
        // -> [Suffix | Middle | Prefix]
        std::memcpy(nxt.data(), cur.data() + (n - y), static_cast<size_t>(y) * sizeof(int));
        std::memcpy(nxt.data() + y, cur.data() + x, static_cast<size_t>(mid) * sizeof(int));
        std::memcpy(nxt.data() + y + mid, cur.data(), static_cast<size_t>(x) * sizeof(int));
        cur.swap(nxt);
    }

    if (!fout.expect_eof()) finish(0.0);
    if (cur != target) finish(0.0);

    const long long a = 2LL * n + 1;
    if (m == 0) {
        finish(100.0);
    } else if (m >= a) {
        double pts = 60.0 * std::max(0.0, static_cast<double>(4LL * n - m) / static_cast<double>(2LL * n - 1));
        finish(pts);
    } else {
        double ratio = static_cast<double>(a) / static_cast<double>(m);
        double pts = std::min(100.0, 60.0 + std::log(ratio));
        finish(pts);
    }
}
