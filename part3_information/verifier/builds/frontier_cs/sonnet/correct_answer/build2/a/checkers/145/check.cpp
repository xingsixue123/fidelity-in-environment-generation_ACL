// Checker for problem 145 (Number Loop construction).  usage: check <input> <output> <reference(unused)>
// Counts the loop solutions (saturating at 6) with a frontier ("plug") DP over the 13x13 vertex grid.
#include "reader.h"
#include <ctime>
using namespace std;
typedef unsigned long long u64;

// ---------------------------------------------------------------------------------------------
// number of single-loop solutions of an R x C clue grid (clue[i][j] in 0..3, or -1 = no clue), capped at `cap`
// ---------------------------------------------------------------------------------------------
namespace loopdp {
static bool g_timeout = false;   // set when the CPU guard fires (result then unreliable)
// open-addressing hash table; entry = (count << 56) | key   (key < 2^56, count in 1..6, entry 0 = empty)
struct HT {
    vector<u64> tab;
    u64 mask = 0;
    int shift = 0;
    size_t n = 0;
    static const u64 KM = (1ULL << 56) - 1;
    void init(size_t cap) {
        int bits = 12;
        while (((size_t)1 << bits) < cap) bits++;
        tab.assign((size_t)1 << bits, 0);
        mask = ((u64)1 << bits) - 1; shift = 64 - bits; n = 0;
    }
    inline size_t slot(u64 key) const { return (size_t)((key * 0x9E3779B97F4A7C15ULL) >> shift); }
    void grow() {
        vector<u64> old; old.swap(tab);
        init(old.size() * 2);
        for (u64 e : old) if (e) put(e & KM, e >> 56, 6);
    }
    inline void put(u64 key, u64 c, u64 cap) {
        size_t h = slot(key);
        while (true) {
            u64 e = tab[h];
            if (e == 0) { tab[h] = (c << 56) | key; n++; return; }
            if ((e & KM) == key) { u64 t = (e >> 56) + c; if (t > cap) t = cap; tab[h] = (t << 56) | key; return; }
            h = (h + 1) & mask;
        }
    }
    inline void add(u64 key, u64 c, u64 cap) {
        if (n * 2 >= tab.size()) grow();
        put(key, c, cap);
    }
};

int countLoops(int R, int C, const vector<vector<int>>& clue, int cap = 6) {
    const int NQ = C + 2;                 // plug slots q[0..C+1]
    const int TB = 2 * NQ;                // offset of the T bits (top edges of the cells whose bottom edge is pending)
    const u64 PM = (1ULL << TB) - 1;
    HT cur, nxt;
    cur.init(1 << 12); nxt.init(1 << 12);
    cur.add(0, 1, cap);
    for (int i = 0; i <= R; i++) {
        if (i >= 1) {
            // shift plugs by one slot: new left plug (slot 0) is empty; old slot C+1 (right plug of last vertex) is empty
            nxt.init(cur.n * 2 + 16);
            for (u64 e : cur.tab) if (e) {
                u64 key = e & HT::KM;
                nxt.add(((key & PM) << 2) | ((key >> TB) << TB), e >> 56, cap);
            }
            swap(cur, nxt);
        }
        for (int j = 0; j <= C; j++) {
            nxt.init(cur.n * 2 + 16);
            const bool canR = (j < C), canD = (i < R);
            const bool cellHere = (i < R && j < C && clue[i][j] >= 0);       // cell (i,j) has a clue
            const bool cellAbove = (i >= 1 && j < C && clue[i - 1][j] >= 0); // cell (i-1,j) has a clue
            const bool cellLeft = (i < R && j >= 1 && clue[i][j - 1] >= 0);  // cell (i,j-1) has a clue
            const int cAbove = cellAbove ? clue[i - 1][j] : 0;
            const int cHere = cellHere ? clue[i][j] : 0;
            const int cLeft = cellLeft ? clue[i][j - 1] : 0;
            const int sj = 2 * j;
            for (u64 e : cur.tab) {
                if (!e) continue;
                u64 key = e & HT::KM;
                u64 cnt0 = e >> 56;
                u64 tb = key >> TB;
                int L = (int)((key >> sj) & 3), U = (int)((key >> (sj + 2)) & 3);
                bool done = (tb >> C) & 1;
                int topAbove = (int)((tb >> j) & 1);
                int upRight = (j < C) ? (int)(((key >> (sj + 4)) & 3) != 0) : 0;
                int downLeft = (j >= 1) ? (int)(((key >> (sj - 2)) & 3) != 0) : 0;
                int topLeft = (j >= 1) ? (int)((tb >> (j - 1)) & 1) : 0;
                u64 base = key & ~(0xFULL << sj);            // key with slots j, j+1 cleared
                u64 baseT = base & ~(1ULL << (TB + j));       // ... and T bit j cleared (harmless when j==C: bit TB+C is `done`, re-set below)
                if (j == C) baseT = base;
                for (int r = 0; r <= (canR ? 1 : 0); r++) for (int d = 0; d <= (canD ? 1 : 0); d++) {
                    int deg = (L > 0) + (U > 0) + r + d;
                    if (deg != 0 && deg != 2) continue;
                    if (done && (r || d)) continue;
                    if (cellAbove && topAbove + (U > 0) + upRight + r != cAbove) continue;
                    if (cellHere) { int rem = cHere - (r + d); if (rem < 0 || rem > 2) continue; }
                    if (cellLeft) { int rem = cLeft - (topLeft + downLeft + d); if (rem < 0 || rem > 1) continue; }
                    u64 nk = baseT;
                    if (cellHere && r) nk |= 1ULL << (TB + j);
                    if (L == 0 && U == 0) {
                        if (r && d) nk |= (1ULL << sj) | (2ULL << (sj + 2));
                    } else if (L == 0 || U == 0) {
                        int c = L ? L : U;
                        if (d) nk |= (u64)c << sj; else nk |= (u64)c << (sj + 2);
                    } else if (L == 1 && U == 1) {
                        int depth = 1, p = j + 2;
                        for (; p < NQ; p++) { int v = (int)((key >> (2 * p)) & 3); if (v == 1) depth++; else if (v == 2) { depth--; if (depth == 0) break; } }
                        if (p >= NQ) continue;
                        nk = (nk & ~(3ULL << (2 * p))) | (1ULL << (2 * p));
                    } else if (L == 2 && U == 2) {
                        int depth = 1, p = j - 1;
                        for (; p >= 0; p--) { int v = (int)((key >> (2 * p)) & 3); if (v == 2) depth++; else if (v == 1) { depth--; if (depth == 0) break; } }
                        if (p < 0) continue;
                        nk = (nk & ~(3ULL << (2 * p))) | (2ULL << (2 * p));
                    } else if (L == 1 && U == 2) {
                        // closes the loop: no other plug may be open
                        if (base & PM) continue;
                        nk |= 1ULL << (TB + C);
                    }
                    // (L==2, U==1: plain join, partners are matched to each other afterwards - nothing to change)
                    if (done) nk |= 1ULL << (TB + C);
                    nxt.add(nk, cnt0, cap);
                }
            }
            swap(cur, nxt);
            if ((double)clock() / CLOCKS_PER_SEC > 7.5) { g_timeout = true; return cap; }
        }
    }
    int total = 0;
    for (u64 e : cur.tab) if (e) {
        u64 key = e & HT::KM;
        if ((key >> (TB + C)) & 1) total = min(cap, total + (int)(e >> 56));
    }
    return total;
}
} // namespace loopdp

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

