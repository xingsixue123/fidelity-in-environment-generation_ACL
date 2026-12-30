#include <algorithm>
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <limits>
#include <vector>

namespace {

[[noreturn]] void finish(double pts) {
    if (!std::isfinite(pts) || pts < 0.0) pts = 0.0;
    if (pts > 100.0) pts = 100.0;
    if (pts == 0.0) {
        std::puts("POINTS 0");
    } else if (pts == 100.0) {
        std::puts("POINTS 100");
    } else {
        std::printf("POINTS %.10f\n", pts);
    }
    std::exit(0);
}

class FastReader {
public:
    explicit FastReader(const char* path, size_t max_bytes = 0)
        : max_bytes_(max_bytes) {
        fp_ = std::fopen(path, "rb");
    }
    ~FastReader() {
        if (fp_) std::fclose(fp_);
    }
    bool ok() const { return fp_ != nullptr; }

    int next_char() {
        if (pos_ >= len_) {
            if (!fp_ || limit_exceeded_) return EOF;
            len_ = std::fread(buf_, 1, sizeof(buf_), fp_);
            pos_ = 0;
            if (len_ == 0) return EOF;
            total_bytes_ += len_;
            if (max_bytes_ > 0 && total_bytes_ > max_bytes_) {
                limit_exceeded_ = true;
                return EOF;
            }
        }
        return static_cast<unsigned char>(buf_[pos_++]);
    }

    bool limit_exceeded() const { return limit_exceeded_; }

    static bool is_ws(int c) {
        return c == ' ' || c == '\t' || c == '\n' || c == '\r' || c == '\v' || c == '\f';
    }

    bool read_ll(long long& out) {
        int c = next_char();
        while (c != EOF && is_ws(c)) c = next_char();
        if (c == EOF) return false;

        bool neg = false;
        if (c == '-') {
            neg = true;
            c = next_char();
            if (c == EOF || c < '0' || c > '9') return false;
        }
        if (c < '0' || c > '9') return false;

        unsigned long long val = 0;
        const unsigned long long lim =
            neg ? (static_cast<unsigned long long>(std::numeric_limits<long long>::max()) + 1ULL)
                : static_cast<unsigned long long>(std::numeric_limits<long long>::max());
        int digits = 0;
        while (c != EOF && !is_ws(c)) {
            if (c < '0' || c > '9') return false;
            int d = c - '0';
            if (val > (lim - static_cast<unsigned long long>(d)) / 10ULL) return false;
            val = val * 10ULL + static_cast<unsigned long long>(d);
            if (++digits > 32) return false;
            c = next_char();
        }
        if (limit_exceeded_) return false;
        if (neg) {
            if (val == static_cast<unsigned long long>(std::numeric_limits<long long>::max()) + 1ULL) {
                out = std::numeric_limits<long long>::min();
            } else {
                out = -static_cast<long long>(val);
            }
        } else {
            out = static_cast<long long>(val);
        }
        return true;
    }

    bool has_more_tokens() {
        int c = next_char();
        while (c != EOF && is_ws(c)) c = next_char();
        return c != EOF || limit_exceeded_;
    }

private:
    FILE* fp_ = nullptr;
    char buf_[1 << 16];
    size_t pos_ = 0;
    size_t len_ = 0;
    size_t total_bytes_ = 0;
    size_t max_bytes_ = 0;
    bool limit_exceeded_ = false;
};

}  // namespace

int main(int argc, char** argv) {
    if (argc < 3) finish(0.0);

    FastReader in(argv[1]);
    if (!in.ok()) finish(0.0);

    // Max valid output per scenario is K<=240 -> ~60k ints (~200KB).
    // Allow generous 64MB cap to safely handle multi-scenario files without hanging on huge files.
    FastReader out(argv[2], 64ULL << 20);
    if (!out.ok()) finish(0.0);

    long long T_ll = 0;
    if (!in.read_ll(T_ll) || T_ll < 1 || T_ll > 100000) finish(0.0);
    int T = static_cast<int>(T_ll);

    double min_score = 100.0;

    for (int tc = 0; tc < T; ++tc) {
        long long N_ll = 0, M_ll = 0;
        if (!in.read_ll(N_ll) || !in.read_ll(M_ll)) finish(0.0);
        if (N_ll < 1 || N_ll > 40 || M_ll < 0 || M_ll > N_ll * (N_ll - 1) / 2) finish(0.0);
        int N = static_cast<int>(N_ll);
        int M = static_cast<int>(M_ll);

        bool req[41][41];
        bool seen_edge[41][41];
        std::memset(req, 0, sizeof(req));
        std::memset(seen_edge, 0, sizeof(seen_edge));
        std::vector<std::pair<int, int>> edges;
        edges.reserve(M);

        for (int i = 0; i < M; ++i) {
            long long u_ll = 0, v_ll = 0;
            if (!in.read_ll(u_ll) || !in.read_ll(v_ll)) finish(0.0);
            int u = static_cast<int>(u_ll);
            int v = static_cast<int>(v_ll);
            if (u < 1 || u > N || v < 1 || v > N || u == v) finish(0.0);
            req[u][v] = req[v][u] = true;
            edges.push_back({u, v});
        }

        long long P_ll = 0;
        if (!out.read_ll(P_ll)) finish(0.0);
        if (P_ll < 1 || P_ll > 240) finish(0.0);
        int K = static_cast<int>(P_ll);

        for (int i = 0; i < K; ++i) {
            long long q_ll = 0;
            if (!out.read_ll(q_ll) || q_ll != K) finish(0.0);
        }

        std::vector<int> grid(K * K);
        bool seen_color[41];
        std::memset(seen_color, 0, sizeof(seen_color));

        for (int r = 0; r < K; ++r) {
            for (int c = 0; c < K; ++c) {
                long long col_ll = 0;
                if (!out.read_ll(col_ll) || col_ll < 1 || col_ll > N) finish(0.0);
                int col = static_cast<int>(col_ll);
                grid[r * K + c] = col;
                seen_color[col] = true;
            }
        }

        for (int col = 1; col <= N; ++col) {
            if (!seen_color[col]) finish(0.0);
        }

        for (int r = 0; r < K; ++r) {
            for (int c = 0; c < K; ++c) {
                int u = grid[r * K + c];
                if (r + 1 < K) {
                    int v = grid[(r + 1) * K + c];
                    if (u != v) {
                        if (!req[u][v]) finish(0.0);
                        seen_edge[u][v] = seen_edge[v][u] = true;
                    }
                }
                if (c + 1 < K) {
                    int v = grid[r * K + (c + 1)];
                    if (u != v) {
                        if (!req[u][v]) finish(0.0);
                        seen_edge[u][v] = seen_edge[v][u] = true;
                    }
                }
            }
        }

        for (const auto& e : edges) {
            if (!seen_edge[e.first][e.second]) finish(0.0);
        }

        double x = static_cast<double>(K);
        double dn = static_cast<double>(N);
        double a = 1.5 * dn;
        double score = 0.0;
        if (K == 0) {
            score = 100.0;
        } else if (2 * K >= 3 * N) {
            score = 60.0 * std::max(0.0, (6.0 - x / dn) / 4.5);
        } else {
            score = std::min(100.0, 60.0 + std::log(a / x));
        }
        min_score = std::min(min_score, score);
    }

    if (out.has_more_tokens()) finish(0.0);

    finish(min_score);
}
