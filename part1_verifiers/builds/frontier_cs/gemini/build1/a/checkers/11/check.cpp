#include <algorithm>
#include <array>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <queue>
#include <string>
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

// Check if a palindrome walk visiting all blank cells from (sr, sc) to (er, ec) is impossible.
// Returns true iff NO solution exists.
bool is_impossible(int n, int m, const std::vector<std::string>& grid,
                   int sr, int sc, int er, int ec) {
    std::vector<int> id(n * m, -1);
    std::vector<std::pair<int, int>> blanks;
    blanks.reserve(n * m);
    for (int r = 0; r < n; ++r) {
        for (int c = 0; c < m; ++c) {
            if (grid[r][c] == '1') {
                id[r * m + c] = static_cast<int>(blanks.size());
                blanks.push_back({r, c});
            }
        }
    }
    int B = static_cast<int>(blanks.size());
    if (B == 0) return true;
    int s = id[sr * m + sc];
    int e = id[er * m + ec];
    if (s < 0 || e < 0) return true;

    const int dr[4] = {-1, 1, 0, 0};
    const int dc[4] = {0, 0, -1, 1};

    std::vector<std::array<int, 4>> nxt(B);
    std::vector<std::array<int, 4>> pre_cnt(B);
    std::vector<std::array<std::array<int, 2>, 4>> pre(B);
    for (int i = 0; i < B; ++i) {
        pre_cnt[i].fill(0);
    }
    for (int i = 0; i < B; ++i) {
        int r = blanks[i].first;
        int c = blanks[i].second;
        for (int d = 0; d < 4; ++d) {
            int nr = r + dr[d];
            int nc = c + dc[d];
            int j = i;
            if (nr >= 0 && nr < n && nc >= 0 && nc < m && id[nr * m + nc] >= 0) {
                j = id[nr * m + nc];
            }
            nxt[i][d] = j;
            pre[j][d][pre_cnt[j][d]++] = i;
        }
    }

    // Step 1: check simple connectivity of all blank cells from s.
    std::vector<uint8_t> vis(B, 0);
    std::vector<int> q;
    q.reserve(B);
    vis[s] = 1;
    q.push_back(s);
    for (size_t head = 0; head < q.size(); ++head) {
        int u = q[head];
        for (int d = 0; d < 4; ++d) {
            int v = nxt[u][d];
            if (!vis[v]) {
                vis[v] = 1;
                q.push_back(v);
            }
        }
    }
    if (static_cast<int>(q.size()) < B) {
        return true;  // Some blank cell is unreachable -> definitely impossible.
    }

    // Step 2: exact pair-graph reachability / co-reachability check.
    // B <= 900 => B*B <= 810,000 states.
    int total = B * B;
    std::vector<uint8_t> reach(total, 0);
    std::vector<int> pq;
    pq.reserve(total);
    int start_st = s * B + e;
    reach[start_st] = 1;
    pq.push_back(start_st);
    for (size_t head = 0; head < pq.size(); ++head) {
        int st = pq[head];
        int u = st / B;
        int v = st % B;
        for (int d = 0; d < 4; ++d) {
            int nu = nxt[u][d];
            int cnt = pre_cnt[v][d];
            for (int k = 0; k < cnt; ++k) {
                int nv = pre[v][d][k];
                int nst = nu * B + nv;
                if (!reach[nst]) {
                    reach[nst] = 1;
                    pq.push_back(nst);
                }
            }
        }
    }

    // Backward BFS from meeting states M = {(u,v) : u==v or exists d: nxt[u][d]==v}.
    std::vector<uint8_t> coreach(total, 0);
    pq.clear();
    for (int u = 0; u < B; ++u) {
        int st = u * B + u;
        if (!coreach[st]) {
            coreach[st] = 1;
            pq.push_back(st);
        }
        for (int d = 0; d < 4; ++d) {
            int v = nxt[u][d];
            int st2 = u * B + v;
            if (!coreach[st2]) {
                coreach[st2] = 1;
                pq.push_back(st2);
            }
        }
    }
    for (size_t head = 0; head < pq.size(); ++head) {
        int st = pq[head];
        int nu = st / B;
        int nv = st % B;
        for (int d = 0; d < 4; ++d) {
            int v = nxt[nv][d];
            int cnt = pre_cnt[nu][d];
            for (int k = 0; k < cnt; ++k) {
                int u = pre[nu][d][k];
                int pst = u * B + v;
                if (!coreach[pst]) {
                    coreach[pst] = 1;
                    pq.push_back(pst);
                }
            }
        }
    }

    if (!coreach[start_st]) return true;

    std::vector<uint8_t> cell_ok(B, 0);
    for (int u = 0; u < B; ++u) {
        int base = u * B;
        for (int v = 0; v < B; ++v) {
            if (reach[base + v] && coreach[base + v]) {
                cell_ok[u] = 1;
                cell_ok[v] = 1;
            }
        }
    }
    for (int i = 0; i < B; ++i) {
        if (!cell_ok[i]) return true;
    }
    return false;
}

}  // namespace

