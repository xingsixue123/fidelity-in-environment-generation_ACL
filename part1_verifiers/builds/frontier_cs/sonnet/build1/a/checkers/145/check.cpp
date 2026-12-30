// Checker for 145 "Number Loop Construction": count (capped at 6) single-loop solutions of a 12x12 clue puzzle by a
// connectivity (plug) DP over the 13x13 vertex grid, then score by (count, number of 1-clues).
// usage: check <input> <output> <reference>   (reference unused)
#include <bits/stdc++.h>
using namespace std;
typedef unsigned long long u64;

static void finish(double pts, const string& msg) {
    if (!(pts >= 0)) pts = 0;
    if (pts > 100) pts = 100;
    printf("%s\nPOINTS %.6f\n", msg.c_str(), pts);
    exit(0);
}

// ---------- open addressing hash map u64 -> small count ----------
struct FlatMap {
    vector<u64> keys; vector<unsigned char> vals; vector<char> used; size_t mask = 0, sz = 0;
    void init(size_t cap) { size_t c = 16; while (c < cap * 2) c <<= 1; keys.assign(c, 0); vals.assign(c, 0); used.assign(c, 0); mask = c - 1; sz = 0; }
    static u64 h(u64 x) { x ^= x >> 33; x *= 0xff51afd7ed558ccdULL; x ^= x >> 33; x *= 0xc4ceb9fe1a85ec53ULL; x ^= x >> 33; return x; }
    void add(u64 k, int c, int cap) {
        if ((sz + 1) * 2 > mask + 1) grow();
        size_t i = h(k) & mask;
        while (used[i]) { if (keys[i] == k) { vals[i] = (unsigned char)min(cap, (int)vals[i] + c); return; } i = (i + 1) & mask; }
        used[i] = 1; keys[i] = k; vals[i] = (unsigned char)min(cap, c); sz++;
    }
    void grow() {
        vector<u64> ok = keys; vector<unsigned char> ov = vals; vector<char> ou = used;
        size_t c = (mask + 1) * 2; keys.assign(c, 0); vals.assign(c, 0); used.assign(c, 0); mask = c - 1; sz = 0;
        for (size_t i = 0; i < ok.size(); i++) if (ou[i]) {
            size_t j = h(ok[i]) & mask; while (used[j]) j = (j + 1) & mask;
            used[j] = 1; keys[j] = ok[i]; vals[j] = ov[i]; sz++;
        }
    }
};

