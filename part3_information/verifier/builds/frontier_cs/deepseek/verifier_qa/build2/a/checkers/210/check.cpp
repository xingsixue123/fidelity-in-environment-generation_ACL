#include <bits/stdc++.h>
using namespace std;

struct Scanner {
    FILE* f; int c;
    Scanner(FILE* f_) : f(f_), c(-2) {}
    int get() { if (c == -2) c = fgetc(f); int r = c; c = fgetc(f); return r; }
    bool nextInt(long long &v) {
        int ch; do { ch = get(); } while (ch != EOF && isspace(ch));
        if (ch == EOF) return false;
        int sgn = 1;
        if (ch == '-') { sgn = -1; ch = get(); }
        else if (ch == '+') ch = get();
        if (ch < '0' || ch > '9') return false;
        long long x = 0;
        while (ch >= '0' && ch <= '9') { x = x * 10 + (ch - '0'); ch = get(); }
        v = sgn * x; return true;
    }
};

static bool parseIntToken(const string &s, long long &v) {
    if (s.empty()) return false;
    size_t i = 0; int sign = 1;
    if (s[i] == '-' ) { sign = -1; ++i; }
    else if (s[i] == '+') ++i;
    if (i >= s.size()) return false;
    long long x = 0;
    for (; i < s.size(); ++i) {
        if (s[i] < '0' || s[i] > '9') return false;
        if (x < (long long)1e17) x = x * 10 + (s[i] - '0');
    }
    v = sign * x; return true;
}

