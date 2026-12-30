// Checker for problem 145 (Number Loop / Slitherlink construction on a fixed 12x12 template).
// usage: check <input> <output> <ref>
// Counts single-loop solutions of the submitted puzzle exactly (capped at 6) with a
// vertex-by-vertex frontier DP (connectivity labels of the crossing edges + the top-edge
// bit of each open clue cell + a "loop closed" flag).
#include "ckcommon.h"
#include <algorithm>
#include <cstdint>
using namespace ck;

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

static int clue[12][12];  // -1 blank, else digit
static int NR = 12, NC = 12;  // grid size in cells (parametrized for self-tests)

// ---- state encoding ----
// bits 0..38 : slot[0..12] (3 bits each), bits 39..41: left plug, bits 42..53: top bits for
// columns 0..11, bit 54: closed flag.
static const int LEFT_SHIFT = 39, BITS_SHIFT = 42, CLOSED_SHIFT = 54;
static inline int getSlot(uint64_t s, int j) { return (int)((s >> (3 * j)) & 7); }

// Compact open-addressing table: entry = (state << 3) | count, 0 = empty slot.
struct Table {
    std::vector<uint64_t> a; size_t mask = 0, n = 0;
    void reset(size_t want) {
        size_t c = 1024; while (c < want) c <<= 1;
        if (a.size() < c) { std::vector<uint64_t>().swap(a); a.assign(c, 0); }
        else std::fill(a.begin(), a.begin() + c, 0);
        mask = c - 1; n = 0;
    }
    size_t cap() const { return mask + 1; }
    static inline size_t hsh(uint64_t k) { return (size_t)((k * 0x9E3779B97F4A7C15ULL) >> 17); }
    inline void add(uint64_t k, int v) {
        size_t h = hsh(k) & mask;
        while (true) {
            uint64_t e = a[h];
            if (e == 0) { a[h] = (k << 3) | (uint64_t)(v > 6 ? 6 : v); if (++n * 10 > cap() * 7) grow(); return; }
            if ((e >> 3) == k) { int t = (int)(e & 7) + v; a[h] = (k << 3) | (uint64_t)(t > 6 ? 6 : t); return; }
            h = (h + 1) & mask;
        }
    }
    void grow() {
        std::vector<uint64_t> old; old.swap(a);
        size_t oc = mask + 1, c = oc * 2;
        a.assign(c, 0); mask = c - 1; n = 0;
        for (size_t i = 0; i < oc; i++) if (old[i]) {
            uint64_t k = old[i] >> 3; size_t h = hsh(k) & mask;
            while (a[h]) h = (h + 1) & mask;
            a[h] = old[i]; n++;
        }
    }
};

// Normalize labels (slots 0..12 then left) to first-appearance order.
static inline uint64_t normalize(int slot[13], int left, uint64_t bits, int closed) {
    int map[9] = {0, 0, 0, 0, 0, 0, 0, 0, 0}; int nxt = 1;
    uint64_t s = 0;
    for (int j = 0; j < 13; j++) {
        int v = slot[j];
        if (v) { if (!map[v]) map[v] = nxt++; v = map[v]; }
        s |= (uint64_t)v << (3 * j);
    }
    int v = left;
    if (v) { if (!map[v]) map[v] = nxt++; v = map[v]; }
    s |= (uint64_t)v << LEFT_SHIFT;
    s |= bits << BITS_SHIFT;
    s |= (uint64_t)closed << CLOSED_SHIFT;
    return s;
}

