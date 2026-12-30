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
    FastReader ref(argv[3]);
    if (!in.ok() || !out.ok()) finish(0.0);

    int64_t N = 0;
    if (!in.read_int64(N) || N < 1 || N > 1000000) finish(0.0);
    std::vector<int64_t> A(static_cast<size_t>(N)), B(static_cast<size_t>(N));
    __int128 sumA = 0, sumB = 0;
    for (int64_t i = 0; i < N; ++i) {
        if (!in.read_int64(A[static_cast<size_t>(i)])) finish(0.0);
        sumA += A[static_cast<size_t>(i)];
    }
    for (int64_t i = 0; i < N; ++i) {
        if (!in.read_int64(B[static_cast<size_t>(i)])) finish(0.0);
        sumB += B[static_cast<size_t>(i)];
    }

    // Exact mathematical feasibility condition:
    // N == 1: A[0] == B[0]
    // N == 2: (A[0], A[1]) == (B[0], B[1]) or (A[1] - 1, A[0] + 1) == (B[0], B[1])
    // N >= 3: sum(A) == sum(B)
    bool feasible = false;
    if (N == 1) {
        feasible = (A[0] == B[0]);
    } else if (N == 2) {
        feasible = ((A[0] == B[0] && A[1] == B[1]) ||
                    (A[1] - 1 == B[0] && A[0] + 1 == B[1]));
    } else {
        feasible = (sumA == sumB);
    }

    std::string verdict;
    if (!out.read_token(verdict, 64)) finish(0.0);

    if (verdict == "No") {
        if (!out.expect_eof()) finish(0.0);
        finish(feasible ? 0.0 : 100.0);
    } else if (verdict == "Yes") {
        if (!feasible) finish(0.0);

        int64_t m_std = -1;
        bool has_ref = (ref.ok() && ref.read_int64(m_std) && m_std >= 0);
        if (!has_ref) {
            if (A == B) m_std = 0;
            else m_std = 1;
        }

        int64_t M = 0;
        if (!out.read_int64(M) || M < 0) finish(0.0);
        // Protect against adversarial huge M (note any M >= 2*m_std scores 0 anyway when m_std > 0)
        if (M > 5000000LL) {
            if (m_std == 0 || M >= 2 * m_std) finish(0.0);
        }

        for (int64_t k = 0; k < M; ++k) {
            int64_t i = 0, j = 0;
            if (!out.read_int64(i) || !out.read_int64(j)) finish(0.0);
            if (i < 1 || i >= j || j > N) finish(0.0);
            int64_t ai = A[static_cast<size_t>(i - 1)];
            int64_t aj = A[static_cast<size_t>(j - 1)];
            A[static_cast<size_t>(i - 1)] = aj - 1;
            A[static_cast<size_t>(j - 1)] = ai + 1;
        }

        if (!out.expect_eof()) finish(0.0);

        if (A != B) finish(0.0);

        // Scoring:
        // If m_std == 0: M == 0 -> 100, M > 0 -> 0
        // If M == 0: 100
        // Else: P_low = 60 * max(0, (2*m_std - M) / m_std)
        //   if P_low <= 60: max(0, P_low)
        //   else: min(100, 60 + ln(m_std / M))
        if (m_std == 0) {
            finish(M == 0 ? 100.0 : 0.0);
        }
        if (M == 0) {
            finish(100.0);
        }
        double dm = static_cast<double>(M);
        double dstd = static_cast<double>(m_std);
        double P_low = 60.0 * std::max(0.0, (2.0 * dstd - dm) / dstd);
        double P = 0.0;
        if (P_low <= 60.0) {
            P = std::max(0.0, P_low);
        } else {
            double r = dstd / dm;
            P = std::min(100.0, 60.0 + std::log(r));
        }
        finish(P);
    } else {
        finish(0.0);
    }
    return 0;
}
