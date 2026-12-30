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

}  // namespace

int main(int argc, char** argv) {
    if (argc < 4) finish(0.0);

    FastReader in(argv[1]);
    FastReader out(argv[2]);
    if (!in.ok() || !out.ok()) finish(0.0);

    int64_t n = 0, x_lim = 0;
    if (!in.read_int64(n) || !in.read_int64(x_lim)) finish(0.0);
    if (n < 1 || x_lim < 0) finish(0.0);

    std::vector<int64_t> t(static_cast<size_t>(n));
    for (int64_t i = 0; i < n; ++i) {
        if (!in.read_int64(t[static_cast<size_t>(i)])) finish(0.0);
    }

    int64_t claimed_len = 0;
    if (!out.read_int64(claimed_len)) finish(0.0);
    if (claimed_len < 1 || claimed_len > n) finish(0.0);

    std::vector<int64_t> diff(static_cast<size_t>(n) + 2, 0);
    for (int op = 0; op < 10; ++op) {
        int64_t l = 0, r = 0, d = 0;
        if (!out.read_int64(l) || !out.read_int64(r) || !out.read_int64(d)) finish(0.0);
        if (l < 1 || l > r || r > n) finish(0.0);
        if (d < -x_lim || d > x_lim) finish(0.0);
        diff[static_cast<size_t>(l - 1)] += d;
        diff[static_cast<size_t>(r)] -= d;
    }

    if (!out.expect_eof()) finish(0.0);

    // Apply range additions and compute strictly increasing LIS in O(n log n)
    std::vector<int64_t> tails;
    tails.reserve(static_cast<size_t>(n));
    int64_t cur_add = 0;
    for (int64_t i = 0; i < n; ++i) {
        cur_add += diff[static_cast<size_t>(i)];
        int64_t v = t[static_cast<size_t>(i)] + cur_add;
        auto it = std::lower_bound(tails.begin(), tails.end(), v);
        if (it == tails.end()) {
            tails.push_back(v);
        } else {
            *it = v;
        }
    }

    int64_t actual_len = static_cast<int64_t>(tails.size());
    if (claimed_len != actual_len) finish(0.0);

    // Scoring:
    // a = 0.6 * n
    // P_low = 100 * len / n
    // If P_low <= 60: retain max(0, P_low)
    // Else: r = len / a, P = min(100, 60 + ln(r))
    double dn = static_cast<double>(n);
    double dlen = static_cast<double>(actual_len);
    double a = 0.6 * dn;
    double P_low = 100.0 * dlen / dn;
    double P = 0.0;
    if (P_low <= 60.0) {
        P = std::max(0.0, P_low);
    } else {
        double r = dlen / a;
        P = std::min(100.0, 60.0 + std::log(r));
    }
    finish(P);
    return 0;
}