// count single-loop solutions (saturating at cap) of an R x C cell grid; clue[r][c] in {-1 (none), 0..4}
// Frontier DP over the (R+1)x(C+1) vertices in row-major order. The frontier is an array of C+2 "plug" slots
// (2 bits each: 0 none, 1 = open end whose partner lies further right, 2 = partner further left):
//   slots 0..j-1 : down edges of the vertices already processed in this row,
//   slot  j      : the edge entering vertex (i,j) from the left,
//   slots j+1..  : down edges coming from the previous row into columns j, j+1, ...
// plus one "needed bottom edge" bit per cell column (the value the bottom edge of the cell in the row above-left must have)
// and a flag "the loop has been closed" (afterwards no further edge may be used).
static int countLoops(int R, int C, const vector<vector<int>>& clue, int cap) {
    const int W = C + 1;          // vertices per row
    const int P = W + 1;          // plug slots
    const int NB = C;             // "need" bits
    const int NEEDOFF = 2 * P, CLOSEDOFF = 2 * P + NB;
    const u64 PLUGMASK = (1ULL << (2 * P)) - 1;
    const u64 NEEDMASK = (1ULL << NB) - 1;
    FlatMap cur, nxt;
    cur.init(64);
    cur.add(0, 1, cap);
    for (int i = 0; i <= R; i++) {
        for (int j = 0; j < W; j++) {
            nxt.init(max<size_t>(64, cur.sz * 2));
            const int maxR = (j < W - 1) ? 1 : 0, maxD = (i < R) ? 1 : 0;
            const bool clueAbove = (i >= 1 && j < C && clue[i - 1][j] >= 0);   // cell (i-1,j) completes here
            const bool needSet = (j >= 1 && i < R && clue[i][j - 1] >= 0);     // cell (i,j-1) gets its "need" bit here
            const int needClue = needSet ? clue[i][j - 1] : 0;
            const u64 clearJ = ~(15ULL << (2 * j));
            for (size_t idx = 0; idx < cur.keys.size(); idx++) {
                if (!cur.used[idx]) continue;
                const u64 key = cur.keys[idx]; const int cnt = cur.vals[idx];
                const int L = (key >> (2 * j)) & 3, U = (key >> (2 * j + 2)) & 3;
                const bool closed = (key >> CLOSEDOFF) & 1;
                const u64 baseKey = key & clearJ;
                const int leftDown = needSet ? (int)((key >> (2 * (j - 1))) & 3) : 0;
                u64 needBits = (key >> NEEDOFF) & NEEDMASK;
                for (int Re = 0; Re <= maxR; Re++) for (int De = 0; De <= maxD; De++) {
                    if (closed && (Re || De)) continue;
                    const int deg = (L != 0) + (U != 0) + Re + De;
                    if (deg != 0 && deg != 2) continue;
                    if (clueAbove && (int)((needBits >> j) & 1) != Re) continue;
                    u64 nb = needBits;
                    if (j < C) nb &= ~(1ULL << j);
                    if (needSet) {
                        int need = needClue - ((L != 0) + (leftDown != 0) + De);
                        if (need < 0 || need > 1) continue;
                        if (need) nb |= (1ULL << (j - 1));
                    }
                    u64 nk = baseKey;      // slots j, j+1 are cleared; the rest is unchanged
                    bool nclosed = closed;
                    if (deg == 2) {
                        if (L && U) {
                            if (L == 1 && U == 1) {
                                int d = 1, k = j + 2;
                                for (; k < P; k++) { int v = (key >> (2 * k)) & 3; if (v == 1) d++; else if (v == 2) { d--; if (d == 0) break; } }
                                if (k >= P) continue;
                                nk = (nk & ~(3ULL << (2 * k))) | (1ULL << (2 * k));
                            } else if (L == 2 && U == 2) {
                                int d = 1, k = j - 1;
                                for (; k >= 0; k--) { int v = (key >> (2 * k)) & 3; if (v == 2) d++; else if (v == 1) { d--; if (d == 0) break; } }
                                if (k < 0) continue;
                                nk = (nk & ~(3ULL << (2 * k))) | (2ULL << (2 * k));
                            } else if (L == 1 && U == 2) {          // closes the loop: nothing else may be open
                                if (baseKey & PLUGMASK) continue;
                                nclosed = true;
                            }
                            // L==2,U==1: both ends disappear, partners get joined: nothing else changes
                        } else if (L || U) {
                            const u64 v = L ? L : U;
                            nk |= v << (De ? 2 * j : 2 * j + 2);
                        } else {
                            nk |= (1ULL << (2 * j)) | (2ULL << (2 * j + 2));
                        }
                    }
                    nk = (nk & PLUGMASK) | (nb << NEEDOFF);
                    if (nclosed) nk |= 1ULL << CLOSEDOFF;
                    nxt.add(nk, cnt, cap);
                }
            }
            swap(cur, nxt);
        }
        if (i < R) {
            // end of row: the right plug must be empty; shift plugs by one slot
            nxt.init(max<size_t>(64, cur.sz * 2));
            for (size_t idx = 0; idx < cur.keys.size(); idx++) {
                if (!cur.used[idx]) continue;
                u64 key = cur.keys[idx]; int cnt = cur.vals[idx];
                if ((key >> (2 * W)) & 3) continue;
                u64 plugs = key & PLUGMASK;
                u64 rest = key >> (2 * P);
                u64 nk = ((plugs << 2) & PLUGMASK) | (rest << (2 * P));
                nxt.add(nk, cnt, cap);
            }
            swap(cur, nxt);
        }
    }
    int total = 0;
    for (size_t idx = 0; idx < cur.keys.size(); idx++) {
        if (!cur.used[idx]) continue;
        u64 key = cur.keys[idx];
        if ((key & PLUGMASK) != 0) continue;
        if (!((key >> CLOSEDOFF) & 1)) continue;
        if (((key >> NEEDOFF) & NEEDMASK) != 0) continue;
        total = min(cap, total + (int)cur.vals[idx]);
    }
    return total;
}

