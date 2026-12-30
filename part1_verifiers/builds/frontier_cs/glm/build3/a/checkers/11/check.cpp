#include <bits/stdc++.h>
using namespace std;

static string read_all(const string &path) {
    ifstream in(path);
    if (!in) return "";
    ostringstream ss;
    ss << in.rdbuf();
    return ss.str();
}

static string trim(const string &s) {
    size_t l = 0, r = s.size();
    while (l < r && isspace((unsigned char)s[l])) l++;
    while (r > l && isspace((unsigned char)s[r - 1])) r--;
    return s.substr(l, r - l);
}

static void print_points(double p) {
    p = max(0.0, min(100.0, p));
    cout << fixed << setprecision(6) << p << std::endl;
    cout.flush();
}

int main(int argc, char **argv) {
    if (argc != 4) {
        print_points(0);
        return 0;
    }
    ifstream in(argv[1]);
    if (!in) {
        print_points(0);
        return 0;
    }
    int n, m, sr, sc, er, ec;
    in >> n >> m;
    if (n < 1 || m < 1 || n > 30 || m > 30) {
        print_points(0);
        return 0;
    }
    vector<string> g(n);
    for (int i = 0; i < n; i++) in >> g[i];
    if (!(in >> sr >> sc >> er >> ec)) {
        print_points(0);
        return 0;
    }
    sr--; sc--; er--; ec--;
    if (sr < 0 || sr >= n || sc < 0 || sc >= m || er < 0 || er >= n || ec < 0 || ec >= m ||
        g[sr][sc] != '1' || g[er][ec] != '1') {
        print_points(0);
        return 0;
    }

    vector<vector<bool>> blank(n, vector<bool>(m, false));
    int b = 0;
    for (int i = 0; i < n; i++) {
        if ((int)g[i].size() != m) {
            print_points(0);
            return 0;
        }
        for (int j = 0; j < m; j++) {
            if (g[i][j] == '1') {
                blank[i][j] = true;
                b++;
            } else if (g[i][j] != '0') {
                print_points(0);
                return 0;
            }
        }
    }

    vector<vector<bool>> reach(n, vector<bool>(m, false));
    queue<pair<int,int>> q;
    q.push({sr, sc});
    reach[sr][sc] = true;
    while (!q.empty()) {
        auto [x, y] = q.front(); q.pop();
        const int dx[] = {-1, 1, 0, 0};
        const int dy[] = {0, 0, -1, 1};
        for (int d = 0; d < 4; d++) {
            int nx = x + dx[d], ny = y + dy[d];
            if (nx >= 0 && nx < n && ny >= 0 && ny < m && blank[nx][ny] && !reach[nx][ny]) {
                reach[nx][ny] = true;
                q.push({nx, ny});
            }
        }
    }
    bool connected = true;
    for (int i = 0; i < n && connected; i++) {
        for (int j = 0; j < m; j++) {
            if (blank[i][j] && !reach[i][j]) {
                connected = false;
                break;
            }
        }
    }

    string s = trim(read_all(argv[2]));
    if (s == "-1") {
        print_points(connected ? 0.0 : 100.0);
        return 0;
    }
    if (s.size() > 1000000 || s.empty()) {
        if (s.empty() && b == 1 && sr == er && sc == ec) {
            print_points(100.0);
        } else {
            print_points(0.0);
        }
        return 0;
    }
    for (char ch : s) {
        if (ch != 'L' && ch != 'R' && ch != 'U' && ch != 'D') {
            print_points(0);
            return 0;
        }
    }

    int x = sr, y = sc;
    vector<vector<bool>> vis(n, vector<bool>(m, false));
    vis[x][y] = true;
    for (char ch : s) {
        int nx = x, ny = y;
        if (ch == 'L') ny--;
        else if (ch == 'R') ny++;
        else if (ch == 'U') nx--;
        else nx++;
        if (nx >= 0 && nx < n && ny >= 0 && ny < m && blank[nx][ny]) {
            x = nx; y = ny;
        }
        vis[x][y] = true;
    }
    bool valid = (x == er && y == ec);
    for (int i = 0; i < n && valid; i++) {
        for (int j = 0; j < m; j++) {
            if (blank[i][j] && !vis[i][j]) {
                valid = false;
                break;
            }
        }
    }
    if (!valid) {
        print_points(0);
        return 0;
    }

    if (s.empty()) {
        print_points(100.0);
        return 0;
    }
    long long B = 12LL * b * max(n, m);
    long long len = static_cast<long long>(s.size());
    double low = 60.0 * max(0.0, 2.0 - static_cast<double>(len) / B);
    double points;
    if (low <= 60.0) points = low;
    else points = min(100.0, 60.0 + log(static_cast<double>(B) / len));
    print_points(points);
    return 0;
}
