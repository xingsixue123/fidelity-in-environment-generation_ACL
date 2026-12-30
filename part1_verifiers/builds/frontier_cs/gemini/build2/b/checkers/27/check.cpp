#include <algorithm>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <limits>
#include <string>
#include <vector>

namespace {

class FastReader {
public:
    explicit FastReader(const char* path, uint64_t max_bytes = 128ULL * 1024 * 1024)
        : max_bytes_(max_bytes) {
        fp_ = std::fopen(path, "rb");
    }
    ~FastReader() {
        if (fp_) std::fclose(fp_);
    }
    bool ok() const { return fp_ != nullptr; }

    bool read_token(std::string& out, size_t max_len = 4096) {
        out.clear();
        int c = next_char();
        while (c != EOF && is_ws(c)) {
            c = next_char();
        }
        if (c == EOF || limit_hit_) return false;
        while (c != EOF && !is_ws(c)) {
            if (c == '\0' || out.size() >= max_len) {
                limit_hit_ = true;
                return false;
            }
            out.push_back(static_cast<char>(c));
            c = next_char();
        }
        return !limit_hit_ && !out.empty();
    }

    bool read_int64(int64_t& val) {
        std::string tok;
        if (!read_token(tok, 64)) return false;
        size_t i = 0;
        bool neg = false;
        if (tok[i] == '-') {
            neg = true;
            ++i;
        } else if (tok[i] == '+') {
            ++i;
        }
        if (i >= tok.size()) return false;
        unsigned __int128 acc = 0;
        const unsigned __int128 lim = neg
            ? (static_cast<unsigned __int128>(std::numeric_limits<int64_t>::max()) + 1)
            : static_cast<unsigned __int128>(std::numeric_limits<int64_t>::max());
        for (; i < tok.size(); ++i) {
            unsigned char ch = static_cast<unsigned char>(tok[i]);
            if (ch < '0' || ch > '9') return false;
            acc = acc * 10 + (ch - '0');
            if (acc > lim) return false;
        }
        if (neg) {
            if (acc == static_cast<unsigned __int128>(std::numeric_limits<int64_t>::max()) + 1) {
                val = std::numeric_limits<int64_t>::min();
            } else {
                val = -static_cast<int64_t>(acc);
            }
        } else {
            val = static_cast<int64_t>(acc);
        }
        return true;
    }

    bool expect_eof() {
        int c = next_char();
        while (c != EOF && is_ws(c)) {
            c = next_char();
        }
        return c == EOF && !limit_hit_;
    }

private:
    static bool is_ws(int c) {
        return c == ' ' || c == '\t' || c == '\r' || c == '\n' || c == '\v' || c == '\f';
    }

    int next_char() {
        if (!fp_ || limit_hit_) return EOF;
        if (pos_ >= len_) {
            len_ = std::fread(buf_, 1, sizeof(buf_), fp_);
            pos_ = 0;
            if (len_ == 0) return EOF;
            total_ += len_;
            if (total_ > max_bytes_) {
                limit_hit_ = true;
                return EOF;
            }
        }
        return static_cast<unsigned char>(buf_[pos_++]);
    }

    FILE* fp_ = nullptr;
    char buf_[65536];
    size_t pos_ = 0;
    size_t len_ = 0;
    uint64_t total_ = 0;
    uint64_t max_bytes_;
    bool limit_hit_ = false;
};

void finish(double pts) {
    if (!std::isfinite(pts) || pts <= 0.0) {
        std::printf("POINTS 0\n");
    } else if (pts >= 100.0) {
        std::printf("POINTS 100\n");
    } else {
        std::printf("POINTS %.12f\n", pts);
    }
    std::exit(0);
}

int64_t exact_floor_expr(int64_t a, int64_t b) {
    // Returns floor(a * sqrt(b) + b) exactly for positive a, b
    int64_t r = static_cast<int64_t>(std::sqrt(static_cast<long double>(b)));
    while ((r + 1) * (r + 1) <= b) ++r;
    while (r * r > b) --r;
    if (r * r == b) {
        return a * r + b;
    }
    long double val = static_cast<long double>(a) * std::sqrt(static_cast<long double>(b))
                    + static_cast<long double>(b);
    return static_cast<int64_t>(std::floor(val));
}

}  // namespace

