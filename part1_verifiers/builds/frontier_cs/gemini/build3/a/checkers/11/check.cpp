#include <algorithm>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <fstream>
#include <queue>
#include <string>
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

// Check whether a valid palindrome walk of length <= 10^6 exists from (sr, sc) to (er, ec)
// visiting all blank cells.
bool solution_exists(int n, int m, const std::vector<std::string>& grid,
                     int sr, int sc, int er, int ec) {
    std::vector<std::vector<int>> idx(n, std::vector<int>(m, -1));
    std::vector<std::pair<int, int>> cells;
    for (int r = 0; r < n; ++r) {
        for (int c = 0; c < m; ++c) {
            if (grid[r][c] == '1') {
                idx[r][c] = static_cast<int>(cells.size());
                cells.emplace_back(r, c);
            }
        }
    }
    const int B = static_cast<int>(cells.size());
    if (B == 0) return false;
    const int s = idx[sr][sc];
    const int e = idx[er][ec];
    if (s < 0 || e < 0) return false;
    if (B == 1) return true;  // s == e, empty string works

    static constexpr int dr[4] = {-1, 1, 0, 0};  // U, D, L, R
    static constexpr int dc[4] = {0, 0, -1, 1};
    static constexpr int opp[4] = {1, 0, 3, 2};

    std::vector<int> fwd[4];
    std::vector<std::vector<int>> rev[4];
    for (int d = 0; d < 4; ++d) {
        fwd[d].resize(B);
        rev[d].resize(B);
    }

    for (int u = 0; u < B; ++u) {
        int r = cells[u].first;
        int c = cells[u].second;
        for (int d = 0; d < 4; ++d) {
            int nr = r + dr[d];
            int nc = c + dc[d];
            int v = (nr >= 0 && nr < n && nc >= 0 && nc < m && idx[nr][nc] != -1) ? idx[nr][nc] : u;
            fwd[d][u] = v;
            rev[d][v].push_back(u);
        }
    }

    // 1. Check connectivity of all blank cells from e, and build a spanning DFS walk of length <= 2*(B-1).
    std::vector<uint8_t> vis(B, 0);
    std::vector<int> walk_dirs;  // move directions d such that v_{i+1} in rev[d][v_i]
    walk_dirs.reserve(2 * B);

    // Iterative DFS from e to avoid deep recursion issues
    struct Frame {
        int u;
        int next_d;
        int back_d;  // direction from u to parent
    };
    std::vector<Frame> st;
    st.push_back({e, 0, -1});
    vis[e] = 1;
    int vis_cnt = 1;
    while (!st.empty()) {
        auto& f = st.back();
        bool pushed = false;
        while (f.next_d < 4) {
            int d = f.next_d++;
            int v = fwd[d][f.u];
            if (!vis[v]) {
                vis[v] = 1;
                vis_cnt++;
                // v is at f.u + d, so moving opp[d] from v reaches f.u: v in rev[opp[d]][f.u]
                walk_dirs.push_back(opp[d]);
                st.push_back({v, 0, d});
                pushed = true;
                break;
            }
        }
        if (!pushed) {
            int bd = f.back_d;
            st.pop_back();
            if (bd != -1) {
                // returning from child v to parent p: p is at v + opp[bd]? Wait:
                // child was pushed via d from parent, so parent = child + opp[d],
                // meaning moving d from parent reaches child: parent in rev[d][child] -> bd!
                walk_dirs.push_back(bd);
            }
        }
    }

    if (vis_cnt < B) {
        // Not all blank cells are in the same connected component -> impossible!
        return false;
    }

    // Simulate forward from s using walk_dirs; backward from e returns to e while visiting all B cells.
    int u_end = s;
    for (int d : walk_dirs) {
        u_end = fwd[d][u_end];
    }
    int v_end = e;

    // 2. BFS in outside-in pair graph from (u_end, v_end) to find shortest palindrome walk from u_end to v_end.
    const int N2 = B * B;
    std::vector<int> dist(N2, -1);
    std::queue<int> q;
    int start_state = u_end * B + v_end;
    dist[start_state] = 0;
    q.push(start_state);

    const long long max_mid = 1000000LL - 2LL * static_cast<long long>(walk_dirs.size());
    while (!q.empty()) {
        int cur = q.front();
        q.pop();
        int u = cur / B;
        int v = cur % B;
        int half_len = dist[cur];
        if (u == v && 2LL * half_len <= max_mid) return true;
        for (int d = 0; d < 4; ++d) {
            if (fwd[d][u] == v && 2LL * half_len + 1 <= max_mid) return true;
        }
        if (2LL * (half_len + 1) > max_mid) continue;
        for (int d = 0; d < 4; ++d) {
            int nu = fwd[d][u];
            for (int nv : rev[d][v]) {
                int ns = nu * B + nv;
                if (dist[ns] == -1) {
                    dist[ns] = half_len + 1;
                    q.push(ns);
                }
            }
        }
    }

    // Fallback: check if any palindrome walk from s to e exists at all
    std::fill(dist.begin(), dist.end(), -1);
    int se = s * B + e;
    dist[se] = 0;
    q.push(se);
    while (!q.empty()) {
        int cur = q.front();
        q.pop();
        int u = cur / B;
        int v = cur % B;
        int half_len = dist[cur];
        if (u == v && 2LL * half_len <= 1000000LL) return true;
        for (int d = 0; d < 4; ++d) {
            if (fwd[d][u] == v && 2LL * half_len + 1 <= 1000000LL) return true;
        }
        if (2LL * (half_len + 1) > 1000000LL) continue;
        for (int d = 0; d < 4; ++d) {
            int nu = fwd[d][u];
            for (int nv : rev[d][v]) {
                int ns = nu * B + nv;
                if (dist[ns] == -1) {
                    dist[ns] = half_len + 1;
                    q.push(ns);
                }
            }
        }
    }
    return false;
}

}  // namespace

