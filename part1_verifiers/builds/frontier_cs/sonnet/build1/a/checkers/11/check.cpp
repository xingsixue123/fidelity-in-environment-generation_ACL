// Checker for 11 "Palindrome Path".
// usage: check <input> <output> <reference>   (reference unused: feasibility = connectivity of the blank cells)
#include <bits/stdc++.h>
using namespace std;

static void finish(double pts, const string& msg) {
    if (!(pts >= 0)) pts = 0;
    if (pts > 100) pts = 100;
    printf("%s\nPOINTS %.6f\n", msg.c_str(), pts);
    exit(0);
}
static bool readAll(const char* path, string& s, size_t cap) {
    FILE* f = fopen(path, "rb");
    if (!f) return false;
    char buf[1 << 16];
    size_t k;
    while ((k = fread(buf, 1, sizeof buf, f)) > 0) {
        if (s.size() + k > cap) { s.append(buf, min(k, cap + 1 - s.size())); fclose(f); return true; }
        s.append(buf, k);
    }
    fclose(f);
    return true;
}

int main(int argc, char** argv) {
    if (argc < 3) { printf("POINTS 0\n"); return 0; }
    string in, out;
    readAll(argv[1], in, 1 << 20);
    istringstream is(in);
    int n, m;
    if (!(is >> n >> m)) finish(0, "bad input");
    vector<string> g(n);
    for (int i = 0; i < n; i++) if (!(is >> g[i])) finish(0, "bad input");
    int sr, sc, er, ec;
    if (!(is >> sr >> sc >> er >> ec)) finish(0, "bad input");
    sr--; sc--; er--; ec--;
    int b = 0;
    for (auto& r : g) for (char ch : r) b += (ch == '1');

    // feasibility: every blank cell must be reachable from the start (the exit is blank, hence also reachable then)
    vector<vector<char>> seen(n, vector<char>(m, 0));
    {
        vector<pair<int, int>> st = {{sr, sc}};
        seen[sr][sc] = 1;
        int cnt = 1;
        const int dr[4] = {-1, 1, 0, 0}, dc[4] = {0, 0, -1, 1};
        while (!st.empty()) {
            auto [r, c] = st.back(); st.pop_back();
            for (int d = 0; d < 4; d++) {
                int nr = r + dr[d], nc = c + dc[d];
                if (nr < 0 || nr >= n || nc < 0 || nc >= m || g[nr][nc] != '1' || seen[nr][nc]) continue;
                seen[nr][nc] = 1; cnt++; st.push_back({nr, nc});
            }
        }
        // cnt == b iff connected
        if (cnt != b) {
            // infeasible instance: only "-1" is a correct answer
            readAll(argv[2], out, 1 << 22);
            size_t i = 0, e = out.size();
            while (i < e && isspace((unsigned char)out[i])) i++;
            while (e > i && isspace((unsigned char)out[e - 1])) e--;
            if (out.substr(i, e - i) == "-1") finish(100, "correct: no solution exists");
            finish(0, "instance is infeasible but output is not -1");
        }
    }
    out.clear();
    if (!readAll(argv[2], out, 1 << 22) || out.size() > (1u << 22)) finish(0, "unreadable or too large output");
    size_t i = 0, e = out.size();
    while (i < e && isspace((unsigned char)out[i])) i++;
    while (e > i && isspace((unsigned char)out[e - 1])) e--;
    string S = out.substr(i, e - i);
    if (S == "-1") finish(0, "claimed -1 but a solution exists");
    for (char ch : S) if (ch != 'L' && ch != 'R' && ch != 'U' && ch != 'D') finish(0, "illegal character in output");
    if (S.size() > 1000000) finish(0, "sequence longer than 10^6");
    size_t k = S.size();
    for (size_t j = 0; j < k / 2; j++) if (S[j] != S[k - 1 - j]) finish(0, "not a palindrome");
    // simulate
    int r = sr, c = sc, visited = 1;
    vector<vector<char>> vis(n, vector<char>(m, 0));
    vis[r][c] = 1;
    for (char ch : S) {
        int nr = r, nc = c;
        if (ch == 'L') nc--;
        else if (ch == 'R') nc++;
        else if (ch == 'U') nr--;
        else nr++;
        if (nr >= 0 && nr < n && nc >= 0 && nc < m && g[nr][nc] == '1') { r = nr; c = nc; }
        if (!vis[r][c]) { vis[r][c] = 1; visited++; }
    }
    if (visited != b) finish(0, "not all blank cells visited");
    if (r != er || c != ec) finish(0, "does not end at the exit cell");
    double x = (double)k, B = 12.0 * b * max(n, m), P;
    if (k == 0) P = 100;
    else {
        double L = 60.0 * max(0.0, 2.0 - x / B);
        if (L <= 60.0) P = L;
        else P = min(100.0, 60.0 + log(B / x));
    }
    char msg[100];
    snprintf(msg, sizeof msg, "len=%zu B=%.0f", k, B);
    finish(P, msg);
}
