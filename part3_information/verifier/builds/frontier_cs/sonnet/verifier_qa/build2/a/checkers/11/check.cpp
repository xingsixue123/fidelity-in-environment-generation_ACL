// Checker for problem 11 (Palindrome Path).
// usage: check <input> <contestant output> <reference (unused)>
#include <bits/stdc++.h>
using namespace std;

static void finish(double pts, const string& msg) {
    printf("%s\n", msg.c_str());
    if (pts < 0) pts = 0;
    if (pts > 100) pts = 100;
    printf("POINTS %.6f\n", pts);
    exit(0);
}

int n, m;
vector<string> g;
int sr, sc, er, ec;

// Decide existence of a valid palindrome walk (verified by exhaustive search on small grids):
// all blank cells form one 4-connected component, and the pair search (forward walker from
// start, backward walker from exit, same direction string) can reach a meeting state.
static bool solutionExists() {
    vector<int> id(n * m, -1);
    int b = 0;
    for (int i = 0; i < n; i++)
        for (int j = 0; j < m; j++)
            if (g[i][j] == '1') id[i * m + j] = b++;
    if (b == 0) return false;
    int dr[4] = {0, 0, -1, 1}, dc[4] = {-1, 1, 0, 0};
    vector<array<int, 4>> f(b);
    vector<array<array<int, 2>, 4>> pre(b);
    vector<array<int, 4>> prc(b);
    for (auto& a : prc) a.fill(0);
    for (int i = 0; i < n; i++)
        for (int j = 0; j < m; j++) {
            int u = id[i * m + j];
            if (u < 0) continue;
            for (int d = 0; d < 4; d++) {
                int r = i + dr[d], c = j + dc[d];
                int w = u;
                if (r >= 0 && r < n && c >= 0 && c < m && id[r * m + c] >= 0) w = id[r * m + c];
                f[u][d] = w;
            }
        }
    for (int u = 0; u < b; u++)
        for (int d = 0; d < 4; d++) {
            int w = f[u][d];
            pre[w][d][prc[w][d]++] = u;
        }
    // connectivity
    {
        vector<char> seen(b, 0);
        vector<int> st;
        int s0 = id[(sr - 1) * m + (sc - 1)];
        st.push_back(s0);
        seen[s0] = 1;
        int cnt = 1;
        while (!st.empty()) {
            int u = st.back();
            st.pop_back();
            for (int d = 0; d < 4; d++) {
                int w = f[u][d];
                if (!seen[w]) { seen[w] = 1; cnt++; st.push_back(w); }
            }
        }
        if (cnt != b) return false;
    }
    int s = id[(sr - 1) * m + (sc - 1)], e = id[(er - 1) * m + (ec - 1)];
    vector<char> vis((size_t)b * b, 0);
    vector<int> q;
    q.push_back(s * b + e);
    vis[(size_t)s * b + e] = 1;
    for (size_t qi = 0; qi < q.size(); qi++) {
        int u = q[qi] / b, v = q[qi] % b;
        if (u == v) return true;
        for (int c = 0; c < 4; c++) if (f[u][c] == v) return true;
        for (int d = 0; d < 4; d++) {
            int u2 = f[u][d];
            for (int k = 0; k < prc[v][d]; k++) {
                int v2 = pre[v][d][k];
                size_t key = (size_t)u2 * b + v2;
                if (!vis[key]) { vis[key] = 1; q.push_back((int)key); }
            }
        }
    }
    return false;
}

int main(int argc, char** argv) {
    if (argc < 3) { printf("usage\nPOINTS 0\n"); return 0; }
    {
        ifstream in(argv[1]);
        if (!(in >> n >> m)) { printf("bad input\nPOINTS 0\n"); return 0; }
        g.resize(n);
        for (int i = 0; i < n; i++) in >> g[i];
        in >> sr >> sc >> er >> ec;
    }
    FILE* fo = fopen(argv[2], "rb");
    if (!fo) finish(0, "cannot open output");
    // first line (up to 1e6+1 chars)
    string line;
    bool gotNl = false;
    {
        int ch;
        while ((ch = fgetc(fo)) != EOF) {
            if (ch == '\n') { gotNl = true; break; }
            line.push_back((char)ch);
            if (line.size() > 1000002) finish(0, "first line too long");
        }
    }
    // rest must be whitespace only
    {
        long long total = 0;
        int ch;
        while ((ch = fgetc(fo)) != EOF) {
            if (!(ch == ' ' || ch == '\n' || ch == '\r' || ch == '\t' || ch == '\v' || ch == '\f'))
                finish(0, "extra non-whitespace output after the first line");
            if (++total > (1LL << 26)) finish(0, "excessive trailing output");
        }
    }
    fclose(fo);
    (void)gotNl;
    if (!line.empty() && line.back() == '\r') line.pop_back();

    if (line == "-1") {
        if (solutionExists()) finish(0, "claimed impossible but a solution exists");
        finish(100, "valid impossibility claim");
    }
    if (line.size() > 1000000) finish(0, "sequence longer than 1e6");
    long long k = (long long)line.size();
    for (long long i = 0; i < k / 2; i++)
        if (line[i] != line[k - 1 - i]) finish(0, "not a palindrome");
    // simulate
    int b = 0;
    for (int i = 0; i < n; i++)
        for (int j = 0; j < m; j++) if (g[i][j] == '1') b++;
    vector<char> vis(n * m, 0);
    int r = sr - 1, c = sc - 1;
    int visited = 1;
    vis[r * m + c] = 1;
    for (char ch : line) {
        int nr = r, nc = c;
        if (ch == 'L') nc--;
        else if (ch == 'R') nc++;
        else if (ch == 'U') nr--;
        else if (ch == 'D') nr++;
        else continue;  // any other character: no-op step
        if (nr < 0 || nr >= n || nc < 0 || nc >= m || g[nr][nc] != '1') continue;
        r = nr; c = nc;
        if (!vis[r * m + c]) { vis[r * m + c] = 1; visited++; }
    }
    if (visited != b) finish(0, "not all blank cells visited");
    if (r != er - 1 || c != ec - 1) finish(0, "does not end at exit");
    double x = (double)k;
    if (k == 0) finish(100, "empty walk, valid");
    double B = 12.0 * b * max(n, m);
    double L = 60.0 * max(0.0, 2.0 - x / B);
    double P;
    if (L <= 60.0) P = L;
    else P = min(100.0, 60.0 + log(B / x));
    char buf[200];
    snprintf(buf, sizeof buf, "valid walk, length %lld, B=%.0f", k, B);
    finish(P, buf);
}