[[maybe_unused]] static int countSolutionsLabels() {
    Table cur, nxt;
    cur.reset(1024); nxt.reset(1024);
    cur.add(0, 1);
    for (int r = 0; r <= NR; r++) {
        for (int c = 0; c <= NC; c++) {
            nxt.reset(cur.n * 2 + 16);
            for (size_t hi = 0; hi <= cur.mask; hi++) {
                if (!cur.a[hi]) continue;
                uint64_t s = cur.a[hi] >> 3; int cnt = (int)(cur.a[hi] & 7);
                int slot[13];
                for (int j = 0; j < 13; j++) slot[j] = getSlot(s, j);
                int Lf = (int)((s >> LEFT_SHIFT) & 7);
                uint64_t bits = (s >> BITS_SHIFT) & 0xFFF;
                int closed = (int)((s >> CLOSED_SHIFT) & 1);
                int U = slot[c];
                for (int R = 0; R <= (c < NC ? 1 : 0); R++)
                    for (int D = 0; D <= (r < NR ? 1 : 0); D++) {
                        int deg = (U > 0) + (Lf > 0) + R + D;
                        if (deg != 0 && deg != 2) continue;
                        if (closed && (R || D)) continue;
                        // clue of cell (r-1, c) is complete now
                        if (r >= 1 && c < NC && clue[r - 1][c] >= 0) {
                            int top = (int)((bits >> c) & 1);
                            int sum = top + (U > 0) + (slot[c + 1] > 0) + R;
                            if (sum != clue[r - 1][c]) continue;
                        }
                        // early partial checks: cell (r, c) knows top=R, left=D
                        if (r < NR && c < NC && clue[r][c] >= 0) {
                            int part = R + D;
                            if (part > clue[r][c] || part + 2 < clue[r][c]) continue;
                        }
                        // cell (r, c-1) knows top, left and now right=D; only bottom remains
                        if (r < NR && c >= 1 && clue[r][c - 1] >= 0) {
                            int part = (int)((bits >> (c - 1)) & 1) + (slot[c - 1] > 0) + D;
                            if (part > clue[r][c - 1] || part + 1 < clue[r][c - 1]) continue;
                        }
                        int ns[13]; for (int j = 0; j < 13; j++) ns[j] = slot[j];
                        int nleft = 0, nclosed = closed;
                        if (U == 0 && Lf == 0) {
                            if (R && D) { ns[c] = 8 - 1; nleft = 7; }  // fresh label 7
                            else { ns[c] = 0; nleft = 0; }
                        } else if (U == 0 || Lf == 0) {
                            int x = U ? U : Lf;
                            ns[c] = D ? x : 0; nleft = R ? x : 0;
                        } else {
                            // both incoming: R = D = 0
                            ns[c] = 0; nleft = 0;
                            if (U == Lf) {
                                bool others = false;
                                for (int j = 0; j < 13; j++) if (j != c && slot[j]) { others = true; break; }
                                if (others) continue;  // would close a loop while other paths remain
                                nclosed = 1;
                            } else {
                                for (int j = 0; j < 13; j++) if (ns[j] == U) ns[j] = Lf;
                            }
                        }
                        uint64_t nbits = bits;
                        if (c < NC) {
                            nbits &= ~(1ULL << c);
                            if (r < NR && clue[r][c] >= 0 && R) nbits |= 1ULL << c;
                        }
                        nxt.add(normalize(ns, nleft, nbits, nclosed), cnt);
                    }
            }
            std::swap(cur, nxt);
        }
    }
    int total = 0;
    for (size_t hi = 0; hi <= cur.mask; hi++) {
        if (!cur.a[hi]) continue;
        uint64_t s = cur.a[hi] >> 3;
        if ((s >> CLOSED_SHIFT) & 1) { total += (int)(cur.a[hi] & 7); if (total > 6) total = 6; }
    }
    return total;
}

