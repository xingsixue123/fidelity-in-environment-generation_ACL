// Checker for problem 11: palindromic move sequence visiting all blank cells.
// usage: check <input> <output> <reference(unused)>
#include "reader.h"
using namespace std;

int main(int argc, char** argv) {
    if (argc < 3) { emit_points(0); return 0; }
    try {
        Reader in(argv[1]);
        long long n, m;
        if (!in.readInt(n) || !in.readInt(m) || n < 1 || m < 1 || n > 1000 || m > 1000) { puts("bad input"); emit_points(0); return 0; }
        vector<string> g(n);
        for (auto& r : g) if (!in.token(r, 2000) || (long long)r.size() != m) { puts("bad input"); emit_points(0); return 0; }
        long long sr, sc, er, ec;
        if (!in.readInt(sr) || !in.readInt(sc) || !in.readInt(er) || !in.readInt(ec)) { puts("bad input"); emit_points(0); return 0; }
        sr--; sc--; er--; ec--;
        long long b = 0;
        for (auto& r : g) for (char c : r) if (c == '1') b++;
        // is every blank cell reachable from the start?  (connected  <=>  a palindromic walk exists)
        vector<char> seen(n * m, 0);
        vector<int> st;
        st.push_back((int)(sr * m + sc)); seen[sr * m + sc] = 1;
        long long reach = 0;
        const int dr[4] = {-1, 1, 0, 0}, dc[4] = {0, 0, -1, 1};
        while (!st.empty()) {
            int u = st.back(); st.pop_back(); reach++;
            int r = u / m, c = u % m;
            for (int d = 0; d < 4; d++) {
                int nr = r + dr[d], nc = c + dc[d];
                if (nr < 0 || nc < 0 || nr >= n || nc >= m || g[nr][nc] != '1' || seen[nr * m + nc]) continue;
                seen[nr * m + nc] = 1; st.push_back(nr * m + nc);
            }
        }
        bool possible = (reach == b) && seen[er * m + ec];

        // read the whole contestant output (at most ~1e6 chars are legal)
        string s;
        {
            Reader out(argv[2], 1 << 22);
            if (!out.opened()) { puts("cannot open output"); emit_points(0); return 0; }
            int c;
            while ((c = out.get()) >= 0) { s.push_back((char)c); if (s.size() > 3000000) break; }
            if (out.overflow || s.size() > 3000000) { puts("output too large"); emit_points(0); return 0; }
        }
        size_t i0 = 0, i1 = s.size();
        while (i0 < i1 && Reader::isws((unsigned char)s[i0])) i0++;
        while (i1 > i0 && Reader::isws((unsigned char)s[i1 - 1])) i1--;
        s = s.substr(i0, i1 - i0);
        if (s == "-1") {
            if (!possible) { puts("correct impossibility claim"); emit_points(100); }
            else { puts("claimed impossible but a solution exists"); emit_points(0); }
            return 0;
        }
        if (s.size() > 1000000) { puts("sequence longer than 1e6"); emit_points(0); return 0; }
        int k = (int)s.size();
        vector<int> mv(k);
        for (int i = 0; i < k; i++) {
            char c = s[i];
            if (c == 'U') mv[i] = 0; else if (c == 'D') mv[i] = 1; else if (c == 'L') mv[i] = 2; else if (c == 'R') mv[i] = 3;
            else { puts("illegal character in move string"); emit_points(0); return 0; }
        }
        for (int i = 0; i < k; i++) if (mv[i] != mv[k - 1 - i]) { puts("not a palindrome"); emit_points(0); return 0; }
        if (!possible) { puts("no solution exists but a sequence was printed"); emit_points(0); return 0; }
        long long r = sr, c = sc;
        vector<char> vis(n * m, 0);
        vis[r * m + c] = 1; long long cnt = 1;
        for (int i = 0; i < k; i++) {
            long long nr = r + dr[mv[i]], nc = c + dc[mv[i]];
            if (nr >= 0 && nc >= 0 && nr < n && nc < m && g[nr][nc] == '1') {
                r = nr; c = nc;
                if (!vis[r * m + c]) { vis[r * m + c] = 1; cnt++; }
            }
        }
        if (cnt != b) { puts("not all blank cells visited"); emit_points(0); return 0; }
        if (r != er || c != ec) { puts("does not end at the exit"); emit_points(0); return 0; }
        double x = k, B = 12.0 * (double)b * (double)max(n, m);
        double P;
        if (k == 0) P = 100;
        else {
            double L = 60.0 * max(0.0, 2.0 - x / B);
            if (L <= 60) P = L; else P = min(100.0, 60 + log(B / x));
        }
        printf("length=%d B=%.0f\n", k, B);
        emit_points(P);
    } catch (...) {
        emit_points(0);
    }
    return 0;
}
