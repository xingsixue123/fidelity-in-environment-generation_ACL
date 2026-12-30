#include <bits/stdc++.h>
using namespace std;

int main(int argc, char **argv) {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);
    auto finish = [](double points) {
        cout << fixed << setprecision(6) << "POINTS " << max(0.0, min(100.0, points)) << '\n';
        return 0;
    };
    if (argc < 3) return finish(0);
    error_code output_error; auto output_size = filesystem::file_size(argv[2], output_error);
    if (!output_error && output_size > 1100000) return finish(0);
    ifstream in(argv[1]), out(argv[2]);
    int n, m;
    if (!(in >> n >> m) || n < 1 || m < 1 || n > 30 || m > 30) return finish(0);
    vector<string> grid(n);
    for (string &row : grid) if (!(in >> row) || (int)row.size() != m) return finish(0);
    int sr, sc, er, ec;
    if (!(in >> sr >> sc >> er >> ec)) return finish(0);
    --sr; --sc; --er; --ec;
    vector<pair<int,int>> cells;
    int start = -1, exit_cell = -1;
    for (int r = 0; r < n; ++r) for (int c = 0; c < m; ++c) if (grid[r][c] == '1') {
        if (r == sr && c == sc) start = cells.size();
        if (r == er && c == ec) exit_cell = cells.size();
        cells.push_back({r,c});
    }
    if (start < 0 || exit_cell < 0) return finish(0);
    vector<vector<int>> id(n, vector<int>(m, -1));
    for (int i = 0; i < (int)cells.size(); ++i) id[cells[i].first][cells[i].second] = i;
    vector<int> seen(cells.size());
    queue<int> q;
    q.push(start); seen[start] = 1;
    while (!q.empty()) {
        int v = q.front(); q.pop();
        auto [r,c] = cells[v];
        const int dr[4] = {-1,0,0,1}, dc[4] = {0,-1,1,0};
        for (int d = 0; d < 4; ++d) {
            int rr = r + dr[d], cc = c + dc[d];
            if (rr >= 0 && rr < n && cc >= 0 && cc < m && id[rr][cc] >= 0 && !seen[id[rr][cc]]) {
                seen[id[rr][cc]] = 1; q.push(id[rr][cc]);
            }
        }
    }
    bool connected = all_of(seen.begin(), seen.end(), [](int x) { return x; });
    string answer;
    if (!(out >> answer)) {
        if (connected && start == exit_cell && cells.size() == 1) return finish(100);
        return finish(0);
    }
    string extra;
    if (out >> extra) return finish(0);
    if (answer == "-1") return finish(connected ? 0 : 100);
    if (answer.size() > 1000000 || !connected) return finish(0);
    for (int i = 0, j = (int)answer.size()-1; i < j; ++i, --j)
        if (answer[i] != answer[j]) return finish(0);
    int r = sr, c = sc;
    vector<char> visited(cells.size());
    visited[start] = 1;
    for (char move : answer) {
        int rr = r, cc = c;
        if (move == 'U') --rr;
        else if (move == 'D') ++rr;
        else if (move == 'L') --cc;
        else if (move == 'R') ++cc;
        else return finish(0);
        if (rr >= 0 && rr < n && cc >= 0 && cc < m && id[rr][cc] >= 0) {
            r = rr; c = cc; visited[id[r][c]] = 1;
        }
    }
    if (id[r][c] != exit_cell || !all_of(visited.begin(), visited.end(), [](char x) { return x; })) return finish(0);
    double length = answer.size();
    if (length == 0) return finish(100);
    double reference = 12.0 * cells.size() * max(n,m);
    double low = 60.0 * max(0.0, 2.0 - length / reference);
    if (low <= 60) return finish(low);
    return finish(min(100.0, 60.0 + log(reference / length)));
}
