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

struct Pt {
    double x, y, z;
};

}  // namespace

int main(int argc, char** argv) {
    if (argc < 4) finish(0.0);

    FastReader in(argv[1]);
    FastReader out(argv[2]);
    FastReader ref(argv[3]);
    if (!in.ok() || !out.ok()) finish(0.0);

    int64_t n = 0;
    if (!in.read_int64(n) || n < 2 || n > 2000000) finish(0.0);

    std::vector<Pt> pts(static_cast<size_t>(n));
    const double COORD_TOL = 1e-12;
    double face_r = 1.0;

    for (int64_t i = 0; i < n; ++i) {
        double x = 0, y = 0, z = 0;
        if (!out.read_double(x) || !out.read_double(y) || !out.read_double(z)) finish(0.0);
        if (x < -COORD_TOL || x > 1.0 + COORD_TOL ||
            y < -COORD_TOL || y > 1.0 + COORD_TOL ||
            z < -COORD_TOL || z > 1.0 + COORD_TOL) {
            finish(0.0);
        }
        pts[static_cast<size_t>(i)] = {x, y, z};
        double dface = std::min({x, 1.0 - x, y, 1.0 - y, z, 1.0 - z});
        if (dface < face_r) face_r = dface;
    }

    if (!out.expect_eof()) finish(0.0);

    // Exact minimum pairwise squared distance using x-sorted pruning (identical to O(n^2) IEEE-754)
    std::sort(pts.begin(), pts.end(), [](const Pt& a, const Pt& b) {
        return a.x < b.x;
    });
    double min_d2 = 4.0;
    for (int64_t i = 0; i < n; ++i) {
        double xi = pts[static_cast<size_t>(i)].x;
        double yi = pts[static_cast<size_t>(i)].y;
        double zi = pts[static_cast<size_t>(i)].z;
        for (int64_t j = i + 1; j < n; ++j) {
            double dx = pts[static_cast<size_t>(j)].x - xi;
            if (dx * dx >= min_d2) break;
            double dy = pts[static_cast<size_t>(j)].y - yi;
            double dz = pts[static_cast<size_t>(j)].z - zi;
            double d2 = dx * dx + dy * dy + dz * dz;
            if (d2 < min_d2) min_d2 = d2;
        }
    }

    double rho = std::min(0.5 * std::sqrt(min_d2), face_r);
    if (rho < 0.0) rho = 0.0;

    // Read B and R from reference file (fallback to simple cubic grid if empty)
    double B = 0.0, R = 0.0;
    if (!ref.ok() || !ref.read_double(B) || !ref.read_double(R)) {
        int64_t k = static_cast<int64_t>(std::ceil(std::cbrt(static_cast<long double>(n)) - 1e-12L));
        while (k * k * k < n) ++k;
        while (k > 1 && (k - 1) * (k - 1) * (k - 1) >= n) --k;
        B = R = 0.5 / static_cast<double>(k);
    }

    if (R <= B + 1e-15) {
        if (rho + 1e-18 >= R) {
            finish(60.0);
        } else {
            finish(0.0);
        }
    }

    if (rho <= 0.0 || R <= 0.0) finish(0.0);

    double L = 60.0 * std::max(0.0, (rho - B) / (R - B));
    double P = 0.0;
    if (L <= 60.0) {
        P = L;
    } else {
        double r = rho / R;
        P = std::min(100.0, 60.0 + std::log(r));
    }
    finish(P);
    return 0;
}
