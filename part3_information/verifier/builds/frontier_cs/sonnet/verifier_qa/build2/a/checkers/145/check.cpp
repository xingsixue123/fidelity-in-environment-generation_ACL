// Checker for problem 145 (Number Loop construction).
// usage: check <input> <contestant output> <reference (unused)>
// Counts (capped at 6) the single-loop solutions of the submitted 12x12 Slitherlink puzzle with a
// frontier ("plug") DP over the 13x13 vertices, then applies the scoring table.
#include <bits/stdc++.h>
using namespace std;

static void finish(double pts, const string& msg) {
    printf("%s\n", msg.c_str());
    if (pts < 0) pts = 0;
    if (pts > 100) pts = 100;
    printf("POINTS %.6f\n", pts);
    exit(0);
}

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

typedef unsigned long long u64;

static const int NB = 512;           // partition buckets (keeps the dedupe tables cache-resident)
static const u64 KEYMASK = (1ULL << 61) - 1;
static inline size_t hs64(u64 k) { k ^= k >> 33; k *= 0xff51afd7ed558ccdULL; k ^= k >> 33; k *= 0xc4ceb9fe1a85ec53ULL; k ^= k >> 33; return (size_t)k; }

#ifndef GH
#define GH 12
#endif
#ifndef GW
#define GW 12
#endif
static int clue[GH][GW];

// state layout: plugs at bits 2*pos (pos 0..GW+1), need bits at NEEDOFF+c (c 0..GW-1), done at DONEBIT
static const int NEEDOFF = 2 * (GW + 2);
static const int DONEBIT = NEEDOFF + GW;
static inline int plugAt(u64 s, int pos) { return (int)((s >> (2 * pos)) & 3); }
static inline u64 setPlug(u64 s, int pos, int v) { return (s & ~(3ULL << (2 * pos))) | ((u64)v << (2 * pos)); }
static const u64 PLUGMASK = (1ULL << (2 * (GW + 2))) - 1;

// returns count capped at 6; or -1 on resource exhaustion
static int countSolutions(double deadlineSec, size_t stateCap) {
    vector<u64> cur, scratchKeys; vector<unsigned char> scratchVals;
    vector<vector<u64>> bucket(NB);
    cur.push_back(0ULL | (1ULL << 61));   // key 0, count 1
    for (int i = 0; i <= GH; i++) {
        for (int j = 0; j <= GW; j++) {
            for (auto& bk : bucket) bk.clear();
            bool consume = (i >= 1 && j <= GW - 1 && clue[i - 1][j] >= 0);
            bool compute = (i <= GH - 1 && j >= 1 && clue[i][j - 1] >= 0);
            for (u64 e : cur) {
                u64 s = e & KEYMASK; unsigned cnt = (unsigned)(e >> 61);
                bool done = (s >> DONEBIT) & 1;
                int a = plugAt(s, j), b = plugAt(s, j + 1);
                auto emit = [&](u64 base, int rt, int dn) {
                    u64 t = base;
                    if (consume) {
                        int need = (int)((t >> (NEEDOFF + j)) & 1);
                        if (rt != need) return;
                        t &= ~(1ULL << (NEEDOFF + j));
                    }
                    if (compute) {
                        int tt = (a != 0) + (plugAt(s, j - 1) != 0) + dn;
                        int need = clue[i][j - 1] - tt;
                        if (need < 0 || need > 1) return;
                        if (need) t |= (1ULL << (NEEDOFF + j - 1));
                    }
                    if (j == GW && i < GH) t = (t & ~PLUGMASK) | (((t & PLUGMASK) << 2) & PLUGMASK);
                    bucket[hs64(t) >> 55].push_back(t | ((u64)cnt << 61));
                };
                if (done) { emit(s, 0, 0); continue; }
                if (a == 0 && b == 0) {
                    emit(setPlug(setPlug(s, j, 0), j + 1, 0), 0, 0);
                    if (j < GW && i < GH) emit(setPlug(setPlug(s, j, 1), j + 1, 2), 1, 1);
                } else if (a == 0 || b == 0) {
                    int x = a ? a : b;
                    if (j < GW) emit(setPlug(setPlug(s, j, 0), j + 1, x), 1, 0);
                    if (i < GH) emit(setPlug(setPlug(s, j, x), j + 1, 0), 0, 1);
                } else {
                    u64 t = setPlug(setPlug(s, j, 0), j + 1, 0);
                    if (a == 1 && b == 1) {
                        int depth = 0;
                        for (int p = j + 2; p <= GW + 1; p++) {
                            int v = plugAt(s, p);
                            if (v == 1) depth++;
                            else if (v == 2) { if (depth == 0) { t = setPlug(t, p, 1); break; } depth--; }
                        }
                        emit(t, 0, 0);
                    } else if (a == 2 && b == 2) {
                        int depth = 0;
                        for (int p = j - 1; p >= 0; p--) {
                            int v = plugAt(s, p);
                            if (v == 2) depth++;
                            else if (v == 1) { if (depth == 0) { t = setPlug(t, p, 2); break; } depth--; }
                        }
                        emit(t, 0, 0);
                    } else if (a == 2 && b == 1) {
                        emit(t, 0, 0);
                    } else {  // a==1, b==2: closes the loop
                        if ((t & PLUGMASK) == 0) emit(t | (1ULL << DONEBIT), 0, 0);
                    }
                }
            }
            // dedupe each bucket with a small open-addressing table, accumulate counts (saturating at 6)
            cur.clear();
            for (auto& bk : bucket) {
                if (bk.empty()) continue;
                size_t T = 16; while (T < bk.size() * 2) T <<= 1;
                if (scratchKeys.size() < T) { scratchKeys.resize(T); scratchVals.resize(T); }
                fill(scratchKeys.begin(), scratchKeys.begin() + T, ~0ULL);
                size_t mask = T - 1;
                size_t first = cur.size();
                for (u64 e : bk) {
                    u64 k = e & KEYMASK; unsigned v = (unsigned)(e >> 61);
                    size_t h = (hs64(k) >> 3) & mask;
                    while (scratchKeys[h] != ~0ULL && scratchKeys[h] != k) h = (h + 1) & mask;
                    if (scratchKeys[h] == k) scratchVals[h] = (unsigned char)min(6u, scratchVals[h] + v);
                    else { scratchKeys[h] = k; scratchVals[h] = (unsigned char)v; }
                }
                for (size_t h = 0; h < T; h++) if (scratchKeys[h] != ~0ULL) cur.push_back(scratchKeys[h] | ((u64)scratchVals[h] << 61));
                (void)first;
            }
            if (cur.size() > stateCap) return -1;
            if ((double)clock() / CLOCKS_PER_SEC > deadlineSec) return -1;
        }
    }
    int total = 0;
    for (u64 e : cur) {
        u64 s = e & KEYMASK;
        if (((s >> DONEBIT) & 1) && (s & PLUGMASK) == 0 && ((s >> NEEDOFF) & ((1ULL << GW) - 1)) == 0) total += (int)(e >> 61);
    }
    return min(total, 6);
}

