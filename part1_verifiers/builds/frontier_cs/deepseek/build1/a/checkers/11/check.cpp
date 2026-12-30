#include <bits/stdc++.h>
using namespace std;

static void pts(long double p) {
    if (!isfinite((double)p)) p = 0;
    if (p < 0) p = 0;
    if (p > 100) p = 100;
    cout.setf(ios::fixed);
    cout << setprecision(10) << "POINTS " << (double)p << "\n";
}

static long long fileSize(const char* path) {
    ifstream f(path, ios::binary | ios::ate);
    if (!f) return -1;
    return (long long)f.tellg();
}

int main(int argc, char** argv) {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);
    if (argc < 3) { pts(0); return 0; }
    if (fileSize(argv[2]) < 0 || fileSize(argv[2]) > 10'000'000) { pts(0); return 0; }
    ifstream in(argv[1]), out(argv[2]);
    if (!in || !out) { pts(0); return 0; }
    int n, m;
    if (!(in >> n >> m) || n < 1 || m < 1) { pts(0); return 0; }
    vector<string> g(n);
    for (int i = 0; i < n; ++i) if (!(in >> g[i])) { pts(0); return 0; }
    int sr, sc, er, ec;
    if (!(in >> sr >> sc >> er >> ec)) { pts(0); return 0; }
    --sr; --sc; --er; --ec;
    if (sr < 0 || sr >= n || sc < 0 || sc >= m || er < 0 || er >= n ||
        ec < 0 || ec >= m || g[sr][sc] != '1' || g[er][ec] != '1') {
        pts(0); return 0;
    }

    long long b = 0;
    for (auto &s : g) for (char c : s) if (c == '1') ++b;

    auto connectedAll = [&]() -> bool {
        vector<vector<char>> vis(n, vector<char>(m, 0));
        queue<pair<int,int>> q;
        q.push({sr, sc}); vis[sr][sc] = 1;
        int seen = 0;
        const int dr[4] = {-1,1,0,0}, dc[4] = {0,0,-1,1};
        while (!q.empty()) {
            auto [r,c] = q.front(); q.pop(); ++seen;
            for (int d = 0; d < 4; ++d) {
                int nr = r + dr[d], nc = c + dc[d];
                if (nr >= 0 && nr < n && nc >= 0 && nc < m && g[nr][nc] == '1' && !vis[nr][nc]) {
                    vis[nr][nc] = 1; q.push({nr, nc});
                }
            }
        }
        return seen == b && vis[er][ec];
    };

    // The output is specified as one line.  Be strict about the line contents,
    // but tolerate additional empty lines/whitespace after it.
    string line;
    if (!getline(out, line)) line.clear();
    if (!line.empty() && line.back() == '\r') line.pop_back();
    // If the first getline consumed an empty line, that is the intended empty move string.
    string rest, tmp;
    while (getline(out, tmp)) {
        if (!tmp.empty() && tmp.back() == '\r') tmp.pop_back();
        rest += tmp;
    }
    for (char c : rest) {
        if (!isspace((unsigned char)c)) { pts(0); return 0; }
    }

    if (line == "-1") {
        // It is impossible to visit a traversable cell outside the start component.
        pts(connectedAll() ? 0 : 100);
        return 0;
    }
    if ((long long)line.size() > 1000000LL) { pts(0); return 0; }
    for (char c : line) {
        if (c != 'L' && c != 'R' && c != 'U' && c != 'D') { pts(0); return 0; }
    }
    int L = (int)line.size();
    for (int i = 0; i < L; ++i) {
        if (line[i] != line[L - 1 - i]) { pts(0); return 0; }
    }

    const int dr[4] = {-1,1,0,0}, dc[4] = {0,0,-1,1};
    auto dirId = [](char c) {
        if (c == 'U') return 0;
        if (c == 'D') return 1;
        if (c == 'L') return 2;
        return 3;
    };
    vector<vector<char>> vis(n, vector<char>(m, 0));
    int r = sr, c = sc;
    vis[r][c] = 1;
    for (char ch : line) {
        int d = dirId(ch);
        int nr = r + dr[d], nc = c + dc[d];
        if (nr >= 0 && nr < n && nc >= 0 && nc < m && g[nr][nc] == '1') {
            r = nr; c = nc;
        }
        vis[r][c] = 1;
    }
    if (r != er || c != ec) { pts(0); return 0; }
    for (int i = 0; i < n; ++i) for (int j = 0; j < m; ++j) {
        if (g[i][j] == '1' && !vis[i][j]) { pts(0); return 0; }
    }

    if (L == 0) { pts(100); return 0; }
    long double B = 12.0L * (long double)b * (long double)max(n, m);
    long double low = 60.0L * max((long double)0, 2.0L - (long double)L / B);
    long double P;
    if (low <= 60.0L) {
        P = low;
    } else {
        long double ratio = B / (long double)L;
        P = min((long double)100, 60.0L + logl(ratio));
    }
    pts(P);
    return 0;
}
