#include <algorithm>
#include <cmath>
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

    bool eof_after_ws() {
        int c = next_byte();
        while (c != -1 && is_ws(c)) c = next_byte();
        return c == -1;
    }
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
    SafeReader out(fout);

    long long n_ll = 0;
    if (!in.read_ll(n_ll, 1, 1000)) fail();
    int n = static_cast<int>(n_ll);

    std::vector<int> a(n);
    for (int i = 0; i < n; ++i) {
        long long v = 0;
        if (!in.read_ll(v, 1, n)) fail();
        a[i] = static_cast<int>(v);
    }

    long long x_ll = 0, m_ll = 0;
    if (!out.read_ll(x_ll, 1, n)) fail();
    if (!out.read_ll(m_ll, 0, 230LL * n)) fail();
    int x = static_cast<int>(x_ll);
    int m = static_cast<int>(m_ll);

    for (int op = 0; op < m; ++op) {
        long long l_ll = 0, r_ll = 0, d_ll = 0;
        if (!out.read_ll(l_ll, 1, n) || !out.read_ll(r_ll, 1, n) || !out.read_ll(d_ll, 0, 1)) {
            fail();
        }
        if (r_ll < l_ll || (r_ll - l_ll + 1) != x_ll) fail();
        int l = static_cast<int>(l_ll) - 1;
        int r = static_cast<int>(r_ll) - 1;
        if (x > 1) {
            if (d_ll == 0) {
                int tmp = a[l];
                std::memmove(&a[l], &a[l + 1], static_cast<size_t>(x - 1) * sizeof(int));
                a[r] = tmp;
            } else {
                int tmp = a[r];
                std::memmove(&a[l + 1], &a[l], static_cast<size_t>(x - 1) * sizeof(int));
                a[l] = tmp;
            }
        }
    }

    if (!out.eof_after_ws()) fail();

    for (int i = 0; i < n; ++i) {
        if (a[i] != i + 1) fail();
    }

    std::fclose(fin);
    std::fclose(fout);

    double pts = 0.0;
    if (m == 0) {
        pts = 100.0;
    } else if (m_ll >= 23LL * n_ll) {
        pts = 60.0 * std::max(0.0, static_cast<double>(230LL * n_ll - m_ll) / static_cast<double>(207LL * n_ll));
    } else {
        double r = static_cast<double>(23LL * n_ll) / static_cast<double>(m_ll);
        pts = std::min(100.0, 60.0 + std::log(r));
    }
    finish(pts);
}