int main(int argc, char** argv) {
    if (argc < 3) { emit_points(0); return 0; }
    try {
        Reader in(argv[1]);
        long long mode;
        if (!in.readInt(mode) || (mode != 0 && mode != 1)) { puts("bad input"); emit_points(0); return 0; }
        Reader out(argv[2], 1 << 16);
        if (!out.opened()) { puts("cannot open output"); emit_points(0); return 0; }
        vector<string> lines;
        string line;
        while (out.getline(line, 4096)) lines.push_back(line);
        if (out.overflow) { puts("output too large"); emit_points(0); return 0; }
        // drop trailing empty lines
        while (!lines.empty() && lines.back().find_first_not_of(" \t\r\n") == string::npos) lines.pop_back();
        if (lines.size() != 12) { printf("expected 12 lines, got %zu\n", lines.size()); emit_points(0); return 0; }
        vector<vector<int>> clue(12, vector<int>(12, -1));
        int ones = 0, clues = 0;
        for (int i = 0; i < 12; i++) {
            string s = lines[i];
            if (s.size() > 12) { printf("line %d longer than 12 characters\n", i + 1); emit_points(0); return 0; }
            while (s.size() < 12) s.push_back(' '); // tolerate stripped trailing blanks
            for (int j = 0; j < 12; j++) {
                char t = TEMPLATE[i][j], c = s[j];
                if (t == ' ') {
                    if (c != ' ') { printf("line %d col %d: blank position must stay blank\n", i + 1, j + 1); emit_points(0); return 0; }
                } else {
                    int lo = mode == 0 ? '0' : '1';
                    if (c < lo || c > '3') { printf("line %d col %d: illegal digit '%c'\n", i + 1, j + 1, c); emit_points(0); return 0; }
                    clue[i][j] = c - '0'; clues++;
                    if (c == '1') ones++;
                }
            }
        }
        if (clues != 56) { puts("internal error: template clue count"); emit_points(0); return 0; }
        int c = loopdp::countLoops(12, 12, clue, 6);
        double u = ones / 56.0, L = 0, P = 0;
        switch (c) {
            case 0: L = 0; break;
            case 1: L = 50 + 50 * u; break;
            case 2: L = 40 + 10 * u; break;
            case 3: L = 30 + 10 * u; break;
            case 4: L = 20 + 10 * u; break;
            case 5: L = 10 + 10 * u; break;
            default: L = 1 + 9 * u; break;
        }
        P = L;
        if (c == 1) {
            double E = 56 * (1 - u);
            if (ones == 56) P = 100;
            else if (L <= 60) P = L;
            else P = min(100.0, 60 + log(44.8 / E));
        }
        printf("solutions(capped at 6)=%d ones=%d%s\n", c, ones, loopdp::g_timeout ? " (CPU guard fired: assumed >= 6)" : "");
        emit_points(P);
    } catch (...) {
        emit_points(0);
    }
    return 0;
}
