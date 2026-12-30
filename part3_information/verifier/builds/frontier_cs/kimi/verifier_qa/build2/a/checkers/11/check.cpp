#include <bits/stdc++.h>
using namespace std;

int main(int argc, char **argv) {
    auto fail = [] { puts("POINTS 0"); return 0; };
    if (argc < 3) return fail();
    ifstream in(argv[1]);
    int n, m;
    if (!(in >> n >> m)) return fail();
    vector<string> grid(n);
    for (string &row : grid) in >> row;
    int sr, sc, er, ec;
    in >> sr >> sc >> er >> ec;
    --sr; --sc; --er; --ec;
    FILE *f = fopen(argv[2], "rb");
    if (!f) return fail();
    string s;
    int c;
    while ((c = fgetc(f)) != EOF && c != '\n') {
        if (s.size() >= 1000000) { fclose(f); return fail(); }
        s += char(c);
    }
    if (!s.empty() && s.back() == '\r') s.pop_back();
    while ((c = fgetc(f)) != EOF) {
        if (c != '\n' && c != '\r') { fclose(f); return fail(); }
    }
    fclose(f);
    if (s.size() > 1000000) return fail();
    int cells = 0;
    vector<int> component(n * m, -1);
    int components = 0;
    const int dr[4] = {0,0,-1,1}, dc[4] = {-1,1,0,0};
    for (int i = 0; i < n; ++i) for (int j = 0; j < m; ++j) if (grid[i][j] == '1') {
        ++cells;
        if (component[i*m+j] >= 0) continue;
        queue<pair<int,int>> q;
        q.push({i,j});
        component[i*m+j] = components;
        while (!q.empty()) {
            auto [r,col] = q.front(); q.pop();
            for (int d = 0; d < 4; ++d) {
                int nr = r + dr[d], nc = col + dc[d];
                if (nr >= 0 && nr < n && nc >= 0 && nc < m && grid[nr][nc] == '1' && component[nr*m+nc] < 0) {
                    component[nr*m+nc] = components;
                    q.push({nr,nc});
                }
            }
        }
        ++components;
    }
    bool impossible = components > 1;
    if (s == "-1") {
        printf("POINTS %d\n", impossible ? 100 : 0);
        return 0;
    }
    if (impossible || equal(s.begin(), s.begin() + s.size()/2, s.rbegin()) == false) return fail();
    vector<bool> visited(n*m);
    int r = sr, col = sc, seen = 1;
    visited[r*m+col] = true;
    for (char move : s) {
        int d = move == 'L' ? 0 : move == 'R' ? 1 : move == 'U' ? 2 : move == 'D' ? 3 : -1;
        if (d >= 0) {
            int nr = r + dr[d], nc = col + dc[d];
            if (nr >= 0 && nr < n && nc >= 0 && nc < m && grid[nr][nc] == '1') {
                r = nr; col = nc;
                if (!visited[r*m+col]) { visited[r*m+col] = true; ++seen; }
            }
        }
    }
    if (seen != cells || r != er || col != ec) return fail();
    double baseline = 12.0 * cells * max(n,m);
    double x = s.size();
    double low = 60 * max(0.0, 2 - x / baseline);
    double points = x == 0 ? 100 : (low <= 60 ? low : min(100.0, 60 + log(baseline / x)));
    printf("POINTS %.10f\n", points);
}