int main(int argc, char** argv) {
    if (argc < 3) finish(0.0);

    FILE* fin = std::fopen(argv[1], "rb");
    if (!fin) finish(0.0);

    int n = 0, m = 0;
    if (std::fscanf(fin, "%d %d", &n, &m) != 2 || n < 1 || n > 30 || m < 1 || m > 30) {
        std::fclose(fin);
        finish(0.0);
    }

    std::vector<std::string> grid(n);
    int b = 0;
    char row_buf[64];
    for (int r = 0; r < n; ++r) {
        if (std::fscanf(fin, "%63s", row_buf) != 1) {
            std::fclose(fin);
            finish(0.0);
        }
        grid[r] = row_buf;
        if (static_cast<int>(grid[r].size()) != m) {
            std::fclose(fin);
            finish(0.0);
        }
        for (int c = 0; c < m; ++c) {
            if (grid[r][c] == '1') {
                ++b;
            } else if (grid[r][c] != '0') {
                std::fclose(fin);
                finish(0.0);
            }
        }
    }

    int sr = 0, sc = 0, er = 0, ec = 0;
    if (std::fscanf(fin, "%d %d %d %d", &sr, &sc, &er, &ec) != 4) {
        std::fclose(fin);
        finish(0.0);
    }
    std::fclose(fin);
    --sr; --sc; --er; --ec;
    if (sr < 0 || sr >= n || sc < 0 || sc >= m || er < 0 || er >= n || ec < 0 || ec >= m) {
        finish(0.0);
    }
    if (grid[sr][sc] != '1' || grid[er][ec] != '1') finish(0.0);

    // Read contestant output with strict size cap: max valid length is 1,000,000 + small newline padding.
    FILE* fout = std::fopen(argv[2], "rb");
    if (!fout) finish(0.0);

    constexpr size_t MAX_LEN = 1000000;
    constexpr size_t MAX_READ = MAX_LEN + 64;
    std::string raw;
    raw.reserve(1024);
    char buf[1 << 15];
    while (true) {
        size_t got = std::fread(buf, 1, sizeof(buf), fout);
        if (got == 0) break;
        if (raw.size() + got > MAX_READ) {
            // Check if everything after the first line is just trailing blank lines?
            // No valid output can exceed 1,000,000 chars on one line.
            std::fclose(fout);
            finish(0.0);
        }
        raw.append(buf, got);
    }
    std::fclose(fout);

    // Reject embedded NUL bytes.
    if (raw.find('\0') != std::string::npos) finish(0.0);

    // Extract first line and verify there is no non-empty content on subsequent lines.
    size_t nl = raw.find('\n');
    std::string line;
    if (nl == std::string::npos) {
        line = raw;
    } else {
        line = raw.substr(0, nl);
        for (size_t i = nl + 1; i < raw.size(); ++i) {
            if (raw[i] != '\n' && raw[i] != '\r') {
                finish(0.0);  // Extra content after first line.
            }
        }
    }
    if (!line.empty() && line.back() == '\r') {
        line.pop_back();
    }

    if (line == "-1") {
        if (is_impossible(n, m, grid, sr, sc, er, ec)) {
            finish(100.0);
        } else {
            finish(0.0);
        }
    }

    if (line.size() > MAX_LEN) finish(0.0);

    // Validate alphabet and palindrome property.
    size_t L = line.size();
    for (size_t i = 0; i < L; ++i) {
        char ch = line[i];
        if (ch != 'L' && ch != 'R' && ch != 'U' && ch != 'D') finish(0.0);
    }
    for (size_t i = 0; i < L / 2; ++i) {
        if (line[i] != line[L - 1 - i]) finish(0.0);
    }

    // Simulate walk.
    std::vector<uint8_t> visited(n * m, 0);
    int r = sr, c = sc;
    visited[r * m + c] = 1;
    int vis_cnt = 1;

    for (size_t i = 0; i < L; ++i) {
        int nr = r, nc = c;
        switch (line[i]) {
            case 'U': --nr; break;
            case 'D': ++nr; break;
            case 'L': --nc; break;
            case 'R': ++nc; break;
        }
        if (nr >= 0 && nr < n && nc >= 0 && nc < m && grid[nr][nc] == '1') {
            r = nr;
            c = nc;
            if (!visited[r * m + c]) {
                visited[r * m + c] = 1;
                ++vis_cnt;
            }
        }
    }

    if (vis_cnt != b || r != er || c != ec) {
        finish(0.0);
    }

    if (L == 0) {
        finish(100.0);
    }

    long long B_int = 12LL * b * std::max(n, m);
    double B = static_cast<double>(B_int);
    double x = static_cast<double>(L);
    if (static_cast<long long>(L) >= B_int) {
        double L_val = 60.0 * std::max(0.0, 2.0 - x / B);
        finish(L_val);
    } else {
        double P = std::min(100.0, 60.0 + std::log(B / x));
        finish(P);
    }
}
