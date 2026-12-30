#include <algorithm>
#include <fstream>
#include <iostream>
#include <math.h>
#include <queue>
#include <string>
#include <vector>

using namespace std;

static void fail() {
    cout << "POINTS 0\n";
    exit(0);
}

int main(int argc, char **argv) {
    if (argc != 4) fail();
    ifstream in(argv[1]), out(argv[2]);
    if (!in || !out) fail();
    int n, m, sr, sc, er, ec;
    if (!(in >> n >> m) || n < 1 || m < 1 || n > 30 || m > 30) fail();
    vector<string> grid(n);
    for (auto &row : grid) {
        if (!(in >> row) || (int)row.size() != m) fail();
        for (char ch : row) if (ch != '0' && ch != '1') fail();
    }
    if (!(in >> sr >> sc >> er >> ec) || sr < 1 || sr > n || sc < 1 || sc > m ||
        er < 1 || er > n || ec < 1 || ec > m || grid[sr-1][sc-1] != '1' || grid[er-1][ec-1] != '1') fail();
    string extra;
    if (in >> extra) fail();
    --sr; --sc; --er; --ec;

    int blanks = 0;
    vector<vector<bool>> reachable(n, vector<bool>(m, false));
    queue<pair<int,int>> q;
    q.push({sr, sc}); reachable[sr][sc] = true;
    const int dr[] = {-1, 1, 0, 0}, dc[] = {0, 0, -1, 1};
    while (!q.empty()) {
        auto [r, c] = q.front(); q.pop(); ++blanks;
        for (int d = 0; d < 4; ++d) {
            int nr = r + dr[d], nc = c + dc[d];
            if (nr >= 0 && nr < n && nc >= 0 && nc < m && grid[nr][nc] == '1' && !reachable[nr][nc]) {
                reachable[nr][nc] = true; q.push({nr, nc});
            }
        }
    }
    int total = 0;
    for (const auto &row : grid) total += count(row.begin(), row.end(), '1');

    string line;
    if (!getline(out, line)) line.clear();
    while (!line.empty() && (line.back() == '\r' || line.back() == '\n')) line.pop_back();
    if (line.size() > 1000000 || out >> extra) fail();

    long long x;
    if (line == "-1") {
        if (blanks != total || !reachable[er][ec]) fail();
        cout << "POINTS 100\n";
        return 0;
    }
    for (char ch : line) if (ch != 'L' && ch != 'R' && ch != 'U' && ch != 'D') fail();
    for (size_t i = 0; i < line.size() / 2; ++i) {
        if (line[i] != line[line.size() - 1 - i]) fail();
    }

    vector<vector<bool>> visited(n, vector<bool>(m, false));
    int r = sr, c = sc;
    visited[r][c] = true;
    auto moveFighter = [&](char direction) {
        int nr = r, nc = c;
        if (direction == 'U') --nr;
        else if (direction == 'D') ++nr;
        else if (direction == 'L') --nc;
        else ++nc;
        if (nr >= 0 && nr < n && nc >= 0 && nc < m && grid[nr][nc] == '1') {
            r = nr; c = nc; visited[r][c] = true;
        }
    };
    for (char ch : line) moveFighter(ch);
    if ((int)visited[r][c] == 0 || r != er || c != ec) fail();
    for (int i = 0; i < n; ++i) for (int j = 0; j < m; ++j) if (visited[i][j] != (grid[i][j] == '1')) fail();

    x = (long long)line.size();
    double b = total, dimension = max(n, m), reference = 12.0 * b * dimension;
    double lower = 60.0 * max(0.0, 2.0 - x / reference);
    double points = (x == 0) ? 100.0 : ((lower <= 60.0) ? lower : min(100.0, 60.0 + log(reference / x)));
    points = max(0.0, min(100.0, points));
    cout << "POINTS " << points << '\n';
}
