// Checker for problem 11 (Palindrome Path).  usage: check <input> <output> <reference>
// reference file (optional): the word "solvable" or "unsolvable".  If absent, solvability is decided by
// connectivity of the blank cells (an instance whose blank cells are not all reachable is unsolvable).
#include <bits/stdc++.h>
using namespace std;

static void finish(double pts, const char* msg) {
    if (!(pts >= 0)) pts = 0;
    if (pts > 100) pts = 100;
    printf("%s\nPOINTS %.6f\n", msg, pts);
    exit(0);
}
static string slurp(const char* path, size_t cap) {
    string s;
    FILE* f = fopen(path, "rb");
    if (!f) return s;
    char buf[1 << 16];
    size_t n;
    while ((n = fread(buf, 1, sizeof buf, f)) > 0) {
        s.append(buf, n);
        if (s.size() > cap) break;
    }
    fclose(f);
    return s;
}

int main(int argc, char** argv) {
    if (argc < 3) finish(0, "usage");
    string in = slurp(argv[1], 1 << 20);
    istringstream is(in);
    int n, m;
    is >> n >> m;
    vector<string> g(n);
    for (auto& r : g) is >> r;
    int sr, sc, er, ec;
    is >> sr >> sc >> er >> ec;
    sr--; sc--; er--; ec--;
    int b = 0;
    for (auto& r : g) for (char c : r) b += (c == '1');
    // reachability of blank cells from S
    vector<char> seen(n * m, 0);
    {
        deque<int> q;
        q.push_back(sr * m + sc);
        seen[sr * m + sc] = 1;
        int dx[4] = {1, -1, 0, 0}, dy[4] = {0, 0, 1, -1};
        while (!q.empty()) {
            int u = q.front(); q.pop_front();
            for (int d = 0; d < 4; d++) {
                int x = u / m + dx[d], y = u % m + dy[d];
                if (x < 0 || x >= n || y < 0 || y >= m || g[x][y] != '1' || seen[x * m + y]) continue;
                seen[x * m + y] = 1;
                q.push_back(x * m + y);
            }
        }
    }
    bool connected = true;
    for (int i = 0; i < n; i++) for (int j = 0; j < m; j++) if (g[i][j] == '1' && !seen[i * m + j]) connected = false;
    bool solvable = connected;
    if (argc >= 4) {
        string r = slurp(argv[3], 1 << 12);
        if (r.find("unsolvable") != string::npos) solvable = false;
        else if (r.find("solvable") != string::npos) solvable = true;
    }

    string out = slurp(argv[2], (size_t)8 << 20);
    // split into first line and the rest
    size_t e = out.find('\n');
    string first = out.substr(0, e == string::npos ? out.size() : e);
    string rest = e == string::npos ? "" : out.substr(e + 1);
    for (char c : rest)
        if (!isspace((unsigned char)c)) finish(0, "extra content after the first line");
    while (!first.empty() && isspace((unsigned char)first.back())) first.pop_back();
    size_t st = 0;
    while (st < first.size() && isspace((unsigned char)first[st])) st++;
    first = first.substr(st);
    if (first == "-1") {
        if (!solvable) finish(100, "valid impossibility");
        finish(0, "claimed impossible but a solution exists");
    }
    if (first.size() > 1000000) finish(0, "too long");
    for (char c : first)
        if (c != 'L' && c != 'R' && c != 'U' && c != 'D') finish(0, "illegal character");
    int k = first.size();
    for (int i = 0; i < k; i++)
        if (first[i] != first[k - 1 - i]) finish(0, "not a palindrome");
    int x = sr, y = sc;
    vector<char> vis(n * m, 0);
    vis[x * m + y] = 1;
    for (char c : first) {
        int nx = x, ny = y;
        if (c == 'L') ny--;
        else if (c == 'R') ny++;
        else if (c == 'U') nx--;
        else nx++;
        if (nx >= 0 && nx < n && ny >= 0 && ny < m && g[nx][ny] == '1') { x = nx; y = ny; }
        vis[x * m + y] = 1;
    }
    if (x != er || y != ec) finish(0, "does not end at the exit");
    for (int i = 0; i < n; i++) for (int j = 0; j < m; j++)
        if (g[i][j] == '1' && !vis[i * m + j]) finish(0, "not all blank cells visited");
    double B = 12.0 * b * max(n, m), xx = k, P;
    if (k == 0) P = 100;
    else {
        double L = 60.0 * max(0.0, 2.0 - xx / B);
        if (L <= 60.0) P = L;
        else P = min(100.0, 60.0 + log(B / xx));
    }
    fprintf(stderr, "len=%d B=%.0f\n", k, B);
    finish(P, "ok");
}
