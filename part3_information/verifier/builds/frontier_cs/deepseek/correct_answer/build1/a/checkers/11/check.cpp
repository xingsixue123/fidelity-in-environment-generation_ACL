#include <bits/stdc++.h>
using namespace std;

static string readCapped(const string& path, size_t cap, bool& tooBig) {
    tooBig = false;
    ifstream f(path, ios::binary);
    string s;
    if (!f) return s;
    char buf[65536];
    while (f) {
        f.read(buf, sizeof(buf));
        streamsize got = f.gcount();
        if (got <= 0) break;
        if (s.size() + (size_t)got > cap) {
            tooBig = true;
            s.append(buf, (size_t)(cap - s.size()));
            break;
        }
        s.append(buf, (size_t)got);
    }
    return s;
}

int main(int argc, char** argv) {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);
    if (argc < 3) { cout << "POINTS 0\n"; return 0; }
    ifstream in(argv[1]);
    if (!in) { cout << "POINTS 0\n"; return 0; }
    int n, m;
    if (!(in >> n >> m)) { cout << "POINTS 0\n"; return 0; }
    vector<string> g(n);
    for (int i = 0; i < n; i++) in >> g[i];
    int sr, sc, er, ec;
    if (!(in >> sr >> sc >> er >> ec)) { cout << "POINTS 0\n"; return 0; }
    sr--; sc--; er--; ec--;
    if (n <= 0 || m <= 0 || sr < 0 || sr >= n || sc < 0 || sc >= m ||
        er < 0 || er >= n || ec < 0 || ec >= m) { cout << "POINTS 0\n"; return 0; }

    int b = 0;
    for (int i = 0; i < n; i++)
        for (int j = 0; j < m; j++)
            if (g[i][j] == '1') b++;

    // Connectivity from start.
    vector<vector<char>> vis(n, vector<char>(m, 0));
    queue<pair<int,int>> q;
    if (g[sr][sc] == '1') { vis[sr][sc] = 1; q.push({sr, sc}); }
    int reached = 0;
    const int dr[4] = {-1, 1, 0, 0};
    const int dc[4] = {0, 0, -1, 1};
    while (!q.empty()) {
        auto [r, c] = q.front(); q.pop();
        reached++;
        for (int d = 0; d < 4; d++) {
            int nr = r + dr[d], nc = c + dc[d];
            if (nr >= 0 && nr < n && nc >= 0 && nc < m && g[nr][nc] == '1' && !vis[nr][nc]) {
                vis[nr][nc] = 1;
                q.push({nr, nc});
            }
        }
    }
    bool possible = (g[sr][sc] == '1') && (reached == b) && vis[er][ec];

    bool tooBig = false;
    string data = readCapped(argv[2], 4u * 1000u * 1000u + 1024u, tooBig);
    if (tooBig) { cout << "POINTS 0\n"; return 0; }

    // Extract tokens.
    vector<string> tok;
    {
        size_t i = 0, L = data.size();
        while (i < L) {
            while (i < L && isspace((unsigned char)data[i])) i++;
            if (i >= L) break;
            size_t j = i;
            while (j < L && !isspace((unsigned char)data[j])) j++;
            tok.push_back(data.substr(i, j - i));
            if (tok.size() > 4) break;
            i = j;
        }
    }

    if (!tok.empty() && tok[0] == "-1") {
        if (tok.size() != 1) { cout << "POINTS 0\n"; return 0; }
        if (possible) { cout << "POINTS 0\n"; return 0; }
        cout << "POINTS 100\n";
        return 0;
    }
    if (tok.size() > 1) { cout << "POINTS 0\n"; return 0; }
    string s = tok.empty() ? string() : tok[0];
    if (s.size() > 1000000u) { cout << "POINTS 0\n"; return 0; }
    for (char ch : s) if (ch != 'L' && ch != 'R' && ch != 'U' && ch != 'D') {
        cout << "POINTS 0\n"; return 0;
    }
    // Palindrome check.
    for (size_t i = 0, j = s.size(); i < j; i++, j--)
        if (s[i] != s[j-1]) { cout << "POINTS 0\n"; return 0; }

    if (g[sr][sc] != '1') { cout << "POINTS 0\n"; return 0; }
    vector<vector<char>> seen(n, vector<char>(m, 0));
    int r = sr, c = sc;
    seen[r][c] = 1;
    for (char ch : s) {
        int nr = r, nc = c;
        if (ch == 'L') nc--;
        else if (ch == 'R') nc++;
        else if (ch == 'U') nr--;
        else nr++;
        if (nr >= 0 && nr < n && nc >= 0 && nc < m && g[nr][nc] == '1') {
            r = nr; c = nc;
        }
        seen[r][c] = 1;
    }
    if (r != er || c != ec) { cout << "POINTS 0\n"; return 0; }
    for (int i = 0; i < n; i++)
        for (int j = 0; j < m; j++)
            if (g[i][j] == '1' && !seen[i][j]) { cout << "POINTS 0\n"; return 0; }

    long long x = (long long)s.size();
    double B = 12.0 * (double)b * (double)max(n, m);
    double P;
    if (x == 0) P = 100.0;
    else {
        double Lw = 60.0 * max(0.0, 2.0 - (double)x / B);
        if (Lw <= 60.0) P = Lw;
        else P = min(100.0, 60.0 + log(B / (double)x));
    }
    if (!(P >= 0.0)) P = 0.0;
    if (P > 100.0) P = 100.0;
    cout.setf(ios::fixed); cout << setprecision(10) << "POINTS " << P << "\n";
    return 0;
}