int main(int argc, char** argv) {
    if (argc < 3) return 1;
    FILE* fi = fopen(argv[1], "rb"); FILE* fo = fopen(argv[2], "rb");
    if (!fi || !fo) { printf("POINTS 0\n"); return 0; }
    int n, m;
    if (fscanf(fi, "%d %d", &n, &m) != 2 || n < 1 || n > 200 || m < 1 || m > 200) { printf("POINTS 0\n"); return 0; }
    int c;
    while ((c = fgetc(fi)) != EOF && c != '\n') {}
    vector<string> grid(n);
    for (int i = 0; i < n; ++i) {
        string s;
        while ((c = fgetc(fi)) != EOF && c != '\n') { if (c != '\r') s.push_back((char)c); }
        if ((int)s.size() < m) { printf("POINTS 0\n"); return 0; }
        s.resize(m);
        grid[i] = s;
    }
    Scanner in(fi);

    long long nb;
    if (!in.nextInt(nb) || nb < 0) { printf("POINTS 0\n"); return 0; }
    vector<long long> bfuel(nb), bmis(nb);
    vector<int> blueIdx(n * m, -1);
    for (long long i = 0; i < nb; ++i) {
        long long x, y, g, cc, d, v;
        if (!in.nextInt(x) || !in.nextInt(y) || !in.nextInt(g) || !in.nextInt(cc) || !in.nextInt(d) || !in.nextInt(v)) { printf("POINTS 0\n"); return 0; }
        if (x < 0 || x >= n || y < 0 || y >= m) { printf("POINTS 0\n"); return 0; }
        bfuel[i] = g; bmis[i] = cc;
        blueIdx[(int)x * m + (int)y] = (int)i;
    }

    long long nr;
    if (!in.nextInt(nr) || nr < 0) { printf("POINTS 0\n"); return 0; }
    vector<int> rdef(nr), rval(nr);
    vector<char> dead(nr, 0);
    vector<int> redIdx(n * m, -1);
    long long W = 0;
    for (long long i = 0; i < nr; ++i) {
        long long x, y, g, cc, d, v;
        if (!in.nextInt(x) || !in.nextInt(y) || !in.nextInt(g) || !in.nextInt(cc) || !in.nextInt(d) || !in.nextInt(v)) { printf("POINTS 0\n"); return 0; }
        if (x < 0 || x >= n || y < 0 || y >= m) { printf("POINTS 0\n"); return 0; }
        rdef[i] = (int)d; rval[i] = (int)v;
        if (d <= 0) dead[i] = 1;
        W += v;
        redIdx[(int)x * m + (int)y] = (int)i;
    }

    long long k;
    if (!in.nextInt(k) || k < 1 || k > 10) { printf("POINTS 0\n"); return 0; }
    vector<int> fx(k), fy(k), capG(k), capC(k);
    vector<long long> fuel(k, 0), mis(k, 0);
    for (long long i = 0; i < k; ++i) {
        long long x, y, G, C;
        if (!in.nextInt(x) || !in.nextInt(y) || !in.nextInt(G) || !in.nextInt(C)) { printf("POINTS 0\n"); return 0; }
        if (x < 0 || x >= n || y < 0 || y >= m) { printf("POINTS 0\n"); return 0; }
        fx[i] = (int)x; fy[i] = (int)y; capG[i] = (int)G; capC[i] = (int)C;
    }
    fclose(fi);

    vector<char> moved(k, 0);
    long long V = 0;
    const int dx[4] = {-1, 1, 0, 0};
    const int dy[4] = {0, 0, -1, 1};
    long long okCount = 0;
    long long totalLines = 0;
    bool invalid = false;

    FILE* fout = fo;
    char lineBuf[8192];
    while (!invalid && fgets(lineBuf, sizeof(lineBuf), fout)) {
        ++totalLines;
        if (totalLines > 3000000LL) { invalid = true; break; }
        string line;
        bool tooLong = false;
        while (true) {
            size_t len = strlen(lineBuf);
            if (!tooLong) {
                line.append(lineBuf, len);
                if (line.size() > 100000) { tooLong = true; line.clear(); }
            }
            if (len > 0 && lineBuf[len - 1] == '\n') break;
            if (!fgets(lineBuf, sizeof(lineBuf), fout)) break;
        }
        if (tooLong) continue;
        if (!line.empty() && line.back() == '\n') line.pop_back();
        if (!line.empty() && line.back() == '\r') line.pop_back();
        // tokenize
        vector<string> tok;
        size_t p = 0;
        while (p < line.size()) {
            while (p < line.size() && isspace((unsigned char)line[p])) ++p;
            if (p >= line.size()) break;
            size_t q = p;
            while (q < line.size() && !isspace((unsigned char)line[q])) ++q;
            tok.emplace_back(line.substr(p, q - p));
            p = q;
        }
        if (tok.empty()) continue;
        if (tok[0] == "OK") {
            ++okCount;
            if (okCount > 15000) { invalid = true; break; }
            fill(moved.begin(), moved.end(), 0);
            if (okCount == 15000) {
                // Anything after the 15000th OK (on the same line or later)
                // must be whitespace.
                if (tok.size() > 1) invalid = true;
                int ch;
                while (!invalid && (ch = fgetc(fout)) != EOF) {
                    if (!isspace(ch)) { invalid = true; break; }
                }
                break;
            }
            continue;
        }
        if (tok[0] == "move") {
            if (tok.size() != 3) continue;
            long long id, dir;
            if (!parseIntToken(tok[1], id) || !parseIntToken(tok[2], dir)) continue;
            if (id < 0 || id >= k || dir < 0 || dir > 3) continue;
            int i = (int)id, d = (int)dir;
            if (moved[i]) continue;
            int nx = fx[i] + dx[d], ny = fy[i] + dy[d];
            if (nx < 0 || nx >= n || ny < 0 || ny >= m) continue;
            int rid = redIdx[nx * m + ny];
            if (rid >= 0 && !dead[rid]) continue;
            if (fuel[i] <= 0) continue;
            fx[i] = nx; fy[i] = ny; fuel[i] -= 1; moved[i] = 1;
        } else if (tok[0] == "attack") {
            if (tok.size() != 4) continue;
            long long id, dir, cnt;
            if (!parseIntToken(tok[1], id) || !parseIntToken(tok[2], dir) || !parseIntToken(tok[3], cnt)) continue;
            if (id < 0 || id >= k || dir < 0 || dir > 3 || cnt <= 0) continue;
            int i = (int)id, d = (int)dir;
            if (cnt > mis[i]) continue;
            int nx = fx[i] + dx[d], ny = fy[i] + dy[d];
            if (nx < 0 || nx >= n || ny < 0 || ny >= m) continue;
            int rid = redIdx[nx * m + ny];
            if (rid < 0 || dead[rid] || rdef[rid] <= 0) continue;
            mis[i] -= cnt;
            rdef[rid] -= (int)min<long long>(cnt, (long long)rdef[rid]);
            if (rdef[rid] <= 0) {
                rdef[rid] = 0; dead[rid] = 1; V += rval[rid];
            }
        } else if (tok[0] == "fuel") {
            if (tok.size() != 3) continue;
            long long id, cnt;
            if (!parseIntToken(tok[1], id) || !parseIntToken(tok[2], cnt)) continue;
            if (id < 0 || id >= k || cnt <= 0) continue;
            int i = (int)id;
            int bid = blueIdx[fy[i] * m + fx[i]];
            if (bid < 0) continue;
            if (cnt > bfuel[bid]) continue;
            if (cnt > (long long)capG[i] - fuel[i]) continue;
            bfuel[bid] -= cnt; fuel[i] += cnt;
        } else if (tok[0] == "missile") {
            if (tok.size() != 3) continue;
            long long id, cnt;
            if (!parseIntToken(tok[1], id) || !parseIntToken(tok[2], cnt)) continue;
            if (id < 0 || id >= k || cnt <= 0) continue;
            int i = (int)id;
            int bid = blueIdx[fy[i] * m + fx[i]];
            if (bid < 0) continue;
            if (cnt > bmis[bid]) continue;
            if (cnt > (long long)capC[i] - mis[i]) continue;
            bmis[bid] -= cnt; mis[i] += cnt;
        }
    }
    fclose(fout);
    if (invalid) { printf("POINTS 0\n"); return 0; }

    double P;
    if (W == 0) P = 0.0;
    else {
        double Plow = 100.0 * (double)V / (double)W;
        if (Plow <= 60.0) P = max(0.0, Plow);
        else {
            double a = 0.6 * (double)W;
            P = min(100.0, 60.0 + log((double)V / a));
        }
    }
    if (!isfinite(P)) P = 0.0;
    P = max(0.0, min(100.0, P));
    printf("POINTS %.10f\n", P);
    return 0;
}
