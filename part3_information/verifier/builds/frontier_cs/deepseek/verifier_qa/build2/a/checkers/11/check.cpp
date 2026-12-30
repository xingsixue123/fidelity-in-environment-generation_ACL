#include <bits/stdc++.h>
using namespace std;

int main(int argc, char** argv) {
    if (argc < 3) return 1;
    ifstream fin(argv[1]);
    if (!fin) { printf("POINTS 0\n"); return 0; }
    int n, m;
    if (!(fin >> n >> m) || n < 1 || n > 30 || m < 1 || m > 30) { printf("POINTS 0\n"); return 0; }
    vector<string> g(n);
    for (int i = 0; i < n; ++i) if (!(fin >> g[i]) || (int)g[i].size() != m) { printf("POINTS 0\n"); return 0; }
    int sr, sc, er, ec;
    if (!(fin >> sr >> sc >> er >> ec)) { printf("POINTS 0\n"); return 0; }
    --sr; --sc; --er; --ec;
    if (sr < 0 || sr >= n || sc < 0 || sc >= m || er < 0 || er >= n || ec < 0 || ec >= m) { printf("POINTS 0\n"); return 0; }
    if (g[sr][sc] != '1' || g[er][ec] != '1') { printf("POINTS 0\n"); return 0; }
    long long b = 0;
    for (auto &row : g) for (char c : row) if (c == '1') ++b;
    if (b == 0) { printf("POINTS 0\n"); return 0; }

    // Read contestant output, with a bound.  Only the first line is kept.
    string first;
    bool extraNonBlank = false;
    bool firstTooLong = false;
    {
        FILE* fout = fopen(argv[2], "rb");
        if (!fout) { printf("POINTS 0\n"); return 0; }
        int ch;
        while ((ch = fgetc(fout)) != EOF && ch != '\n') {
            if (first.size() > 1000010) { firstTooLong = true; break; }
            first.push_back((char)ch);
        }
        if (firstTooLong) { fclose(fout); printf("POINTS 0\n"); return 0; }
        while ((ch = fgetc(fout)) != EOF) {
            if (!isspace((unsigned char)ch)) { extraNonBlank = true; break; }
        }
        fclose(fout);
        if (!first.empty() && first.back() == '\r') first.pop_back();
    }
    // Connected reachability of all blank cells from the start.
    vector<char> reach(n * m, 0);
    {
        deque<pair<int,int>> dq;
        reach[sr * m + sc] = 1; dq.push_back({sr, sc});
        const int dx[4] = {-1, 1, 0, 0};
        const int dy[4] = {0, 0, -1, 1};
        while (!dq.empty()) {
            auto [x, y] = dq.front(); dq.pop_front();
            for (int d = 0; d < 4; ++d) {
                int nx = x + dx[d], ny = y + dy[d];
                if (nx < 0 || nx >= n || ny < 0 || ny >= m) continue;
                if (g[nx][ny] != '1' || reach[nx * m + ny]) continue;
                reach[nx * m + ny] = 1; dq.push_back({nx, ny});
            }
        }
    }
    bool allReachable = reach[er * m + ec];
    for (int i = 0; i < n && allReachable; ++i)
        for (int j = 0; j < m; ++j)
            if (g[i][j] == '1' && !reach[i * m + j]) { allReachable = false; break; }

    if (first == "-1") {
        if (extraNonBlank) { printf("POINTS 0\n"); return 0; }
        if (!allReachable) { printf("POINTS 100.0000000000\n"); return 0; }
        printf("POINTS 0\n");
        return 0;
    }
    if (extraNonBlank) { printf("POINTS 0\n"); return 0; }
    if (first.size() > 1000000) { printf("POINTS 0\n"); return 0; }

    const string &seq = first;
    int L = (int)seq.size();
    for (int i = 0; i < L / 2; ++i) if (seq[i] != seq[L - 1 - i]) { printf("POINTS 0\n"); return 0; }

    vector<char> visited(n * m, 0);
    int x = sr, y = sc;
    visited[x * m + y] = 1;
    auto step = [&](char c) {
        int dx = 0, dy = 0;
        if (c == 'L') dy = -1;
        else if (c == 'R') dy = 1;
        else if (c == 'U') dx = -1;
        else if (c == 'D') dx = 1;
        else { return; }
        int nx = x + dx, ny = y + dy;
        if (nx >= 0 && nx < n && ny >= 0 && ny < m && g[nx][ny] == '1') { x = nx; y = ny; }
    };
    for (char c : seq) {
        step(c);
        visited[x * m + y] = 1;
    }
    if (x != er || y != ec) { printf("POINTS 0\n"); return 0; }
    for (int i = 0; i < n; ++i) for (int j = 0; j < m; ++j)
        if (g[i][j] == '1' && !visited[i * m + j]) { printf("POINTS 0\n"); return 0; }

    double B = 12.0 * (double)b * (double)max(n, m);
    double P;
    if (L == 0) P = 100.0;
    else {
        double Lb = 60.0 * max(0.0, 2.0 - (double)L / B);
        if (Lb <= 60.0) P = Lb;
        else P = min(100.0, 60.0 + log(B / (double)L));
    }
    if (!isfinite(P)) P = 0.0;
    P = max(0.0, min(100.0, P));
    printf("POINTS %.10f\n", P);
    return 0;
}
