#include <bits/stdc++.h>
using namespace std;

struct Tokens {
    FILE *f;
    string next() {
        string s;
        int c;
        do {
            c = fgetc(f);
            if (c == EOF) return s;
        } while (isspace(c));
        do {
            if (s.size() > 32) return string("\xff", 1);
            s.push_back(char(c));
            c = fgetc(f);
        } while (c != EOF && !isspace(c));
        return s;
    }
    bool integer(long long &v) {
        string s = next();
        if (s.empty() || s.size() > 18) return false;
        char *e;
        errno = 0;
        v = strtoll(s.c_str(), &e, 10);
        return !errno && *e == 0;
    }
    bool done() {
        int c;
        do c = fgetc(f); while (c != EOF && isspace(c));
        return c == EOF;
    }
};

int main(int argc, char **argv) {
    auto fail = [] { puts("POINTS 0"); return 0; };
    if (argc < 3) return fail();
    ifstream in(argv[1]);
    int scenarios;
    if (!(in >> scenarios) || scenarios != 1) return fail();
    int n, m;
    in >> n >> m;
    vector<pair<int,int>> edges(m);
    vector<vector<bool>> adjacent(n + 1, vector<bool>(n + 1));
    for (auto &[a,b] : edges) {
        in >> a >> b;
        adjacent[a][b] = adjacent[b][a] = true;
    }
    FILE *f = fopen(argv[2], "rb");
    if (!f) return fail();
    Tokens out{f};
    long long k;
    if (!out.integer(k) || k < 1 || k > 240) { fclose(f); return fail(); }
    for (int i = 0; i < k; ++i) {
        long long q;
        if (!out.integer(q) || q != k) { fclose(f); return fail(); }
    }
    vector<vector<int>> grid(k, vector<int>(k));
    vector<bool> seen(n + 1);
    for (int i = 0; i < k; ++i) for (int j = 0; j < k; ++j) {
        long long c;
        if (!out.integer(c) || c < 1 || c > n) { fclose(f); return fail(); }
        grid[i][j] = c;
        seen[c] = true;
    }
    if (!out.done()) { fclose(f); return fail(); }
    fclose(f);
    for (int c = 1; c <= n; ++c) if (!seen[c]) return fail();
    vector<vector<bool>> realized(n + 1, vector<bool>(n + 1));
    for (int i = 0; i < k; ++i) for (int j = 0; j < k; ++j) {
        if (i + 1 < k) {
            int a = grid[i][j], b = grid[i+1][j];
            if (a != b && !adjacent[a][b]) return fail();
            realized[a][b] = realized[b][a] = true;
        }
        if (j + 1 < k) {
            int a = grid[i][j], b = grid[i][j+1];
            if (a != b && !adjacent[a][b]) return fail();
            realized[a][b] = realized[b][a] = true;
        }
    }
    for (auto [a,b] : edges) if (!realized[a][b]) return fail();
    double x = k, a = 1.5 * n;
    double low = 60 * max(0.0, (6 - x / n) / 4.5);
    double points = low <= 60 ? low : min(100.0, 60 + log(a / x));
    printf("POINTS %.10f\n", points);
}