// Bracket-encoded frontier DP (used by the checker; countSolutionsLabels is the older
// label-based variant kept for self-tests). Frontier positions 0..13 at vertex (r,c):
// positions 0..c-1 = down plugs of row r, position c = left plug, position c+1 = up plug
// of column c, positions c+2..13 = up plugs of columns c+1..12. Plug codes: 0 none,
// 1 '(' (left end of a path), 2 ')' (right end). Bits 28..39: top edge of the open clue
// cell per column, bit 40: loop closed.
static const int BR_BITS = 28, BR_CLOSED = 40;
static inline int bget(uint64_t s, int i) { return (int)((s >> (2 * i)) & 3); }
static inline uint64_t bset(uint64_t s, int i, int v) { return (s & ~(3ULL << (2 * i))) | ((uint64_t)v << (2 * i)); }
static int matchRight(uint64_t s, int i) {  // position of ')' matching '(' at i
    int d = 0;
    for (int j = i; j < 14; j++) { int v = bget(s, j); if (v == 1) d++; else if (v == 2) { if (--d == 0) return j; } }
    return -1;
}
static int matchLeft(uint64_t s, int i) {   // position of '(' matching ')' at i
    int d = 0;
    for (int j = i; j >= 0; j--) { int v = bget(s, j); if (v == 2) d++; else if (v == 1) { if (--d == 0) return j; } }
    return -1;
}
static int countSolutions() {
    Table cur, nxt;
    cur.reset(1024); nxt.reset(1024);
    cur.add(0, 1);
    const uint64_t PLUGMASK = (1ULL << 28) - 1;
    for (int r = 0; r <= NR; r++) {
        if (r > 0) {  // row transition: shift plugs right by one position (position 13 is empty)
            nxt.reset(cur.n * 2 + 16);
            for (size_t hi = 0; hi <= cur.mask; hi++) {
                if (!cur.a[hi]) continue;
                uint64_t s = cur.a[hi] >> 3;
                uint64_t pl = s & PLUGMASK;
                uint64_t ns = (s & ~PLUGMASK) | ((pl << 2) & PLUGMASK);
                nxt.add(ns, (int)(cur.a[hi] & 7));
            }
            std::swap(cur, nxt);
        }
        for (int c = 0; c <= NC; c++) {
            nxt.reset(cur.n * 2 + 16);
            for (size_t hi = 0; hi <= cur.mask; hi++) {
                if (!cur.a[hi]) continue;
                uint64_t s = cur.a[hi] >> 3; int cnt = (int)(cur.a[hi] & 7);
                int p = bget(s, c), q = bget(s, c + 1);
                uint64_t bits = (s >> BR_BITS) & 0xFFF;
                int closed = (int)((s >> BR_CLOSED) & 1);
                for (int R = 0; R <= (c < NC ? 1 : 0); R++)
                    for (int D = 0; D <= (r < NR ? 1 : 0); D++) {
                        int deg = (p != 0) + (q != 0) + R + D;
                        if (deg != 0 && deg != 2) continue;
                        if (closed && (R || D)) continue;
                        if (r >= 1 && c < NC && clue[r - 1][c] >= 0) {
                            int sum = (int)((bits >> c) & 1) + (q != 0) + (bget(s, c + 2) != 0) + R;
                            if (sum != clue[r - 1][c]) continue;
                        }
                        if (r < NR && c < NC && clue[r][c] >= 0) {
                            int part = R + D;
                            if (part > clue[r][c] || part + 2 < clue[r][c]) continue;
                        }
                        if (r < NR && c >= 1 && clue[r][c - 1] >= 0) {
                            int part = (int)((bits >> (c - 1)) & 1) + (bget(s, c - 1) != 0) + D;
                            if (part > clue[r][c - 1] || part + 1 < clue[r][c - 1]) continue;
                        }
                        uint64_t ns = s;
                        int nclosed = closed;
                        if (p == 0 && q == 0) {
                            if (R && D) { ns = bset(bset(ns, c, 1), c + 1, 2); }
                        } else if (p == 0 || q == 0) {
                            int x = p ? p : q;
                            ns = bset(bset(ns, c, D ? x : 0), c + 1, R ? x : 0);
                        } else {
                            ns = bset(bset(ns, c, 0), c + 1, 0);
                            if (p == 1 && q == 2) {          // the two ends of one path: close the loop
                                if ((ns & PLUGMASK) != 0) continue;
                                nclosed = 1;
                            } else if (p == 1 && q == 1) {   // partner of q becomes '('
                                int j = matchRight(s, c + 1);
                                ns = bset(ns, j, 1);
                            } else if (p == 2 && q == 2) {   // partner of p becomes ')'
                                int j = matchLeft(s, c);
                                ns = bset(ns, j, 2);
                            }                                 // p==2 && q==1: nothing to relabel
                        }
                        uint64_t nbits = bits;
                        if (c < NC) {
                            nbits &= ~(1ULL << c);
                            if (r < NR && clue[r][c] >= 0 && R) nbits |= 1ULL << c;
                        }
                        ns = (ns & PLUGMASK) | (nbits << BR_BITS) | ((uint64_t)nclosed << BR_CLOSED);
                        nxt.add(ns, cnt);
                    }
            }
            std::swap(cur, nxt);
        }
    }
    int total = 0;
    for (size_t hi = 0; hi <= cur.mask; hi++) {
        if (!cur.a[hi]) continue;
        uint64_t s = cur.a[hi] >> 3;
        if ((s >> BR_CLOSED) & 1) { total += (int)(cur.a[hi] & 7); if (total > 6) total = 6; }
    }
    return total;
}

