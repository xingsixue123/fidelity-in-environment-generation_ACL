#include <bits/stdc++.h>
using namespace std;

int main(int argc, char **argv) {
    ios::sync_with_stdio(false); cin.tie(nullptr);
    try {
        if (argc < 4) { cout << "POINTS 0\n"; return 0; }
        ifstream in(argv[1]), ref(argv[3]);
        int n, m; if (!(in >> n >> m) || n < 1 || m < 1 || n > 30 || m > 30) throw 1;
        vector<string> g(n); for (string &row : g) if (!(in >> row) || int(row.size()) != m) throw 1;
        int sr, sc, er, ec; if (!(in >> sr >> sc >> er >> ec)) throw 1;
        --sr; --sc; --er; --ec;
        int b = 0; for (auto &row : g) for (char c : row) b += c == '1';
        int possible = 1; if (!(ref >> possible)) possible = 1;
        ifstream out(argv[2], ios::binary);
        string data((istreambuf_iterator<char>(out)), istreambuf_iterator<char>());
        if (!data.empty() && data.back() == '\n') data.pop_back();
        if (!data.empty() && data.back() == '\r') data.pop_back();
        if (data.find_first_of("\r\n") != string::npos) { cout << "POINTS 0\n"; return 0; }
        if (data == "-1") {
            cout << "POINTS " << (possible ? 0 : 100) << '\n';
            return 0;
        }
        if (data.size() > 1000000 || data.find_first_not_of("LRUD") != string::npos) { cout << "POINTS 0\n"; return 0; }
        for (size_t i = 0, j = data.size(); i < j / 2; ++i)
            if (data[i] != data[j - 1 - i]) { cout << "POINTS 0\n"; return 0; }
        vector<unsigned char> visited(n * m);
        int x = sr, y = sc;
        if (g[x][y] == '1') visited[x * m + y] = 1;
        for (char c : data) {
            int nx = x, ny = y;
            if (c == 'L') --ny; else if (c == 'R') ++ny;
            else if (c == 'U') --nx; else ++nx;
            if (nx >= 0 && nx < n && ny >= 0 && ny < m && g[nx][ny] == '1') { x = nx; y = ny; }
            if (g[x][y] == '1') visited[x * m + y] = 1;
        }
        if (x != er || y != ec || accumulate(visited.begin(), visited.end(), 0) != b) { cout << "POINTS 0\n"; return 0; }
        long long len = data.size();
        double points;
        if (len == 0) points = 100;
        else {
            double B = 12.0 * b * max(n, m);
            double low = 60.0 * max(0.0, 2.0 - len / B);
            points = low <= 60 ? low : min(100.0, 60.0 + log(B / len));
        }
        cout << fixed << setprecision(10) << "POINTS " << points << '\n';
    } catch (...) { cout << "POINTS 0\n"; }
}