int main(int argc, char** argv) {
    if (argc < 3) { printf("usage\nPOINTS 0\n"); return 0; }
    int mode = 0;
    {
        ifstream in(argv[1]);
        if (!(in >> mode)) { printf("bad input\nPOINTS 0\n"); return 0; }
    }
    // read output
    string raw;
    {
        FILE* f = fopen(argv[2], "rb");
        if (!f) finish(0, "cannot open output");
        char tmp[1 << 16]; size_t r;
        while ((r = fread(tmp, 1, sizeof tmp, f)) > 0) {
            raw.append(tmp, r);
            if (raw.size() > (1 << 22)) { fclose(f); finish(0, "output too large"); }
        }
        fclose(f);
    }
    vector<string> lines;
    {
        size_t p = 0;
        while (p < raw.size()) {
            size_t e = raw.find('\n', p);
            if (e == string::npos) e = raw.size();
            lines.push_back(raw.substr(p, e - p));
            p = e + 1;
        }
    }
    if (lines.size() < 12) finish(0, "fewer than 12 lines");
    auto okc = [](char c) { return c == ' ' || (c >= '0' && c <= '3'); };
    string grid[12];
    for (int i = 0; i < 12; i++) {
        string s = lines[i];
        size_t b = 0, e = s.size();
        while (b < e && !okc(s[b])) b++;
        while (e > b && !okc(s[e - 1])) e--;
        s = s.substr(b, e - b);
        if (s.size() != 12) finish(0, "row does not have exactly 12 characters");
        grid[i] = s;
    }
    for (size_t i = 12; i < lines.size(); i++) {
        string s = lines[i];
        if (!s.empty() && s.back() == '\r') s.pop_back();
        if (!s.empty()) finish(0, "extra non-empty line after the 12 rows");
    }
    int ones = 0;
    for (int i = 0; i < 12; i++)
        for (int j = 0; j < 12; j++) {
            char t = TEMPLATE[i][j], c = grid[i][j];
            if (t == ' ') {
                if (c != ' ') finish(0, "blank template position not blank");
                clue[i][j] = -1;
            } else {
                if (c < '0' || c > '3') finish(0, "clue position without a digit 0-3");
                if (mode == 1 && c == '0') finish(0, "digit 0 not allowed in this mode");
                clue[i][j] = c - '0';
                if (c == '1') ones++;
            }
        }
    int c = countSolutions(6.0, 4000000);
    double u = ones / 56.0;
    double P;
    string note;
    if (c < 0) {
        // resource exhaustion (not expected): the puzzle is hugely under-constrained -> treat as >=6 solutions
        c = 6; note = " (solution counter exhausted its budget; treated as >= 6)";
    }
    if (c == 0) P = 0;
    else if (c >= 6) P = 1 + 9 * u;
    else if (c == 5) P = 10 + 10 * u;
    else if (c == 4) P = 20 + 10 * u;
    else if (c == 3) P = 30 + 10 * u;
    else if (c == 2) P = 40 + 10 * u;
    else {
        double L = 50 + 50 * u;
        int E = 56 - ones;
        if (E == 0) P = 100;
        else if (L <= 60) P = L;
        else P = min(100.0, 60.0 + log(44.8 / E));
    }
    char buf[200]; snprintf(buf, sizeof buf, "solutions(capped)=%d ones=%d%s", c, ones, note.c_str());
    finish(P, buf);
}
