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

    bool read_double(double& val) {
        std::string tok;
        if (!read_token(tok, 4096)) return false;
        size_t i = 0;
        if (tok[i] == '+' || tok[i] == '-') ++i;
        bool has_digit = false;
        while (i < tok.size() && tok[i] >= '0' && tok[i] <= '9') {
            has_digit = true;
            ++i;
        }
        if (i < tok.size() && tok[i] == '.') {
            ++i;
            while (i < tok.size() && tok[i] >= '0' && tok[i] <= '9') {
                has_digit = true;
                ++i;
            }
        }
        if (!has_digit) return false;
        if (i < tok.size() && (tok[i] == 'e' || tok[i] == 'E')) {
            ++i;
            if (i < tok.size() && (tok[i] == '+' || tok[i] == '-')) ++i;
            bool exp_digit = false;
            while (i < tok.size() && tok[i] >= '0' && tok[i] <= '9') {
                exp_digit = true;
                ++i;
            }
            if (!exp_digit) return false;
        }
        if (i != tok.size()) return false;
        char* end = nullptr;
        val = std::strtod(tok.c_str(), &end);
        if (end != tok.c_str() + tok.size() || !std::isfinite(val)) return false;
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

int64_t exact_isqrt(int64_t v) {
    if (v <= 0) return 0;
    int64_t r = static_cast<int64_t>(std::sqrt(static_cast<long double>(v)));
    while ((r + 1) <= v / (r + 1)) ++r;
    while (r > v / r) --r;
    return r;
}

}  // namespace

int main(int argc, char** argv) {
    if (argc < 4) finish(0.0);

    FastReader in(argv[1]);
    FastReader out(argv[2]);
    FastReader ref(argv[3]);
    if (!in.ok() || !out.ok()) finish(0.0);

    int64_t n = 0;
    if (!in.read_int64(n) || n < 1 || n > 100000000LL) finish(0.0);

    int64_t m = 0;
    if (!out.read_int64(m)) finish(0.0);

    // Requirement (2): |S| >= floor(sqrt(n / 2))
    int64_t min_req = exact_isqrt(n / 2);
    if (m < min_req || m < 0 || m > n) finish(0.0);

    // Pigeonhole bound: pairwise XORs lie in [1, (1 << bits) - 1]
    int bits = 0;
    while ((1ULL << bits) <= static_cast<uint64_t>(n)) ++bits;
    uint64_t xor_space = (1ULL << bits);
    if (m >= 2 &&
        static_cast<unsigned __int128>(m) * static_cast<unsigned __int128>(m - 1) / 2 > xor_space - 1) {
        finish(0.0);
    }

    std::vector<uint32_t> S;
    S.reserve(static_cast<size_t>(m));
    std::vector<uint64_t> seen_elem(static_cast<size_t>(n / 64 + 2), 0);

    for (int64_t i = 0; i < m; ++i) {
        int64_t v = 0;
        if (!out.read_int64(v)) finish(0.0);
        if (v < 1 || v > n) finish(0.0);
        uint64_t u = static_cast<uint64_t>(v);
        if ((seen_elem[u >> 6] >> (u & 63)) & 1ULL) finish(0.0);  // duplicate element
        seen_elem[u >> 6] |= (1ULL << (u & 63));
        S.push_back(static_cast<uint32_t>(v));
    }

    if (!out.expect_eof()) finish(0.0);

    // Verify all pairwise XORs are distinct
    std::vector<uint64_t> seen_xor(static_cast<size_t>(xor_space / 64 + 2), 0);
    for (int64_t i = 0; i < m; ++i) {
        uint32_t a = S[static_cast<size_t>(i)];
        for (int64_t j = i + 1; j < m; ++j) {
            uint32_t x = a ^ S[static_cast<size_t>(j)];
            if ((seen_xor[x >> 6] >> (x & 63)) & 1ULL) finish(0.0);
            seen_xor[x >> 6] |= (1ULL << (x & 63));
        }
    }

    double R = 0.0;
    if (!ref.ok() || !ref.read_double(R) || R <= 0.0) {
        R = static_cast<double>(std::max<int64_t>(1, min_req));
    }

    double X = static_cast<double>(m);
    double L = 60.0 * X / R;
    double P = 0.0;
    if (L <= 60.0) {
        P = std::max(0.0, L);
    } else {
        double r = X / R;
        P = std::min(100.0, 60.0 + std::log(r));
    }
    finish(P);
    return 0;
}
