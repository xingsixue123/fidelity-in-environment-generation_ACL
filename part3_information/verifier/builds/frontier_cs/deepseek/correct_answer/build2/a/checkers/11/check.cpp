#include <bits/stdc++.h>
using namespace std;

int main(int argc, char** argv) {
    if (argc < 3) { cout << "POINTS 0\n"; return 0; }
    ifstream fin(argv[1]);
    ifstream fout(argv[2]);
    if (!fin || !fout) { cout << "POINTS 0\n"; return 0; }
    fout.seekg(0, ios::end);
    if ((long long)fout.tellg() > 2000000LL) { cout << "POINTS 0\n"; return 0; }
    fout.seekg(0, ios::beg);

    int n, m;
    if (!(fin >> n >> m) || n < 1 || m < 1 || n > 30 || m > 30) { cout << "POINTS 0\n"; return 0; }
    vector<string> g(n);
    for (int i = 0; i < n; ++i) if (!(fin >> g[i]) || (int)g[i].size() != m) { cout << "POINTS 0\n"; return 0; }
    int sr, sc, er, ec;
    if (!(fin >> sr >> sc >> er >> ec)) { cout << "POINTS 0\n"; return 0; }
    --sr; --sc; --er; --ec;
    if (sr < 0 || sr >= n || sc < 0 || sc >= m || er < 0 || er >= n || ec < 0 || ec >= m ||
        g[sr][sc] != '1' || g[er][ec] != '1') { cout << "POINTS 0\n"; return 0; }

    int blanks = 0;
    for (auto &row : g) for (char ch : row) if (ch == '1') ++blanks;

    const int dr[4] = {-1, 1, 0, 0};
    const int dc[4] = {0, 0, -1, 1};
    vector<vector<char>> vis(n, vector<char>(m, 0));
    queue<pair<int,int>> qu;
    qu.push({sr, sc}); vis[sr][sc] = 1;
    while (!qu.empty()) {
        auto [r, c] = qu.front(); qu.pop();
        for (int d = 0; d < 4; ++d) {
            int nr = r + dr[d], nc = c + dc[d];
            if (nr >= 0 && nr < n && nc >= 0 && nc < m && g[nr][nc] == '1' && !vis[nr][nc]) {
                vis[nr][nc] = 1;
                qu.push({nr, nc});
            }
        }
    }
    bool connected_all = true;
    for (int i = 0; i < n; ++i) for (int j = 0; j < m; ++j)
        if (g[i][j] == '1' && !vis[i][j]) connected_all = false;
    bool exit_reachable = vis[er][ec];

    string first;
    bool haveFirst = false, extraLine = false;
    string line;
    while (getline(fout, line)) {
        if (!line.empty() && line.back() == '\r') line.pop_back();
        if (!haveFirst) { first = line; haveFirst = true; }
        else if (!line.empty()) extraLine = true;
    }
    if (!haveFirst) first = "";

    auto make_score = [&](long long x) -> double {
        if (x == 0) return 100.0;
        long double B = 12.0L * (long double)blanks * (long double)max(n, m);
        long double L = 60.0L * max(0.0L, 2.0L - (long double)x / B);
        if (L <= 60.0L) return (double)max(0.0L, min(100.0L, L));
        long double r = B / (long double)x;
        return (double)max(0.0L, min(100.0L, 60.0L + logl(r)));
    };

    if (extraLine) { cout << "POINTS 0\n"; return 0; }
    if (first == "-1") {
        if (!connected_all || !exit_reachable) {
            cout.setf(ios::fixed); cout << setprecision(10) << "POINTS 100\n";
        } else {
            cout << "POINTS 0\n";
        }
        return 0;
    }
    const string &s = first;
    if ((long long)s.size() > 1000000LL) { cout << "POINTS 0\n"; return 0; }
    for (char ch : s) if (ch != 'L' && ch != 'R' && ch != 'U' && ch != 'D') { cout << "POINTS 0\n"; return 0; }
    for (size_t i = 0, j = s.size(); i < j; ++i, --j) {
        if (i >= j) break;
        if (s[i] != s[j - 1]) { cout << "POINTS 0\n"; return 0; }
    }

    vector<vector<char>> seen(n, vector<char>(m, 0));
    int r = sr, c = sc;
    seen[r][c] = 1;
    auto dir_index = [](char ch) { return ch == 'U' ? 0 : ch == 'D' ? 1 : ch == 'L' ? 2 : 3; };
    for (char ch : s) {
        int d = dir_index(ch);
        int nr = r + dr[d], nc = c + dc[d];
        if (nr >= 0 && nr < n && nc >= 0 && nc < m && g[nr][nc] == '1') { r = nr; c = nc; }
        seen[r][c] = 1;
    }
    if (r != er || c != ec) { cout << "POINTS 0\n"; return 0; }
    for (int i = 0; i < n; ++i) for (int j = 0; j < m; ++j)
        if (g[i][j] == '1' && !seen[i][j]) { cout << "POINTS 0\n"; return 0; }

    double ans = make_score((long long)s.size());
    cout.setf(ios::fixed); cout << setprecision(10) << "POINTS " << ans << "\n";
    return 0;
}
