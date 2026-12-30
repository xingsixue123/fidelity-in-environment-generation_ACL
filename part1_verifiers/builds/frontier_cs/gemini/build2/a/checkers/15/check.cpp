#include <algorithm>
#include <cmath>
#include <cstdio>
#include <cstdlib>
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
    if (!in.read_ll(n_ll, 3, 1000)) fail();
    int n = static_cast<int>(n_ll);

    std::vector<int> p(n);
    for (int i = 0; i < n; ++i) {
        long long v = 0;
        if (!in.read_ll(v, 1, n)) fail();
        p[i] = static_cast<int>(v);
    }

    std::vector<int> target(n);
    if (n == 3) {
        std::vector<int> alt = {p[2], p[1], p[0]};
        target = (alt < p) ? alt : p;
    } else {
        for (int i = 0; i < n; ++i) target[i] = i + 1;
    }

    long long m_ll = 0;
    if (!out.read_ll(m_ll, 0, 4LL * n)) fail();
    int m = static_cast<int>(m_ll);

    std::vector<int> cur = p;
    std::vector<int> nxt(n);

    for (int op = 0; op < m; ++op) {
        long long x_ll = 0, y_ll = 0;
        if (!out.read_ll(x_ll, 1, n - 2) || !out.read_ll(y_ll, 1, n - 2)) fail();
        if (x_ll + y_ll >= n) fail();
        int x = static_cast<int>(x_ll);
        int y = static_cast<int>(y_ll);
        int mid_len = n - x - y;

        // [Prefix(0..x-1) | Middle(x..n-y-1) | Suffix(n-y..n-1)]
        // -> [Suffix | Middle | Prefix]
        int idx = 0;
        for (int i = n - y; i < n; ++i) nxt[idx++] = cur[i];
        for (int i = x; i < x + mid_len; ++i) nxt[idx++] = cur[i];
        for (int i = 0; i < x; ++i) nxt[idx++] = cur[i];
        cur.swap(nxt);
    }

    if (!out.eof_after_ws()) fail();
    if (cur != target) fail();

    std::fclose(fin);
    std::fclose(fout);

    double pts = 0.0;
    if (m == 0) {
        pts = 100.0;
    } else if (m >= 2 * n + 1) {
        pts = 60.0 * std::max(0.0, static_cast<double>(4 * n - m) / static_cast<double>(2 * n - 1));
    } else {
        double r = static_cast<double>(2 * n + 1) / static_cast<double>(m);
        pts = std::min(100.0, 60.0 + std::log(r));
    }
    finish(pts);
}