#ifdef TESTMAIN
// brute force for small grids
static int bruteLoops(int R, int C, const vector<vector<int>>& clue) {
    int H = (R + 1) * C, V = R * (C + 1), E = H + V;
    int cnt = 0;
    auto hid = [&](int i, int j) { return i * C + j; };
    auto vid = [&](int i, int j) { return H + i * (C + 1) + j; };
    for (long long m = 1; m < (1LL << E); m++) {
        bool ok = true;
        for (int r = 0; r < R && ok; r++) for (int c = 0; c < C && ok; c++) if (clue[r][c] >= 0) {
            int s = ((m >> hid(r, c)) & 1) + ((m >> hid(r + 1, c)) & 1) + ((m >> vid(r, c)) & 1) + ((m >> vid(r, c + 1)) & 1);
            if (s != clue[r][c]) ok = false;
        }
        if (!ok) continue;
        // degrees and single cycle
        vector<int> deg((R + 1) * (C + 1), 0); vector<int> par((R + 1) * (C + 1)); iota(par.begin(), par.end(), 0);
        function<int(int)> f = [&](int x) { return par[x] == x ? x : par[x] = f(par[x]); };
        auto vx = [&](int i, int j) { return i * (C + 1) + j; };
        for (int i = 0; i <= R; i++) for (int j = 0; j < C; j++) if ((m >> hid(i, j)) & 1) { deg[vx(i, j)]++; deg[vx(i, j + 1)]++; par[f(vx(i, j))] = f(vx(i, j + 1)); }
        for (int i = 0; i < R; i++) for (int j = 0; j <= C; j++) if ((m >> vid(i, j)) & 1) { deg[vx(i, j)]++; deg[vx(i + 1, j)]++; par[f(vx(i, j))] = f(vx(i + 1, j)); }
        int comp = -1;
        for (int v = 0; v < (R + 1) * (C + 1) && ok; v++) {
            if (deg[v] != 0 && deg[v] != 2) ok = false;
            if (deg[v] == 2) { if (comp < 0) comp = f(v); else if (f(v) != comp) ok = false; }
        }
        if (ok && comp >= 0) cnt++;
    }
    return cnt;
}
int main(int argc, char** argv) {
    mt19937 rng(atoi(argv[1]));
    int bad = 0;
    for (int it = 0; it < 300; it++) {
        int R = 1 + rng() % 3, C = 1 + rng() % 3;
        if (R * C >= 9 && rng() % 2) { R = 2; C = 3; }
        if (it % 12 == 0) { R = 2; C = 4; }
        if (it % 25 == 1) { R = 4; C = 2; }
        vector<vector<int>> clue(R, vector<int>(C, -1));
        int pc = 20 + rng() % 70;
        for (auto& row : clue) for (auto& x : row) if ((int)(rng() % 100) < pc) x = rng() % 4;
        int b = bruteLoops(R, C, clue);
        int d = countLoops(R, C, clue, 1000000 > 255 ? 255 : 255);
        if (min(b, 255) != d) { bad++; printf("MISMATCH R=%d C=%d brute=%d dp=%d\n", R, C, b, d); for (auto& row : clue) { for (int x : row) printf("%d ", x); puts(""); } }
    }
    // no clues at all
    for (int R = 1; R <= 3; R++) for (int C = 1; C <= 3; C++) {
        vector<vector<int>> clue(R, vector<int>(C, -1));
        int b = bruteLoops(R, C, clue), d = countLoops(R, C, clue, 255);
        printf("no clues %dx%d brute=%d dp=%d\n", R, C, b, d);
    }
    printf("done bad=%d\n", bad);
}
#else
int main(int argc, char** argv) {
    if (argc < 3) { printf("POINTS 0\n"); return 0; }
    static const char* TPL[12] = {
        "?   ?   ??? ", "?? ??  ?   ?", "? ? ?  ?   ?", "? ? ?  ???? ", "? ? ?  ?    ", "?   ?  ?    ",
        "            ", "?  ?   ?????", "? ?      ?  ", "??   ? ? ?  ", "? ?  ? ? ?  ", "?  ? ??? ?  "};
    int mode = 0;
    {
        FILE* f = fopen(argv[1], "r");
        if (!f || fscanf(f, "%d", &mode) != 1) finish(0, "bad input");
        fclose(f);
    }
    string out;
    {
        FILE* f = fopen(argv[2], "rb");
        if (!f) finish(0, "cannot open output");
        char buf[1 << 14]; size_t k;
        while ((k = fread(buf, 1, sizeof buf, f)) > 0) { out.append(buf, k); if (out.size() > (1 << 20)) break; }
        fclose(f);
        if (out.size() > (1 << 20)) finish(0, "output too large");
    }
    // split into lines
    vector<string> lines;
    {
        string cur;
        for (char ch : out) { if (ch == '\n') { lines.push_back(cur); cur.clear(); } else cur.push_back(ch); }
        if (!cur.empty()) lines.push_back(cur);
    }
    for (auto& l : lines) if (!l.empty() && l.back() == '\r') l.pop_back();
    // allow extra trailing blank lines only
    while (lines.size() > 12 && lines.back().find_first_not_of(' ') == string::npos) lines.pop_back();
    if (lines.size() != 12) finish(0, "output must contain exactly 12 lines");
    vector<vector<int>> clue(12, vector<int>(12, -1));
    int ones = 0, nclue = 0;
    for (int r = 0; r < 12; r++) {
        string l = lines[r];
        if (l.size() > 12) finish(0, "line " + to_string(r + 1) + " is longer than 12 characters");
        // trailing blanks may have been stripped: pad with spaces (only blank template positions can be missing)
        while (l.size() < 12) l.push_back(' ');
        for (int c = 0; c < 12; c++) {
            char t = TPL[r][c], ch = l[c];
            if (t == ' ') { if (ch != ' ') finish(0, "non-blank character at a blank position"); }
            else {
                if (ch < '0' || ch > '9') finish(0, "clue position without a digit");
                int d = ch - '0';
                if (d > 3 || (mode == 1 && d < 1)) finish(0, "digit not allowed");
                clue[r][c] = d; nclue++; if (d == 1) ones++;
            }
        }
    }
    int c = countLoops(12, 12, clue, 6);
    double u = (double)ones / 56.0, L, P;
    if (c == 0) P = 0;
    else if (c >= 6) P = 1 + 9 * u;
    else if (c == 5) P = 10 + 10 * u;
    else if (c == 4) P = 20 + 10 * u;
    else if (c == 3) P = 30 + 10 * u;
    else if (c == 2) P = 40 + 10 * u;
    else {
        L = 50 + 50 * u;
        double E = 56.0 * (1 - u);
        if (ones == 56) P = 100;
        else if (L <= 60) P = L;
        else P = min(100.0, 60.0 + log(44.8 / E));
    }
    char msg[100];
    snprintf(msg, sizeof msg, "solutions=%d (cap 6) ones=%d", c, ones);
    finish(P, msg);
}
#endif