int main(int argc, char** argv) {
    if (argc < 3) finish(0, "usage: check in out [ref]");
    FILE* fin = fopen(argv[1], "r");
    if (!fin) finish(0, "cannot open input");
    int mode;
    if (fscanf(fin, "%d", &mode) != 1 || (mode != 0 && mode != 1)) finish(0, "bad input");
    fclose(fin);
    char lo = mode == 0 ? '0' : '1';

    Reader R(argv[2]);
    std::vector<std::string> lines;
    std::string ln;
    bool tl = false;
    while ((int)lines.size() < 12 && R.line(ln, 100, &tl)) {
        if (tl) reject("line " + std::to_string(lines.size() + 1) + " is too long");
        if (!ln.empty() && ln.back() == '\r') ln.pop_back();
        lines.push_back(ln);
    }
    if (lines.size() < 12) reject("fewer than 12 lines");
    // anything after the 12th line must be whitespace only
    {
        int ch; long long scanned = 0;
        while ((ch = R.get()) != -1) {
            if (!Reader::isws(ch)) reject("extra content after the 12th line");
            if (++scanned > (1LL << 24)) break;
        }
    }
    int ones = 0, clues = 0;
    for (int i = 0; i < 12; i++) {
        if (lines[i].size() != 12) reject("line " + std::to_string(i + 1) + " does not have exactly 12 characters");
        for (int j = 0; j < 12; j++) {
            char t = TEMPLATE[i][j], o = lines[i][j];
            if (t == ' ') {
                if (o != ' ') reject("blank template position (" + std::to_string(i + 1) + "," + std::to_string(j + 1) + ") is not a space");
                clue[i][j] = -1;
            } else {
                if (o < lo || o > '3') reject("clue position (" + std::to_string(i + 1) + "," + std::to_string(j + 1) + ") holds a disallowed character");
                clue[i][j] = o - '0';
                clues++;
                if (o == '1') ones++;
            }
        }
    }
    if (clues != 56) finish(0, "internal template error");

    int c = countSolutions();
    double u = ones / 56.0;
    double L;
    if (c == 0) L = 0;
    else if (c >= 6) L = 1 + 9 * u;
    else if (c == 5) L = 10 + 10 * u;
    else if (c == 4) L = 20 + 10 * u;
    else if (c == 3) L = 30 + 10 * u;
    else if (c == 2) L = 40 + 10 * u;
    else L = 50 + 50 * u;
    double P = L;
    if (c == 1) {
        double E = 56.0 * (1 - u);
        double E_int = 56 - ones;  // exact
        (void)E;
        if (ones == 56) P = 100;
        else if (L <= 60) P = L;
        else P = std::min(100.0, 60.0 + std::log(44.8 / E_int));
    }
    printf("solutions=%s%d ones=%d\n", c >= 6 ? ">=" : "", c, ones);
    finish(P);
}
