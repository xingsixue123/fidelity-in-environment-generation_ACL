// Problem 11: Palindrome Path.
#include "common.h"
using namespace std;

static double run(int argc, char** argv) {
    if (argc < 3) fail("usage");
    Reader in(argv[1]);
    if (!in.ok()) fail("cannot open input");
    int n = (int)in.needLL("n"), m = (int)in.needLL("m");
    vector<string> g(n);
    for (auto& r : g) {
        if (!in.token(r, 100)) fail("bad input");
    }
    int sr = (int)in.needLL("sr") - 1, sc = (int)in.needLL("sc") - 1, er = (int)in.needLL("er") - 1, ec = (int)in.needLL("ec") - 1;
    long long b = 0;
    for (auto& r : g)
        for (char ch : r) b += (ch == '1');
    // reachability of blank cells from the start (4-neighbourhood over blank cells)
    vector<char> vis(n * m, 0);
    {
        vector<int> st{sr * m + sc};
        vis[sr * m + sc] = 1;
        const int dr[4] = {-1, 1, 0, 0}, dc[4] = {0, 0, -1, 1};
        while (!st.empty()) {
            int c = st.back();
            st.pop_back();
            for (int d = 0; d < 4; d++) {
                int i = c / m + dr[d], j = c % m + dc[d];
                if (i < 0 || j < 0 || i >= n || j >= m || g[i][j] != '1' || vis[i * m + j]) continue;
                vis[i * m + j] = 1;
                st.push_back(i * m + j);
            }
        }
    }
    long long reach = 0;
    for (int i = 0; i < n * m; i++) reach += vis[i];
    bool feasible = (reach == b);  // every blank cell reachable (and then the exit is reachable too)
    // optional reference file: "F <len>" (feasible, a palindrome of that length was constructed) / "I" (infeasible)
    if (argc >= 4) {
        Reader rf(argv[3]);
        string t;
        if (rf.ok() && rf.token(t, 16)) {
            if (t == "I") feasible = false;
            else if (t == "F") feasible = true;
        }
    }

    // read whole contestant output (bounded)
    FILE* f = fopen(argv[2], "rb");
    if (!f) fail("cannot open output");
    string s;
    {
        char buf[1 << 16];
        size_t k;
        while ((k = fread(buf, 1, sizeof buf, f)) > 0) {
            s.append(buf, k);
            if (s.size() > 4000000) {
                fclose(f);
                fail("output far too long");
            }
        }
        fclose(f);
    }
    while (!s.empty() && (s.back() == '\n' || s.back() == '\r' || s.back() == ' ' || s.back() == '\t')) s.pop_back();
    for (char ch : s)
        if (ch == ' ' || ch == '\n' || ch == '\r' || ch == '\t') fail("output must be a single line without inner whitespace");
    if (s == "-1") {
        if (feasible) fail("answered -1 but a solution exists");
        return 100;
    }
    if (!feasible) fail("instance is impossible but a move string was printed");
    if (s.size() > 1000000) fail("move sequence longer than 10^6");
    for (char ch : s)
        if (ch != 'L' && ch != 'R' && ch != 'U' && ch != 'D') fail("invalid character in move sequence");
    size_t L = s.size();
    for (size_t i = 0; i < L / 2; i++)
        if (s[i] != s[L - 1 - i]) fail("move sequence is not a palindrome");
    vector<char> seen(n * m, 0);
    int r = sr, c = sc;
    seen[r * m + c] = 1;
    long long cnt = 1;
    for (char ch : s) {
        int nr = r, nc = c;
        if (ch == 'L') nc--;
        else if (ch == 'R') nc++;
        else if (ch == 'U') nr--;
        else nr++;
        if (nr >= 0 && nc >= 0 && nr < n && nc < m && g[nr][nc] == '1') {
            r = nr;
            c = nc;
        }
        if (!seen[r * m + c]) {
            seen[r * m + c] = 1;
            cnt++;
        }
    }
    if (cnt != b) fail("not all blank cells are visited");
    if (r != er || c != ec) fail("walk does not end at the exit");
    if (L == 0) return 100;
    double x = (double)L;
    double B = 12.0 * (double)b * (double)max(n, m);
    double Lx = 60.0 * max(0.0, 2.0 - x / B);
    if (Lx <= 60.0) return Lx;
    return upperBranch(B, x);
}
int main(int argc, char** argv) { return guardedMain([&] { return run(argc, argv); }); }
