#include <bits/stdc++.h>
using namespace std;

int main(int argc, char **argv) {
    if (argc != 4) { cout << "POINTS 0\n"; return 0; }
    ifstream in(argv[1]);
    int n, m;
    if (!(in >> n >> m)) { cout << "POINTS 0\n"; return 0; }
    vector<string> grid(n);
    for (auto &row : grid) in >> row;
    int sr, sc, er, ec;
    in >> sr >> sc >> er >> ec;
    --sr; --sc; --er; --ec;

    ifstream file(argv[2], ios::binary);
    string data((istreambuf_iterator<char>(file)), istreambuf_iterator<char>());
    if (data.size() > 1000100) { cout << "POINTS 0\n"; return 0; }
    while (!data.empty() && (data.back() == '\n' || data.back() == '\r')) data.pop_back();
    if (data.find_first_of("\r\n") != string::npos) { cout << "POINTS 0\n"; return 0; }

    int blanks = 0;
    for (auto &row : grid) for (char c : row) blanks += c == '1';
    if (data == "-1") {
        vector<vector<char>> reached(n, vector<char>(m, 0));
        queue<pair<int,int>> q;
        reached[sr][sc] = 1;
        q.push({sr,sc});
        const int dr[4] = {-1,1,0,0}, dc[4] = {0,0,-1,1};
        while (!q.empty()) {
            auto [r,c] = q.front(); q.pop();
            for (int d = 0; d < 4; ++d) {
                int nr = r + dr[d], nc = c + dc[d];
                if (nr >= 0 && nr < n && nc >= 0 && nc < m && grid[nr][nc] == '1' && !reached[nr][nc]) {
                    reached[nr][nc] = 1;
                    q.push({nr,nc});
                }
            }
        }
        int reachable = 0;
        for (int r = 0; r < n; ++r) for (int c = 0; c < m; ++c) reachable += reached[r][c];
        cout << "POINTS " << ((reachable != blanks || !reached[er][ec]) ? 100 : 0) << '\n';
        return 0;
    }
    if (data.size() > 1000000 || data.find_first_not_of("LRUD") != string::npos) {
        cout << "POINTS 0\n"; return 0;
    }
    for (size_t i = 0; i < data.size(); ++i) if (data[i] != data[data.size()-1-i]) {
        cout << "POINTS 0\n"; return 0;
    }
    vector<vector<char>> visited(n, vector<char>(m, 0));
    int r = sr, c = sc, seen = 1;
    visited[r][c] = 1;
    int dr[256] = {}, dc[256] = {};
    dr['U'] = -1; dr['D'] = 1; dc['L'] = -1; dc['R'] = 1;
    for (char move : data) {
        int nr = r + dr[static_cast<unsigned char>(move)], nc = c + dc[static_cast<unsigned char>(move)];
        if (nr >= 0 && nr < n && nc >= 0 && nc < m && grid[nr][nc] == '1') {
            r = nr; c = nc;
            if (!visited[r][c]) { visited[r][c] = 1; ++seen; }
        }
    }
    if (r != er || c != ec || seen != blanks) { cout << "POINTS 0\n"; return 0; }
    double B = 12.0 * blanks * max(n,m), x = data.size();
    double points;
    if (x == 0) points = 100;
    else {
        double low = 60.0 * max(0.0, 2.0 - x / B);
        points = low <= 60.0 ? low : min(100.0, 60.0 + log(B / x));
    }
    cout << setprecision(12) << "POINTS " << points << '\n';
}