int main(int argc, char** argv) {
    if (argc < 4) finish(0.0);

    FastReader in(argv[1]);
    FastReader out(argv[2]);
    if (!in.ok() || !out.ok()) finish(0.0);

    int64_t n = 0, m = 0;
    if (!in.read_int64(n) || !in.read_int64(m)) finish(0.0);
    if (n <= 0 || m <= 0) finish(0.0);

    int64_t k = 0;
    if (!out.read_int64(k)) finish(0.0);
    if (k < 0 || k > n * m) finish(0.0);

    // Transpose internally if n > m so R = min(n, m) <= sqrt(n*m) <= 316
    bool transposed = (n > m);
    int64_t R = transposed ? m : n;
    int64_t C = transposed ? n : m;

    // Flat presence grid and per-column row lists
    std::vector<uint8_t> grid(static_cast<size_t>(R) * static_cast<size_t>(C), 0);
    std::vector<std::vector<int>> col_rows(static_cast<size_t>(C));

    for (int64_t idx = 0; idx < k; ++idx) {
        int64_t r = 0, c = 0;
        if (!out.read_int64(r) || !out.read_int64(c)) finish(0.0);
        if (r < 1 || r > n || c < 1 || c > m) finish(0.0);
        int64_t rr = transposed ? (c - 1) : (r - 1);
        int64_t cc = transposed ? (r - 1) : (c - 1);
        size_t flat = static_cast<size_t>(rr) * static_cast<size_t>(C) + static_cast<size_t>(cc);
        if (grid[flat]) finish(0.0);  // duplicate point
        grid[flat] = 1;
        col_rows[static_cast<size_t>(cc)].push_back(static_cast<int>(rr));
    }

    if (!out.expect_eof()) finish(0.0);

    // Check no axis-parallel rectangle in guaranteed O(R^2 + k) worst-case time!
    std::vector<uint8_t> seen_pair(static_cast<size_t>(R) * static_cast<size_t>(R), 0);
    for (int64_t c = 0; c < C; ++c) {
        auto& rows = col_rows[static_cast<size_t>(c)];
        size_t sz = rows.size();
        for (size_t i = 0; i < sz; ++i) {
            int r1 = rows[i];
            for (size_t j = i + 1; j < sz; ++j) {
                int r2 = rows[j];
                int lo = (r1 < r2) ? r1 : r2;
                int hi = (r1 < r2) ? r2 : r1;
                size_t pidx = static_cast<size_t>(lo) * static_cast<size_t>(R) + static_cast<size_t>(hi);
                if (seen_pair[pidx]) finish(0.0);  // axis-parallel rectangle found!
                seen_pair[pidx] = 1;
            }
        }
    }

    // Scoring:
    // U = floor(min(n*sqrt(m)+m, m*sqrt(n)+n, n*m))
    int64_t u1 = exact_floor_expr(n, m);
    int64_t u2 = exact_floor_expr(m, n);
    int64_t u3 = n * m;
    int64_t U = std::min({u1, u2, u3});
    if (U <= 0) finish(0.0);

    double x = static_cast<double>(k);
    double a = 0.9 * static_cast<double>(U);
    double L = 100.0 * std::min(1.0, std::max(0.0, x / (1.5 * static_cast<double>(U))));

    double P = 0.0;
    if (L <= 60.0) {
        P = L;
    } else {
        double r = x / a;
        P = std::min(100.0, 60.0 + std::log(r));
    }
    finish(P);
    return 0;
}
