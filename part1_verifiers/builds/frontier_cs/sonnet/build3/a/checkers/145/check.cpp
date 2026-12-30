// Checker for problem 145 (Number Loop construction).  usage: check <input> <contestant output> <reference(ignored)>
// Counts the loop solutions of the submitted puzzle (cap 6) with a plug / frontier DP over the 13x13 vertex grid.
#include <bits/stdc++.h>
using namespace std;
typedef unsigned long long u64;

#ifndef NR
#define NR 12
#endif
#ifndef NC
#define NC 12
#endif
static const char* TEMPLATE[12] = {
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
    "?  ? ??? ?  ",
};
static void finish(double p, const string& msg) {
    if (!(p >= 0)) p = 0;
    if (p > 100) p = 100;
    string m = msg; for (char& ch : m) if ((unsigned char)ch < 32 || (unsigned char)ch > 126) ch = '?';
    if (m.size() > 600) m.resize(600);
    printf("%s\nPOINTS %.6f\n", m.c_str(), p);
    exit(0);
}

// ---- open addressing hash map u64 -> saturating count (<=6); slot = (key << 3) | count, count >= 1 means occupied ----
struct HMap {
    vector<u64> t; size_t cap = 0, cnt = 0;
    void init(size_t c) { cap = 1; while (cap < c * 2 + 16) cap <<= 1; t.assign(cap, 0); cnt = 0; }
    static size_t h(u64 x) { x ^= x >> 33; x *= 0xff51afd7ed558ccdULL; x ^= x >> 33; x *= 0xc4ceb9fe1a85ec53ULL; x ^= x >> 33; return (size_t)x; }
    void add(u64 k, int v) {
        if ((cnt + 1) * 2 > cap) grow();
        size_t i = h(k) & (cap - 1);
        while (t[i]) {
            if ((t[i] >> 3) == k) { int s = (int)(t[i] & 7) + v; t[i] = (k << 3) | (u64)min(s, 6); return; }
            i = (i + 1) & (cap - 1);
        }
        t[i] = (k << 3) | (u64)min(v, 6); cnt++;
    }
    void grow() {
        vector<u64> old; old.swap(t); size_t oc = cap; init(oc);
        for (size_t i = 0; i < oc; i++) if (old[i]) add(old[i] >> 3, (int)(old[i] & 7));
    }
};

static int clueOf[NR][NC];   // -1: no clue
static const int QB = 2 * (NC + 2), TBO = 2 * (NC + 2), DONEB = 2 * (NC + 2) + NC;
static const u64 QMASK = (1ULL << QB) - 1;

// state layout: Q[0..NC+1] (2 bits each), then tb[0..NC-1], then the done bit
static inline int getQ(u64 s, int k) { return (s >> (2 * k)) & 3; }
static inline u64 setQ(u64 s, int k, int v) { return (s & ~(3ULL << (2 * k))) | ((u64)v << (2 * k)); }

static bool g_timedOut = false;
static int countLoops() {
    HMap cur, nxt; cur.init(16); cur.add(0, 1);
    for (int i = 0; i <= NR; i++) {
        for (int j = 0; j <= NC; j++) {
            nxt.init(cur.cnt * 2);
            const bool canRight = (j < NC), canDown = (i < NR);
            const int clueAbove = (i >= 1 && j <= NC - 1) ? clueOf[i - 1][j] : -1;      // cell (i-1,j): its bottom edge is the right edge of (i,j)
            const int clueLeft = (i <= NR - 1 && j >= 1) ? clueOf[i][j - 1] : -1;        // cell (i,j-1): top/left/right edges all known after this vertex
            for (size_t idx = 0; idx < cur.cap; idx++) if (cur.t[idx]) {
                u64 s = cur.t[idx] >> 3; int cntv = (int)(cur.t[idx] & 7);
                int a = getQ(s, j), b = getQ(s, j + 1);
                bool done = (s >> DONEB) & 1;
                int needBottom = (j <= NC - 1) ? (int)((s >> (TBO + j)) & 1) : 0;   // required bottom edge of cell (i-1,j)
                int topLeft = (clueLeft >= 0) ? ((a != 0) + (getQ(s, j - 1) != 0)) : 0;   // T and L of cell (i,j-1)
                auto emit = [&](u64 ns, int right) {
                    if (clueAbove >= 0) { if (right != needBottom) return; }
                    if (j <= NC - 1) ns &= ~(1ULL << (TBO + j));                        // consumed
                    if (clueLeft >= 0) {
                        int down = (getQ(ns, j) != 0);
                        int nb = clueLeft - topLeft - down;                            // required bottom edge of cell (i,j-1)
                        if (nb < 0 || nb > 1) return;
                        if (nb) ns |= (1ULL << (TBO + j - 1));
                    }
                    if (j == NC) {   // end of the row: shift plugs right by one (Q'[0]=0, Q'[k+1]=Q[k])
                        u64 q = ns & QMASK; u64 rest = ns & ~QMASK;
                        q = (q << 2) & QMASK;
                        ns = rest | q;
                    }
                    nxt.add(ns, cntv);
                };
                if (a == 0 && b == 0) {
                    emit(s, 0);                                   // no edge at this vertex
                    if (canRight && canDown && !done) {           // start a new path: down '(' , right ')'
                        u64 ns = setQ(setQ(s, j, 1), j + 1, 2);
                        emit(ns, 1);
                    }
                } else if (a == 0 || b == 0) {
                    int p = a ? a : b;
                    if (canDown && !done) { u64 ns = setQ(setQ(s, j, p), j + 1, 0); emit(ns, 0); }
                    if (canRight && !done) { u64 ns = setQ(setQ(s, j, 0), j + 1, p); emit(ns, 1); }
                } else {
                    u64 ns = setQ(setQ(s, j, 0), j + 1, 0);
                    if (a == 1 && b == 1) {
                        int depth = 1, pos = -1;
                        for (int k = j + 2; k <= NC + 1; k++) { int q = getQ(s, k); if (q == 1) depth++; else if (q == 2) { depth--; if (depth == 0) { pos = k; break; } } }
                        if (pos < 0) continue;
                        ns = setQ(ns, pos, 1); emit(ns, 0);
                    } else if (a == 2 && b == 2) {
                        int depth = 1, pos = -1;
                        for (int k = j - 1; k >= 0; k--) { int q = getQ(s, k); if (q == 2) depth++; else if (q == 1) { depth--; if (depth == 0) { pos = k; break; } } }
                        if (pos < 0) continue;
                        ns = setQ(ns, pos, 2); emit(ns, 0);
                    } else if (a == 2 && b == 1) {
                        emit(ns, 0);
                    } else {   // a == 1 && b == 2: closes a loop
                        bool others = false;
                        for (int k = 0; k <= NC + 1; k++) if (k != j && k != j + 1 && getQ(s, k)) others = true;
                        if (others || done) continue;
                        ns |= (1ULL << DONEB); emit(ns, 0);
                    }
                }
            }
            // Safety valve (only reachable for pathologically weak puzzles): after 6 s of CPU time assume "6 or more solutions".
            if (((i * (NC + 1) + j) & 7) == 0 && (double)clock() / CLOCKS_PER_SEC > 6.0) { g_timedOut = true; return 6; }
            cur = std::move(nxt);
        }
    }
    int total = 0;
    for (size_t idx = 0; idx < cur.cap; idx++) if (cur.t[idx]) {
        u64 s = cur.t[idx] >> 3;
        if (((s >> DONEB) & 1) && (s & QMASK) == 0) total += (int)(cur.t[idx] & 7);
    }
    return min(total, 6);
}

