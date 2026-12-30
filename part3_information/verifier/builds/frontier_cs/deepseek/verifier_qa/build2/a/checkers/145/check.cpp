#include <bits/stdc++.h>
using namespace std;

static const int N = 12;
static const char* TMPL[12] = {
    "?   ?   ??? ",
    "?? ??  ?   ?",
    "? ? ?  ?   ?",
    "? ? ?  ???? ",
    "? ? ?  ?    ",
    "?   ?  ?    ",
    "            ",
    "?  ?   ?????",
    "? ?      ?  ",
    "??   ? ? ?  ",
    "? ?  ? ? ?  ",
    "?  ? ??? ?  "
};

static int dig[N][N];
static long long solutionsCount;
static long long nodeCount;
static long long nodeLimit;
static clock_t startClock;
static bool aborted;

// rollback DSU on 13*13 vertices
static int par[169], sz[169];
static int histA[4096], histB[4096];
static int histTop;

static inline int findRoot(int x) {
    while (par[x] != x) x = par[x];
    return x;
}
static inline bool uniteVertex(int a, int b) {
    a = findRoot(a); b = findRoot(b);
    if (a == b) return true;
    if (sz[a] < sz[b]) swap(a, b);
    histA[histTop] = a; histB[histTop] = b; ++histTop;
    par[b] = a; sz[a] += sz[b];
    return false;
}
static inline void rollback(int mark) {
    while (histTop > mark) {
        --histTop;
        int a = histA[histTop], b = histB[histTop];
        par[b] = b; sz[a] -= sz[b];
    }
}

static int curH[N];
static int curV[N + 1];
static int prevH[N];
static int prevV[N + 1];

static void dfs(int r, int c, int leftH, int cycles) {
    if (solutionsCount >= 6 || aborted) return;
    ++nodeCount;
    if ((nodeCount & ((1 << 20) - 1)) == 0) {
        if (nodeCount > nodeLimit || (double)(clock() - startClock) / CLOCKS_PER_SEC > 5.5) {
            aborted = true;
            return;
        }
    }
    if (r == 13) {
        if (cycles == 1) ++solutionsCount;
        return;
    }
    int up = (r == 0 ? 0 : prevV[c]);
    int left = leftH;
    int maxRight = (c < 12 ? 1 : 0);
    int maxDown = (r < 12 ? 1 : 0);
    for (int right = 0; right <= maxRight; ++right) {
        for (int down = 0; down <= maxDown; ++down) {
            if (cycles > 0 && (right || down)) continue;
            int deg = up + left + right + down;
            if (deg != 0 && deg != 2) continue;
            if (r >= 1 && c < 12 && dig[r - 1][c] >= 0) {
                int sum = prevH[c] + prevV[c] + prevV[c + 1] + right;
                if (sum != dig[r - 1][c]) continue;
            }
            int mark = histTop;
            int addCycles = 0;
            bool ok = true;
            if (right) {
                int a = r * 13 + c;
                int b = r * 13 + (c + 1);
                if (uniteVertex(a, b)) ++addCycles;
            }
            if (cycles + addCycles > 1) ok = false;
            if (ok && cycles + addCycles == 1 && down) ok = false;
            if (ok && down) {
                int a = r * 13 + c;
                int b = (r + 1) * 13 + c;
                if (uniteVertex(a, b)) ++addCycles;
            }
            if (ok && cycles + addCycles <= 1) {
                if (c < 12) curH[c] = right;
                if (r < 12) curV[c] = down;
                if (c < 12) {
                    dfs(r, c + 1, right, cycles + addCycles);
                } else if (r < 12) {
                    int saveH[N], saveV[N + 1], saveCH[N], saveCV[N + 1];
                    memcpy(saveH, prevH, sizeof(int) * N);
                    memcpy(saveV, prevV, sizeof(int) * (N + 1));
                    memcpy(saveCH, curH, sizeof(int) * N);
                    memcpy(saveCV, curV, sizeof(int) * (N + 1));
                    memcpy(prevH, curH, sizeof(int) * N);
                    memcpy(prevV, curV, sizeof(int) * (N + 1));
                    memset(curH, 0, sizeof(curH));
                    memset(curV, 0, sizeof(curV));
                    dfs(r + 1, 0, 0, cycles + addCycles);
                    memcpy(prevH, saveH, sizeof(int) * N);
                    memcpy(prevV, saveV, sizeof(int) * (N + 1));
                    memcpy(curH, saveCH, sizeof(int) * N);
                    memcpy(curV, saveCV, sizeof(int) * (N + 1));
                } else {
                    if (cycles + addCycles == 1) ++solutionsCount;
                }
            }
            rollback(mark);
            if (solutionsCount >= 6 || aborted) return;
        }
    }
}

