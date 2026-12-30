#include <algorithm>
#include <array>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <limits>
#include <queue>
#include <string>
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

    bool read_token(std::string& out, size_t max_len) {
        int c = next_byte();
        while (c != -1 && is_ws(c)) c = next_byte();
        if (c == -1) return false;
        out.clear();
        while (c != -1 && !is_ws(c)) {
            if (c == 0 || out.size() >= max_len) return false;
            out.push_back(static_cast<char>(c));
            c = next_byte();
        }
        return true;
    }
};

// Returns true if a valid palindrome path exists from (sr, sc) to (er, ec) visiting all blank cells.
bool palindrome_path_exists(int n, int m, const std::vector<std::string>& grid,
                            int sr, int sc, int er, int ec, int blanks) {
    static constexpr int dr[4] = {-1, 1, 0, 0};
    static constexpr int dc[4] = {0, 0, -1, 1};

    std::vector<std::vector<int>> id(n, std::vector<int>(m, -1));
    std::vector<std::pair<int, int>> cells;
    cells.reserve(blanks);
    for (int r = 0; r < n; ++r) {
        for (int c = 0; c < m; ++c) {
            if (grid[r][c] == '1') {
                id[r][c] = static_cast<int>(cells.size());
                cells.emplace_back(r, c);
            }
        }
    }

    int s = id[sr][sc];
    int e = id[er][ec];
    if (s < 0 || e < 0) return false;

    // Step 1: Check connectivity of all blank cells.
    std::vector<uint8_t> vis(blanks, 0);
    std::queue<int> q;
    q.push(s);
    vis[s] = 1;
    int reached = 0;
    while (!q.empty()) {
        int u = q.front();
        q.pop();
        reached++;
        int r = cells[u].first, c = cells[u].second;
        for (int d = 0; d < 4; ++d) {
            int nr = r + dr[d], nc = c + dc[d];
            if (nr >= 0 && nr < n && nc >= 0 && nc < m && id[nr][nc] >= 0) {
                int v = id[nr][nc];
                if (!vis[v]) {
                    vis[v] = 1;
                    q.push(v);
                }
            }
        }
    }
    if (reached != blanks) return false;

    // Step 2: Check midpoint reachability in pair automaton G2 from (s, e).
    // (For connected finite grids, G2 is strongly connected and a palindrome path
    // visiting all blank cells always exists; we double-check midpoint reachability here.)
    std::vector<std::array<int, 4>> step(blanks);
    std::vector<std::array<std::vector<int>, 4>> rev(blanks);
    for (int u = 0; u < blanks; ++u) {
        int r = cells[u].first, c = cells[u].second;
        for (int d = 0; d < 4; ++d) {
            int nr = r + dr[d], nc = c + dc[d];
            int v = (nr >= 0 && nr < n && nc >= 0 && nc < m && id[nr][nc] >= 0) ? id[nr][nc] : u;
            step[u][d] = v;
            rev[v][d].push_back(u);
        }
    }

    std::vector<uint8_t> seen(static_cast<size_t>(blanks) * static_cast<size_t>(blanks), 0);
    std::queue<int> pq;
    int start_state = s * blanks + e;
    seen[start_state] = 1;
    pq.push(start_state);

    while (!pq.empty()) {
        int st = pq.front();
        pq.pop();
        int a = st / blanks;
        int b = st % blanks;
        if (a == b) return true;
        for (int d = 0; d < 4; ++d) {
            if (step[a][d] == b) return true;
        }
        for (int d = 0; d < 4; ++d) {
            int na = step[a][d];
            for (int nb : rev[b][d]) {
                int ns = na * blanks + nb;
                if (!seen[ns]) {
                    seen[ns] = 1;
                    pq.push(ns);
                }
            }
        }
    }
    return false;
}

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
    long long n_ll = 0, m_ll = 0;
    if (!in.read_ll(n_ll, 1, 30) || !in.read_ll(m_ll, 1, 30)) fail();
    int n = static_cast<int>(n_ll);
    int m = static_cast<int>(m_ll);

    std::vector<std::string> grid(n);
    int blanks = 0;
    for (int r = 0; r < n; ++r) {
        if (!in.read_token(grid[r], static_cast<size_t>(m))) fail();
        if (static_cast<int>(grid[r].size()) != m) fail();
        for (char ch : grid[r]) {
            if (ch != '0' && ch != '1') fail();
            if (ch == '1') blanks++;
        }
    }

    long long sr_ll = 0, sc_ll = 0, er_ll = 0, ec_ll = 0;
    if (!in.read_ll(sr_ll, 1, n) || !in.read_ll(sc_ll, 1, m) ||
        !in.read_ll(er_ll, 1, n) || !in.read_ll(ec_ll, 1, m)) {
        fail();
    }
    int sr = static_cast<int>(sr_ll) - 1;
    int sc = static_cast<int>(sc_ll) - 1;
    int er = static_cast<int>(er_ll) - 1;
    int ec = static_cast<int>(ec_ll) - 1;
    if (grid[sr][sc] != '1' || grid[er][ec] != '1') fail();

    std::fclose(fin);

    // Read single line safely from contestant output (max 1,000,000 chars).
    static constexpr size_t MAX_MOVES = 1000000;
    std::string line;
    line.reserve(1024);

    static constexpr size_t BUF_SZ = 1 << 16;
    unsigned char buf[BUF_SZ];
    size_t bpos = 0, blen = 0;
    auto next_byte = [&]() -> int {
        if (bpos >= blen) {
            blen = std::fread(buf, 1, BUF_SZ, fout);
            bpos = 0;
            if (blen == 0) return -1;
        }
        return buf[bpos++];
    };

    int c = next_byte();
    bool saw_newline = false;
    while (c != -1) {
        if (c == 0) fail();
        if (c == '\n') {
            saw_newline = true;
            break;
        }
        if (line.size() > MAX_MOVES + 1) fail();
        line.push_back(static_cast<char>(c));
        c = next_byte();
    }
    if (!line.empty() && line.back() == '\r') {
        line.pop_back();
    }
    if (line.size() > MAX_MOVES) fail();

    // Ensure no extra non-newline content after the first line (and cap trailing empty lines).
    if (saw_newline) {
        int extra_newlines = 0;
        while ((c = next_byte()) != -1) {
            if (c == '\r' || c == '\n') {
                if (++extra_newlines > 32) fail();
            } else {
                fail();
            }
        }
    }
    std::fclose(fout);

    if (line == "-1") {
        if (!palindrome_path_exists(n, m, grid, sr, sc, er, ec, blanks)) {
            finish(100.0);
        } else {
            fail();
        }
    }

    size_t L = line.size();
    for (size_t i = 0; i < L; ++i) {
        char ch = line[i];
        if (ch != 'L' && ch != 'R' && ch != 'U' && ch != 'D') fail();
    }
    for (size_t i = 0; i < L / 2; ++i) {
        if (line[i] != line[L - 1 - i]) fail();
    }

    // Simulate walk.
    bool visited[30][30];
    std::memset(visited, 0, sizeof(visited));
    int r = sr, col = sc;
    visited[r][col] = true;
    int vis_cnt = 1;

    for (size_t i = 0; i < L; ++i) {
        int nr = r, nc = col;
        switch (line[i]) {
            case 'U': nr--; break;
            case 'D': nr++; break;
            case 'L': nc--; break;
            case 'R': nc++; break;
        }
        if (nr >= 0 && nr < n && nc >= 0 && nc < m && grid[nr][nc] == '1') {
            r = nr;
            col = nc;
            if (!visited[r][col]) {
                visited[r][col] = true;
                vis_cnt++;
            }
        }
    }

    if (vis_cnt != blanks || r != er || col != ec) fail();

    long long x = static_cast<long long>(L);
    long long B = 12LL * static_cast<long long>(blanks) * static_cast<long long>(std::max(n, m));

    double pts = 0.0;
    if (x == 0) {
        pts = 100.0;
    } else if (x >= B) {
        pts = 60.0 * std::max(0.0, 2.0 - static_cast<double>(x) / static_cast<double>(B));
    } else {
        double ratio = static_cast<double>(B) / static_cast<double>(x);
        pts = std::min(100.0, 60.0 + std::log(ratio));
    }
    finish(pts);
}
