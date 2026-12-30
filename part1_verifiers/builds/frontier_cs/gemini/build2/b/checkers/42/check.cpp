#include <algorithm>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <limits>
#include <set>
#include <string>
#include <utility>
#include <vector>

namespace {

static constexpr double PI = 3.141592653589793238462643383279502884;
static constexpr double EPS = 1e-7;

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

struct Square {
    double x, y;
    double cs, sn;
};

// Exact SAT check: returns true iff the two unit squares have interior overlap > EPS
// (i.e., minimum signed distance between boundaries < -EPS).
inline bool overlaps_beyond_eps(const Square& a, const Square& b) {
    double dx = b.x - a.x;
    double dy = b.y - a.y;
    if (dx * dx + dy * dy >= 2.0001) return false;
    double c = std::fabs(a.cs * b.cs + a.sn * b.sn);
    double s = std::fabs(-a.cs * b.sn + a.sn * b.cs);
    double half_sum = 0.5 * (1.0 + c + s);
    double p1 = std::fabs(dx * a.cs + dy * a.sn);
    double p2 = std::fabs(-dx * a.sn + dy * a.cs);
    double p3 = std::fabs(dx * b.cs + dy * b.sn);
    double p4 = std::fabs(-dx * b.sn + dy * b.cs);
    double max_sep = std::max({p1, p2, p3, p4}) - half_sum;
    return max_sep < -EPS;
}

double fallback_s(int64_t n) {
    if (n > 100) return 2.0 * fallback_s((n + 3) / 4);
    switch (n) {
        case 5:  return 2.707106781187;
        case 10: return 3.707106781187;
        case 17: return 4.677675788351;
        case 19: return 4.886776953867;
        case 26: return 5.621320343560;
        case 28: return 5.828427124746;
        case 29: return 6.000000000000;
        case 44: return 7.000000000000;
        case 55: return 8.000000000000;
        case 66: return 8.707106781187;
        case 67: return 8.707106781187;
        case 68: return 8.828427124746;
        case 74: return 9.000000000000;
        case 85: return 9.778193895028;
        case 89: return 10.000000000000;
        default: {
            int64_t r = static_cast<int64_t>(std::ceil(std::sqrt(static_cast<long double>(n)) - 1e-12L));
            while (r * r < n) ++r;
            return static_cast<double>(r);
        }
    }
}

}  // namespace

int main(int argc, char** argv) {
    if (argc < 4) finish(0.0);

    FastReader in(argv[1]);
    FastReader out(argv[2]);
    FastReader ref(argv[3]);
    if (!in.ok() || !out.ok()) finish(0.0);

    int64_t n = 0;
    if (!in.read_int64(n) || n < 1 || n > 1000000) finish(0.0);

    double L = 0.0;
    if (!out.read_double(L) || L < 0.0) finish(0.0);

    std::vector<Square> sqs;
    sqs.reserve(static_cast<size_t>(n));

    for (int64_t i = 0; i < n; ++i) {
        double x = 0.0, y = 0.0, a = 0.0;
        if (!out.read_double(x) || !out.read_double(y) || !out.read_double(a)) finish(0.0);
        // Angles: 0 <= ai < 180
        if (a < 0.0 || a >= 180.0) finish(0.0);

        double th = a * (PI / 180.0);
        double cs = std::cos(th);
        double sn = std::sin(th);
        double h = 0.5 * (std::fabs(cs) + std::fabs(sn));

        // Containment inside [0, L] x [0, L] with tolerance EPS = 1e-7
        if (x - h < -EPS || x + h > L + EPS || y - h < -EPS || y + h > L + EPS) {
            finish(0.0);
        }
        sqs.push_back({x, y, cs, sn});
    }

    if (!out.expect_eof()) finish(0.0);

    // 2D sweep-line by x coordinate: guaranteed O(n log n) worst-case time on ALL inputs!
    std::sort(sqs.begin(), sqs.end(), [](const Square& a, const Square& b) {
        if (a.x != b.x) return a.x < b.x;
        return a.y < b.y;
    });

    const double REACH = 1.42;  // strictly > sqrt(2) + 1e-7
    std::set<std::pair<double, int>> active;
    int left = 0;
    for (int i = 0; i < static_cast<int>(n); ++i) {
        double xi = sqs[static_cast<size_t>(i)].x;
        double yi = sqs[static_cast<size_t>(i)].y;
        while (left < i && sqs[static_cast<size_t>(left)].x < xi - REACH) {
            active.erase({sqs[static_cast<size_t>(left)].y, left});
            ++left;
        }
        auto it = active.lower_bound({yi - REACH, -1});
        while (it != active.end() && it->first <= yi + REACH) {
            if (overlaps_beyond_eps(sqs[static_cast<size_t>(i)], sqs[static_cast<size_t>(it->second)])) {
                finish(0.0);
            }
            ++it;
        }
        active.insert({yi, i});
    }

    // Scoring:
    // Check if n is a perfect square
    int64_t r_sq = static_cast<int64_t>(std::llround(std::sqrt(static_cast<long double>(n))));
    if (r_sq * r_sq == n) {
        if (L <= static_cast<double>(r_sq) + 1e-12) {
            finish(100.0);
        } else {
            finish(0.0);
        }
    }

    double s_n = 0.0;
    if (!ref.ok() || !ref.read_double(s_n) || s_n <= 0.0) {
        s_n = fallback_s(n);
    }

    if (L == 0.0) {
        finish(100.0);
    }
    double low = 60.0 * s_n / L;
    double P = 0.0;
    if (low <= 60.0) {
        P = std::max(0.0, low);
    } else {
        double ratio = s_n / L;
        P = std::min(100.0, 60.0 + std::log(ratio));
    }
    finish(P);
    return 0;
}
