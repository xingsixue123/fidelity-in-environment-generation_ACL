#include <bits/stdc++.h>
using namespace std;

struct Reader {
    FILE *f;
    string token;
    explicit Reader(const char *path) { f = fopen(path, "rb"); }
    ~Reader() { if (f) fclose(f); }
    bool next() {
        token.clear();
        if (!f) return false;
        int c;
        do {
            c = fgetc(f);
            if (c == EOF) return false;
        } while (isspace(c));
        do {
            if (token.size() > 1000) return false;
            token.push_back(char(c));
            c = fgetc(f);
        } while (c != EOF && !isspace(c));
        return true;
    }
    bool integer(long long &v) {
        if (!next()) return false;
        char *end = nullptr;
        errno = 0;
        v = strtoll(token.c_str(), &end, 10);
        return errno == 0 && end && *end == 0;
    }
};

static double score_map(long long k, long long n) {
    double low = 60.0 * max(0.0, (6.0 - double(k) / n) / 4.5);
    if (low <= 60.0) return low;
    return min(100.0, 60.0 + log(1.5 * n / k));
}

int main(int argc, char **argv) {
    ios::sync_with_stdio(false);
    if (argc != 4) { cout << "POINTS 0\n"; return 0; }
    ifstream in(argv[1]);
    int T;
    if (!(in >> T) || T < 1 || T > 10000) { cout << "POINTS 0\n"; return 0; }
    Reader out(argv[2]);
    double total = 0;
    for (int tc = 0; tc < T; ++tc) {
        long long nll, mll;
        in >> nll >> mll;
        int n = int(nll), m = int(mll);
        vector<pair<int,int>> edges(m);
        vector<vector<char>> adjacent(n + 1, vector<char>(n + 1, 0));
        for (auto &[a,b] : edges) {
            in >> a >> b;
            adjacent[a][b] = adjacent[b][a] = 1;
        }
        long long k;
        bool ok = out.integer(k) && k >= 1 && k <= 240;
        vector<vector<int>> grid;
        if (ok) {
            grid.assign(k, vector<int>(k));
            for (long long i = 0; i < k && ok; ++i) {
                long long q;
                ok = out.integer(q) && q == k;
            }
            vector<char> present(n + 1, 0);
            for (long long i = 0; i < k && ok; ++i) for (long long j = 0; j < k; ++j) {
                long long c;
                if (!out.integer(c) || c < 1 || c > n) { ok = false; break; }
                grid[i][j] = int(c);
                present[c] = 1;
            }
            for (int c = 1; c <= n; ++c) if (!present[c]) ok = false;
            vector<vector<char>> seen = adjacent;
            for (auto [a,b] : edges) seen[a][b] = seen[b][a] = 0;
            if (ok) for (long long i = 0; i < k && ok; ++i) for (long long j = 0; j < k; ++j) {
                const int di[2] = {1,0}, dj[2] = {0,1};
                for (int d = 0; d < 2; ++d) {
                    long long ni = i + di[d], nj = j + dj[d];
                    if (ni >= k || nj >= k) continue;
                    int a = grid[i][j], b = grid[ni][nj];
                    if (a == b) continue;
                    if (!adjacent[a][b]) { ok = false; break; }
                    seen[a][b] = seen[b][a] = 1;
                }
            }
            for (auto [a,b] : edges) if (!seen[a][b]) ok = false;
        }
        if (!ok) { cout << "POINTS 0\n"; return 0; }
        total += score_map(k, n);
    }
    string extra;
    if (out.next()) { cout << "POINTS 0\n"; return 0; }
    cout << setprecision(12) << "POINTS " << total / T << '\n';
}
