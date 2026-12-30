#include <algorithm>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <limits>
#include <string>
#include <utility>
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

    bool read_uint128(unsigned __int128& val) {
        std::string tok;
        if (!read_token(tok, 64)) return false;
        size_t i = 0;
        if (tok[i] == '+') ++i;
        if (i >= tok.size()) return false;
        unsigned __int128 acc = 0;
        const unsigned __int128 max_v = ~static_cast<unsigned __int128>(0);
        for (; i < tok.size(); ++i) {
            unsigned char ch = static_cast<unsigned char>(tok[i]);
            if (ch < '0' || ch > '9') return false;
            unsigned digit = static_cast<unsigned>(ch - '0');
            if (acc > (max_v - digit) / 10) return false;
            acc = acc * 10 + digit;
        }
        val = acc;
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
    FastReader ref(argv[3]);
    if (!in.ok() || !out.ok()) finish(0.0);

    int64_t N = 0;
    if (!in.read_int64(N) || N < 1) finish(0.0);
    std::vector<int> S(static_cast<size_t>(N));
    for (int64_t i = 0; i < N; ++i) {
        int64_t v = 0;
        if (!in.read_int64(v)) finish(0.0);
        S[static_cast<size_t>(i)] = static_cast<int>(v);
    }

    int64_t M = 0;
    if (!in.read_int64(M) || M < 0) finish(0.0);

    int64_t R = 0;
    if (!out.read_int64(R)) finish(0.0);
    if (R < 0 || R > M) finish(0.0);

    unsigned __int128 sum_dist = 0;
    for (int64_t k = 0; k < R; ++k) {
        int64_t xj = 0, yj = 0;
        if (!in.read_int64(xj) || !in.read_int64(yj)) finish(0.0);
        if (xj < 0 || xj >= N || yj < 0 || yj >= N) finish(0.0);

        int64_t u = 0, v = 0;
        if (!out.read_int64(u) || !out.read_int64(v)) finish(0.0);
        if (u < 0 || u >= N || v < 0 || v >= N) finish(0.0);

        std::swap(S[static_cast<size_t>(xj)], S[static_cast<size_t>(yj)]);
        std::swap(S[static_cast<size_t>(u)], S[static_cast<size_t>(v)]);
        int64_t d = (u >= v) ? (u - v) : (v - u);
        sum_dist += static_cast<unsigned __int128>(d);
    }

    unsigned __int128 claimed_V = 0;
    if (!out.read_uint128(claimed_V)) finish(0.0);
    if (!out.expect_eof()) finish(0.0);

    for (int64_t i = 0; i < N; ++i) {
        if (S[static_cast<size_t>(i)] != static_cast<int>(i)) finish(0.0);
    }

    unsigned __int128 actual_V = static_cast<unsigned __int128>(R) * sum_dist;
    if (claimed_V != actual_V) finish(0.0);

    // Zero-cost valid solution earns 100 points unconditionally
    if (actual_V == 0) {
        finish(100.0);
    }

    unsigned __int128 B = 0, H = 0;
    if (!ref.ok() || !ref.read_uint128(B) || !ref.read_uint128(H)) {
        // Fallback if reference missing
        finish(60.0);
    }

    long double dV = static_cast<long double>(actual_V);
    long double dB = static_cast<long double>(B);
    long double dH = static_cast<long double>(H);

    if (H == 0) {
        finish(0.0);
    }

    if (B <= H) {
        if (actual_V > H) finish(0.0);
        if (actual_V == H) finish(60.0);
        double r = static_cast<double>(dH / dV);
        finish(std::min(100.0, 60.0 + std::log(r)));
    }

    long double P_low = 60.0L * std::max(0.0L, (dB - dV) / (dB - dH));
    double P = 0.0;
    if (P_low <= 60.0L) {
        P = static_cast<double>(std::max(0.0L, P_low));
    } else {
        double r = static_cast<double>(dH / dV);
        P = std::min(100.0, 60.0 + std::log(r));
    }
    finish(P);
    return 0;
}
