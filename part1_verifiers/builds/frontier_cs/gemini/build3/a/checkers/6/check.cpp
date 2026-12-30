#include <algorithm>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <limits>
#include <vector>

namespace {

void finish(double pts) {
    if (!std::isfinite(pts) || pts <= 0.0) {
        std::printf("POINTS 0\n");
    } else if (pts >= 100.0) {
        std::printf("POINTS 100\n");
    } else {
        std::printf("POINTS %.10f\n", pts);
    }
    std::exit(0);
}

class FastScanner {
public:
    explicit FastScanner(const char* path) {
        fp_ = std::fopen(path, "rb");
    }
    ~FastScanner() {
        if (fp_) std::fclose(fp_);
    }
    bool ok() const { return fp_ != nullptr; }

    bool read_ll(long long& out) {
        int c = skip_ws();
        if (c == EOF) return false;
        bool neg = false;
        if (c == '-') {
            neg = true;
            c = next_char();
        }
        if (c < '0' || c > '9') return false;
        unsigned long long val = 0;
        int digits = 0;
        constexpr unsigned long long kMaxPos = static_cast<unsigned long long>(std::numeric_limits<long long>::max());
        constexpr unsigned long long kMaxNeg = kMaxPos + 1ULL;
        const unsigned long long lim = neg ? kMaxNeg : kMaxPos;
        while (c >= '0' && c <= '9') {
            if (++digits > 32) return false;
            unsigned long long d = static_cast<unsigned long long>(c - '0');
            if (val > (lim - d) / 10ULL) return false;
            val = val * 10ULL + d;
            c = next_char();
        }
        if (c != EOF && !is_ws(c)) return false;
        if (neg) {
            if (val == kMaxNeg) out = std::numeric_limits<long long>::min();
            else out = -static_cast<long long>(val);
        } else {
            out = static_cast<long long>(val);
        }
        return true;
    }

    bool expect_eof() {
        int c = skip_ws();
        return c == EOF;
    }

private:
    static bool is_ws(int c) {
        return c == ' ' || c == '\n' || c == '\r' || c == '\t' || c == '\v' || c == '\f';
    }
    int next_char() {
        if (pos_ >= len_) {
            len_ = std::fread(buf_, 1, sizeof(buf_), fp_);
            pos_ = 0;
            if (len_ == 0) return EOF;
        }
        return static_cast<unsigned char>(buf_[pos_++]);
    }
    int skip_ws() {
        int c = next_char();
        while (c != EOF && is_ws(c)) c = next_char();
        return c;
    }

    FILE* fp_ = nullptr;
    char buf_[65536];
    size_t pos_ = 0;
    size_t len_ = 0;
};

}  // namespace

int main(int argc, char** argv) {
    if (argc < 3) finish(0.0);

    FastScanner fin(argv[1]);
    FastScanner fout(argv[2]);
    if (!fin.ok() || !fout.ok()) finish(0.0);

    long long T = 0;
    if (!fin.read_ll(T) || T <= 0) finish(0.0);

    double best_pts = 100.0;

    for (long long tc = 0; tc < T; ++tc) {
        long long N_ll = 0, M_ll = 0;
        if (!fin.read_ll(N_ll) || !fin.read_ll(M_ll)) finish(0.0);
        if (N_ll < 1 || N_ll > 40 || M_ll < 0) finish(0.0);
        int N = static_cast<int>(N_ll);
        int M = static_cast<int>(M_ll);

        std::vector<std::vector<uint8_t>> req(N + 1, std::vector<uint8_t>(N + 1, 0));
        std::vector<std::vector<uint8_t>> seen(N + 1, std::vector<uint8_t>(N + 1, 0));
        for (int i = 0; i < M; ++i) {
            long long a = 0, b = 0;
            if (!fin.read_ll(a) || !fin.read_ll(b)) finish(0.0);
            if (a < 1 || a > N || b < 1 || b > N || a == b) finish(0.0);
            req[a][b] = req[b][a] = 1;
        }

        long long P_ll = 0;
        if (!fout.read_ll(P_ll)) finish(0.0);
        if (P_ll < 1 || P_ll > 240) finish(0.0);
        int K = static_cast<int>(P_ll);

        for (int i = 0; i < K; ++i) {
            long long q = 0;
            if (!fout.read_ll(q) || q != K) finish(0.0);
        }

        std::vector<int> grid(K * K);
        std::vector<uint8_t> color_present(N + 1, 0);
        for (int r = 0; r < K; ++r) {
            for (int c = 0; c < K; ++c) {
                long long col = 0;
                if (!fout.read_ll(col) || col < 1 || col > N) finish(0.0);
                grid[r * K + c] = static_cast<int>(col);
                color_present[col] = 1;
            }
        }

        for (int col = 1; col <= N; ++col) {
            if (!color_present[col]) finish(0.0);
        }

        for (int r = 0; r < K; ++r) {
            for (int c = 0; c < K; ++c) {
                int u = grid[r * K + c];
                if (r + 1 < K) {
                    int v = grid[(r + 1) * K + c];
                    if (u != v) {
                        if (!req[u][v]) finish(0.0);
                        seen[u][v] = seen[v][u] = 1;
                    }
                }
                if (c + 1 < K) {
                    int v = grid[r * K + (c + 1)];
                    if (u != v) {
                        if (!req[u][v]) finish(0.0);
                        seen[u][v] = seen[v][u] = 1;
                    }
                }
            }
        }

        for (int u = 1; u <= N; ++u) {
            for (int v = u + 1; v <= N; ++v) {
                if (req[u][v] && !seen[u][v]) finish(0.0);
            }
        }

        double pts = 0.0;
        if (2LL * K >= 3LL * N) {
            double val = (6.0 - static_cast<double>(K) / static_cast<double>(N)) / 4.5;
            pts = 60.0 * std::max(0.0, val);
        } else {
            double r = (1.5 * static_cast<double>(N)) / static_cast<double>(K);
            pts = std::min(100.0, 60.0 + std::log(r));
        }
        best_pts = std::min(best_pts, pts);
    }

    if (!fout.expect_eof()) finish(0.0);
    finish(best_pts);
}