int main(int argc, char** argv) {
    if (argc < 3) finish(0.0);

    std::ifstream fin(argv[1]);
    if (!fin) finish(0.0);

    int n = 0, m = 0;
    if (!(fin >> n >> m) || n < 1 || n > 30 || m < 1 || m > 30) finish(0.0);
    std::vector<std::string> grid(n);
    int b = 0;
    for (int r = 0; r < n; ++r) {
        if (!(fin >> grid[r]) || static_cast<int>(grid[r].size()) != m) finish(0.0);
        for (char c : grid[r]) {
            if (c == '1') b++;
            else if (c != '0') finish(0.0);
        }
    }
    int sr = 0, sc = 0, er = 0, ec = 0;
    if (!(fin >> sr >> sc >> er >> ec)) finish(0.0);
    sr--; sc--; er--; ec--;
    if (sr < 0 || sr >= n || sc < 0 || sc >= m || er < 0 || er >= n || ec < 0 || ec >= m) finish(0.0);
    if (grid[sr][sc] != '1' || grid[er][ec] != '1') finish(0.0);

    // Read contestant output safely with bounded memory.
    FILE* fout = std::fopen(argv[2], "rb");
    if (!fout) finish(0.0);

    constexpr size_t kMaxLen = 1000000;
    std::string line;
    line.reserve(1024);

    char buf[65536];
    bool seen_newline = false;
    bool overflow = false;
    bool bad_extra = false;

    while (true) {
        size_t got = std::fread(buf, 1, sizeof(buf), fout);
        if (got == 0) break;
        for (size_t i = 0; i < got; ++i) {
            unsigned char ch = static_cast<unsigned char>(buf[i]);
            if (!seen_newline) {
                if (ch == '\n') {
                    seen_newline = true;
                } else {
                    if (line.size() > kMaxLen + 2) {
                        overflow = true;
                        break;
                    }
                    line.push_back(static_cast<char>(ch));
                }
            } else {
                // Only allow trailing empty newlines (\r or \n) after line 1; reject any other content.
                if (ch != '\n' && ch != '\r') {
                    bad_extra = true;
                    break;
                }
            }
        }
        if (overflow || bad_extra) break;
    }
    std::fclose(fout);

    if (overflow || bad_extra) finish(0.0);
    if (!line.empty() && line.back() == '\r') line.pop_back();

    if (line == "-1") {
        if (!solution_exists(n, m, grid, sr, sc, er, ec)) {
            finish(100.0);
        } else {
            finish(0.0);
        }
    }

    if (line.size() > kMaxLen) finish(0.0);

    const size_t L = line.size();
    for (size_t i = 0; i < L; ++i) {
        char c = line[i];
        if (c != 'L' && c != 'R' && c != 'U' && c != 'D') finish(0.0);
    }
    for (size_t i = 0; i < L / 2; ++i) {
        if (line[i] != line[L - 1 - i]) finish(0.0);
    }

    std::vector<uint8_t> vis(n * m, 0);
    int r = sr, c = sc;
    vis[r * m + c] = 1;
    int vis_cnt = 1;

    for (size_t i = 0; i < L; ++i) {
        int nr = r, nc = c;
        char mv = line[i];
        if (mv == 'U') nr--;
        else if (mv == 'D') nr++;
        else if (mv == 'L') nc--;
        else nc++;  // 'R'
        if (nr >= 0 && nr < n && nc >= 0 && nc < m && grid[nr][nc] == '1') {
            r = nr;
            c = nc;
            if (!vis[r * m + c]) {
                vis[r * m + c] = 1;
                vis_cnt++;
            }
        }
    }

    if (vis_cnt != b || r != er || c != ec) finish(0.0);

    const long long x = static_cast<long long>(L);
    const long long B = 12LL * static_cast<long long>(b) * static_cast<long long>(std::max(n, m));
    if (x == 0) {
        finish(100.0);
    } else if (x >= B) {
        double pts = 60.0 * std::max(0.0, 2.0 - static_cast<double>(x) / static_cast<double>(B));
        finish(pts);
    } else {
        double ratio = static_cast<double>(B) / static_cast<double>(x);
        double pts = std::min(100.0, 60.0 + std::log(ratio));
        finish(pts);
    }
}