#ifdef TESTDP
int main(int argc, char** argv) {   // test harness: stdin = NR lines of NC chars (digit or . for no clue)
    for (int i = 0; i < NR; i++) { char b[64]; if (scanf("%63s", b) != 1) return 1; for (int j = 0; j < NC; j++) clueOf[i][j] = (b[j] == '.') ? -1 : b[j] - '0'; }
    printf("%d\n", countLoops()); return 0;
}
#else
int main(int argc, char** argv) {
    if (argc < 3) finish(0, "usage");
    FILE* fi = fopen(argv[1], "r"); if (!fi) finish(0, "cannot open input");
    int mode; if (fscanf(fi, "%d", &mode) != 1 || (mode != 0 && mode != 1)) finish(0, "bad input");
    // read contestant output
    FILE* fo = fopen(argv[2], "rb"); if (!fo) finish(0, "cannot open output");
    string all; { char tmp[4096]; size_t r; while ((r = fread(tmp, 1, sizeof tmp, fo)) > 0) { all.append(tmp, r); if (all.size() > (1u << 20)) finish(0, "output too large"); } }
    vector<string> lines; { string cur; for (char c : all) { if (c == '\n') { lines.push_back(cur); cur.clear(); } else cur.push_back(c); } if (!cur.empty()) lines.push_back(cur); }
    for (auto& l : lines) while (!l.empty() && l.back() == '\r') l.pop_back();
    if (lines.size() < 12) finish(0, "fewer than 12 lines");
    for (size_t i = 12; i < lines.size(); i++) for (char c : lines[i]) if (c != ' ') finish(0, "extra non-blank content after line 12");
    int clues = 0, ones = 0;
    for (int i = 0; i < 12; i++) {
        string l = lines[i];
        // Trailing spaces are tolerated in both directions (a missing trailing blank is re-padded; surplus trailing blanks are dropped).
        while (l.size() > 12 && l.back() == ' ') l.pop_back();
        if (l.size() > 12) finish(0, "line " + to_string(i + 1) + " longer than 12 characters");
        while (l.size() < 12) l.push_back(' ');
        for (int j = 0; j < 12; j++) {
            char t = TEMPLATE[i][j], c = l[j];
            if (t == ' ') { clueOf[i][j] = -1; if (c != ' ') finish(0, "line " + to_string(i + 1) + ": blank position changed"); }
            else {
                if (c < '0' || c > '3') finish(0, "line " + to_string(i + 1) + ": clue position not a digit 0-3");
                int d = c - '0'; if (mode == 1 && d == 0) finish(0, "digit 0 not allowed in this mode");
                clueOf[i][j] = d; clues++; if (d == 1) ones++;
            }
        }
    }
    if (clues != 56) finish(0, "internal: template mismatch");
    int c = countLoops();
    if (g_timedOut) fprintf(stderr, "time guard hit: assuming >= 6 solutions\n");
    double u = ones / 56.0, L;
    switch (c) { case 0: L = 0; break; case 1: L = 50 + 50 * u; break; case 2: L = 40 + 10 * u; break; case 3: L = 30 + 10 * u; break; case 4: L = 20 + 10 * u; break; case 5: L = 10 + 10 * u; break; default: L = 1 + 9 * u; }
    double P = L;
    if (c == 1 && L > 60.0) {
        double E = 56.0 * (1.0 - u);
        if (ones == 56) P = 100; else P = min(100.0, 60.0 + log(44.8 / E));
    }
    char buf[200]; snprintf(buf, sizeof buf, "ok solutions=%d%s ones=%d", c, c >= 6 ? "+" : "", ones);
    finish(P, buf);
}
#endif
