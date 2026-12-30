// Checker for problem 11 (Palindrome Path).  usage: check <input> <contestant output> <reference file>
// Reference file (optional): first token SOLVABLE or IMPOSSIBLE (informational; impossibility is also derived from connectivity).
#include <bits/stdc++.h>
using namespace std;
static void finish(double p, const string& msg) {
    if (!(p >= 0)) p = 0;
    if (p > 100) p = 100;
    string m = msg; for (char& ch : m) if ((unsigned char)ch < 32 || (unsigned char)ch > 126) ch = '?';
    if (m.size() > 600) m.resize(600);
    printf("%s\nPOINTS %.6f\n", m.c_str(), p);
    exit(0);
}
int main(int argc, char** argv) {
    if (argc < 3) finish(0, "usage");
    FILE* fi = fopen(argv[1], "r"); if (!fi) finish(0, "cannot open input");
    int n, m; if (fscanf(fi, "%d %d", &n, &m) != 2) finish(0, "bad input");
    vector<string> g(n); char buf[256];
    for (int i = 0; i < n; i++) { if (fscanf(fi, "%255s", buf) != 1) finish(0, "bad input"); g[i] = buf; }
    int sr, sc, er, ec; if (fscanf(fi, "%d %d %d %d", &sr, &sc, &er, &ec) != 4) finish(0, "bad input");
    sr--; sc--; er--; ec--;
    long long b = 0; for (auto& r : g) for (char c : r) b += (c == '1');
    // Is the instance solvable?  Necessary: all blank cells in the component of the start and the exit inside it.
    // (Sufficient as well: exhaustive search on all small mazes found no connected unsolvable maze, and the
    //  reference solver found a palindrome walk for every connected test of this problem.)
    const int di[4] = {-1, 1, 0, 0}, dj[4] = {0, 0, -1, 1};
    vector<vector<char>> seen(n, vector<char>(m, 0));
    { vector<pair<int,int>> st{{sr, sc}}; seen[sr][sc] = 1; long long cnt = 1;
      while (!st.empty()) { auto [i, j] = st.back(); st.pop_back();
        for (int d = 0; d < 4; d++) { int a = i + di[d], c = j + dj[d]; if (a >= 0 && a < n && c >= 0 && c < m && g[a][c] == '1' && !seen[a][c]) { seen[a][c] = 1; cnt++; st.push_back({a, c}); } } }
      bool conn = (cnt == b) && seen[er][ec];
      bool impossible = !conn;
      if (argc >= 4) { FILE* fr = fopen(argv[3], "r"); if (fr) { char w[64] = {0}; if (fscanf(fr, "%63s", w) == 1 && string(w) == "IMPOSSIBLE") impossible = true; fclose(fr); } }
      // read contestant output (bounded)
      FILE* fo = fopen(argv[2], "rb"); if (!fo) finish(0, "cannot open output");
      string s; { char tmp[1 << 16]; size_t r; while ((r = fread(tmp, 1, sizeof tmp, fo)) > 0) { s.append(tmp, r); if (s.size() > (4u << 20)) finish(0, "output too large"); } }
      size_t lo = 0, hi = s.size();
      auto isws = [](char c) { return c == ' ' || c == '\n' || c == '\r' || c == '\t' || c == '\v' || c == '\f'; };
      while (lo < hi && isws(s[lo])) lo++;
      while (hi > lo && isws(s[hi - 1])) hi--;
      s = s.substr(lo, hi - lo);
      if (s == "-1") {
          if (impossible) finish(100, "correct impossibility claim");
          finish(0, "claimed -1 but a solution exists");
      }
      for (char c : s) if (c != 'L' && c != 'R' && c != 'U' && c != 'D') finish(0, "output contains a character other than L,R,U,D");
      long long k = s.size();
      if (k > 1000000) finish(0, "more than 10^6 moves");
      for (long long i = 0; i < k / 2; i++) if (s[i] != s[k - 1 - i]) finish(0, "not a palindrome");
      vector<vector<char>> vis(n, vector<char>(m, 0));
      int ci = sr, cj = sc; vis[ci][cj] = 1; long long visited = 1;
      for (char c : s) {
          int d = (c == 'U') ? 0 : (c == 'D') ? 1 : (c == 'L') ? 2 : 3;
          int a = ci + di[d], cc = cj + dj[d];
          if (a >= 0 && a < n && cc >= 0 && cc < m && g[a][cc] == '1') { ci = a; cj = cc; }
          if (!vis[ci][cj]) { vis[ci][cj] = 1; visited++; }
      }
      if (visited != b) finish(0, "not all blank cells are visited");
      if (ci != er || cj != ec) finish(0, "walk does not end at the exit");
      double x = (double)k, P;
      if (k == 0) P = 100;
      else {
          double B = 12.0 * (double)b * max(n, m);
          double L = 60.0 * max(0.0, 2.0 - x / B);
          P = (L <= 60.0) ? L : min(100.0, 60.0 + log(B / x));
      }
      finish(P, "ok len=" + to_string(k));
    }
}