static int solveCount(int flag) {
    for (int i = 0; i < N; ++i) for (int j = 0; j < N; ++j) {
        if (TMPL[i][j] == ' ') dig[i][j] = -1;
    }
    // dig[][] must be filled by caller for '?' positions
    (void)flag;
    solutionsCount = 0;
    nodeCount = 0;
    nodeLimit = 300000000LL;
    startClock = clock();
    aborted = false;
    histTop = 0;
    for (int i = 0; i < 169; ++i) { par[i] = i; sz[i] = 1; }
    memset(curH, 0, sizeof(curH));
    memset(curV, 0, sizeof(curV));
    memset(prevH, 0, sizeof(prevH));
    memset(prevV, 0, sizeof(prevV));
    dfs(0, 0, 0, 0);
    return (int)min<long long>(solutionsCount, 6);
}

int main(int argc, char** argv) {
    if (argc < 3) return 1;
    FILE* fi = fopen(argv[1], "rb");
    FILE* fo = fopen(argv[2], "rb");
    if (!fi || !fo) { printf("POINTS 0\n"); return 0; }
    char buf[64];
    int flag = -1;
    if (fscanf(fi, "%63s", buf) == 1) flag = atoi(buf);
    fclose(fi);
    if (flag != 0 && flag != 1) { printf("POINTS 0\n"); return 0; }

    vector<string> lines;
    {
        FILE* f = fo;
        int ch;
        string cur;
        bool tooLong = false;
        while ((ch = fgetc(f)) != EOF) {
            if (ch == '\n') {
                if (!cur.empty() && cur.back() == '\r') cur.pop_back();
                lines.push_back(cur);
                cur.clear();
                if (lines.size() > 1000) { tooLong = true; break; }
            } else {
                if (cur.size() >= 100000) { tooLong = true; break; }
                cur.push_back((char)ch);
            }
        }
        if (!cur.empty() && !tooLong) {
            if (!cur.empty() && cur.back() == '\r') cur.pop_back();
            lines.push_back(cur);
            if (lines.size() > 1000) tooLong = true;
        }
        if (tooLong) { fclose(fo); printf("POINTS 0\n"); return 0; }
    }
    fclose(fo);
    if ((int)lines.size() < 12) { printf("POINTS 0\n"); return 0; }

    auto allowedChar = [](char ch) { return ch == ' ' || (ch >= '0' && ch <= '3'); };
    int ones = 0;
    for (int i = 0; i < 12; ++i) {
        string s = lines[i];
        // strip characters other than spaces and digits 0-3 from both ends
        size_t l = 0, r = s.size();
        while (l < r && !allowedChar(s[l])) ++l;
        while (r > l && !allowedChar(s[r - 1])) --r;
        s = s.substr(l, r - l);
        if ((int)s.size() != 12) { printf("POINTS 0\n"); return 0; }
        for (int j = 0; j < 12; ++j) {
            char ch = s[j];
            if (TMPL[i][j] == ' ') {
                if (ch != ' ') { printf("POINTS 0\n"); return 0; }
            } else {
                if (ch < '0' || ch > '3') { printf("POINTS 0\n"); return 0; }
                if (flag == 1 && ch == '0') { printf("POINTS 0\n"); return 0; }
                dig[i][j] = ch - '0';
                if (ch == '1') ++ones;
            }
        }
    }
    for (size_t i = 12; i < lines.size(); ++i) {
        bool nonWs = false;
        for (char ch : lines[i]) if (!isspace((unsigned char)ch)) { nonWs = true; break; }
        if (nonWs) { printf("POINTS 0\n"); return 0; }
    }

    int c = solveCount(flag);
    double u = (double)ones / 56.0;
    double P = 0.0;
    if (c == 0) P = 0.0;
    else if (c >= 6) P = 1.0 + 9.0 * u;
    else if (c == 5) P = 10.0 + 10.0 * u;
    else if (c == 4) P = 20.0 + 10.0 * u;
    else if (c == 3) P = 30.0 + 10.0 * u;
    else if (c == 2) P = 40.0 + 10.0 * u;
    else { // c == 1
        double E = 56.0 * (1.0 - u);
        if (E <= 0.0) P = 100.0;
        else {
            double L = 50.0 + 50.0 * u;
            if (L <= 60.0) P = L;
            else P = min(100.0, 60.0 + log(44.8 / E));
        }
    }
    if (!isfinite(P)) P = 0.0;
    P = max(0.0, min(100.0, P));
    printf("POINTS %.10f\n", P);
    return 0;
}
