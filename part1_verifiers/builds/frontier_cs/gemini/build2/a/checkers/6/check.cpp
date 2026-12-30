#include <algorithm>
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <cstring>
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

    long long T = 0;
    if (!in.read_ll(T, 1, 100000)) fail();

    double worst_pts = 100.0;

    for (long long tc = 0; tc < T; ++tc) {
        long long N = 0, M = 0;
        if (!in.read_ll(N, 1, 40)) fail();
        if (!in.read_ll(M, 0, N * (N - 1) / 2)) fail();

        bool adj[41][41];
        bool got[41][41];
        std::memset(adj, 0, sizeof(adj));
        std::memset(got, 0, sizeof(got));

        std::vector<std::pair<int, int>> edges;
        edges.reserve(static_cast<size_t>(M));
        for (long long i = 0; i < M; ++i) {
            long long a = 0, b = 0;
            if (!in.read_ll(a, 1, N) || !in.read_ll(b, 1, N) || a == b) fail();
            adj[a][b] = adj[b][a] = true;
            edges.emplace_back(static_cast<int>(a), static_cast<int>(b));
        }

        long long P = 0;
        if (!out.read_ll(P, 1, 240)) fail();
        int K = static_cast<int>(P);

        for (int i = 0; i < K; ++i) {
            long long q = 0;
            if (!out.read_ll(q, 0, 240)) fail();
            if (q != K) fail();
        }

        std::vector<int> grid(static_cast<size_t>(K) * static_cast<size_t>(K));
        bool seen[41];
        std::memset(seen, 0, sizeof(seen));

        for (int r = 0; r < K; ++r) {
            for (int c = 0; c < K; ++c) {
                long long col = 0;
                if (!out.read_ll(col, 1, N)) fail();
                grid[static_cast<size_t>(r) * K + c] = static_cast<int>(col);
                seen[col] = true;
            }
        }

        for (int j = 1; j <= N; ++j) {
            if (!seen[j]) fail();
        }

        for (int r = 0; r < K; ++r) {
            for (int c = 0; c < K; ++c) {
                int u = grid[static_cast<size_t>(r) * K + c];
                if (c + 1 < K) {
                    int v = grid[static_cast<size_t>(r) * K + (c + 1)];
                    if (u != v) {
                        if (!adj[u][v]) fail();
                        got[u][v] = got[v][u] = true;
                    }
                }
                if (r + 1 < K) {
                    int v = grid[static_cast<size_t>(r + 1) * K + c];
                    if (u != v) {
                        if (!adj[u][v]) fail();
                        got[u][v] = got[v][u] = true;
                    }
                }
            }
        }

        for (const auto& e : edges) {
            if (!got[e.first][e.second]) fail();
        }

        double pts = 0.0;
        if (2LL * K >= 3LL * N) {
            double ratio = static_cast<double>(K) / static_cast<double>(N);
            double lval = 60.0 * std::max(0.0, (6.0 - ratio) / 4.5);
            pts = lval;
        } else {
            double r = (1.5 * static_cast<double>(N)) / static_cast<double>(K);
            pts = std::min(100.0, 60.0 + std::log(r));
        }
        worst_pts = std::min(worst_pts, pts);
    }

    if (!out.eof_after_ws()) fail();

    std::fclose(fin);
    std::fclose(fout);
    finish(worst_pts);
}
