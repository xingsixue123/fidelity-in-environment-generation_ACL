// Checker for problem 145 (Number Loop construction on a fixed 12x12 clue template).
// Counts the single-loop solutions of the submitted puzzle (saturating at 6) with a frontier
// ("plug") dynamic programme over the 13x13 grid vertices, then applies the bucket scoring.
#include "common.h"
#include <algorithm>
using namespace chk;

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

// ---------------------------------------------------------------- open-addressing map key -> saturating count
struct Map {
    std::vector<uint64_t> keys;
    std::vector<uint8_t> vals;
    std::vector<uint32_t> used;
    size_t mask = 0;
    static constexpr uint64_t EMPTY = ~0ULL;
    void init(size_t cap) {
        size_t c = 1;
        while (c < cap * 2) c <<= 1;
        keys.assign(c, EMPTY);
        vals.assign(c, 0);
        used.clear();
        mask = c - 1;
    }
    static inline size_t hsh(uint64_t k) {
        k ^= k >> 33; k *= 0xff51afd7ed558ccdULL; k ^= k >> 33; k *= 0xc4ceb9fe1a85ec53ULL; k ^= k >> 33;
        return (size_t)k;
    }
    void grow() {
        std::vector<uint64_t> ok;
        std::vector<uint8_t> ov;
        ok.reserve(used.size()); ov.reserve(used.size());
        for (uint32_t i : used) { ok.push_back(keys[i]); ov.push_back(vals[i]); }
        init(keys.size());   // doubles capacity (init uses cap*2)
        for (size_t i = 0; i < ok.size(); ++i) add(ok[i], ov[i]);
    }
    inline void add(uint64_t k, uint8_t v) {
        if ((used.size() + 1) * 2 > keys.size()) grow();
        size_t i = hsh(k) & mask;
        while (keys[i] != EMPTY && keys[i] != k) i = (i + 1) & mask;
        if (keys[i] == EMPTY) { keys[i] = k; vals[i] = 0; used.push_back((uint32_t)i); }
        unsigned s = vals[i] + v;
        vals[i] = (uint8_t)(s > 6 ? 6 : s);
    }
    size_t size() const { return used.size(); }
};

// state layout: bits 0..27 plugs (14 positions x 2 bits: 0 none, 1 '(', 2 ')'),
// bits 28..39 h bits (12 columns), bit 40 closed flag.
static inline int plug(uint64_t s, int i) { return (int)((s >> (2 * i)) & 3); }
static inline uint64_t setPlug(uint64_t s, int i, int v) { return (s & ~(3ULL << (2 * i))) | ((uint64_t)v << (2 * i)); }
static inline int hbit(uint64_t s, int j) { return (int)((s >> (28 + j)) & 1); }
static inline uint64_t setH(uint64_t s, int j, int v) { return (s & ~(1ULL << (28 + j))) | ((uint64_t)v << (28 + j)); }
static const uint64_t CLOSED = 1ULL << 40;
static uint64_t PLUGMASK = (1ULL << 28) - 1;   // (W+2) plug positions x 2 bits

static int clue[12][12];
static int W = 12;   // board size (cells per side); 12 for the real problem, smaller in unit tests

static int countSolutions() {
    PLUGMASK = (1ULL << (2 * (W + 2))) - 1;
    Map cur, nxt;
    cur.init(1024);
    cur.add(0, 1);
    for (int r = 0; r <= W; ++r) {
        for (int c = 0; c <= W; ++c) {
            nxt.init(std::max<size_t>(1024, cur.size()));
            const bool canR = c < W, canD = r < W;
            const int cellAbove = (r >= 1 && c <= W - 1) ? clue[r - 1][c] : -1;   // cell (r-1,c): finished here
            const int cellBelow = (r <= W - 1 && c <= W - 1) ? clue[r][c] : -1;   // cell (r,c): top+left decided here
            const int cellBL = (r <= W - 1 && c >= 1) ? clue[r][c - 1] : -1;      // cell (r,c-1): right decided here
            for (uint32_t idx : cur.used) {
                const uint64_t s = cur.keys[idx];
                const uint8_t cnt = cur.vals[idx];
                const int a = plug(s, c), b = plug(s, c + 1);
                const bool closed = (s & CLOSED) != 0;
                auto emit = [&](uint64_t t, int R, int D) {
                    // clue of cell (r-1,c): top=h[c], left=up plug b, right=up plug at c+2, bottom=R
                    if (cellAbove >= 0) {
                        int tot = hbit(s, c) + (b != 0) + (plug(s, c + 2) != 0) + R;
                        if (tot != cellAbove) return;
                    }
                    // partial check of cell (r,c): top=R, left=D
                    if (cellBelow >= 0) {
                        int part = R + D;
                        if (part > cellBelow || part + 2 < cellBelow) return;
                    }
                    // partial check of cell (r,c-1): top=h[c-1] (already H(r,c-1)), left=down plug at c-1, right=D
                    if (cellBL >= 0) {
                        int part = hbit(s, c - 1) + (plug(s, c - 1) != 0) + D;
                        if (part > cellBL || part + 1 < cellBL) return;
                    }
                    if (c <= W - 1) t = setH(t, c, (cellBelow >= 0) ? R : 0);
                    nxt.add(t, cnt);
                };
                if (closed) {
                    // loop already closed: no more edges
                    uint64_t t = s;
                    emit(t, 0, 0);
                    continue;
                }
                if (a == 0 && b == 0) {
                    emit(s, 0, 0);
                    if (canR && canD) {
                        uint64_t t = setPlug(setPlug(s, c, 1), c + 1, 2);
                        emit(t, 1, 1);
                    }
                } else if (a == 0 || b == 0) {
                    int x = a ? a : b;
                    if (canD) emit(setPlug(setPlug(s, c, x), c + 1, 0), 0, 1);
                    if (canR) emit(setPlug(setPlug(s, c, 0), c + 1, x), 1, 0);
                } else {
                    uint64_t t = setPlug(setPlug(s, c, 0), c + 1, 0);
                    if (a == 1 && b == 1) {
                        // partner ')' of b becomes '('
                        int depth = 0;
                        for (int i = c + 2; i <= W + 1; ++i) {
                            int v = plug(t, i);
                            if (v == 1) ++depth;
                            else if (v == 2) { if (depth == 0) { t = setPlug(t, i, 1); break; } --depth; }
                        }
                        emit(t, 0, 0);
                    } else if (a == 2 && b == 2) {
                        // partner '(' of a becomes ')'
                        int depth = 0;
                        for (int i = c - 1; i >= 0; --i) {
                            int v = plug(t, i);
                            if (v == 2) ++depth;
                            else if (v == 1) { if (depth == 0) { t = setPlug(t, i, 2); break; } --depth; }
                        }
                        emit(t, 0, 0);
                    } else if (a == 2 && b == 1) {
                        emit(t, 0, 0);
                    } else {  // a == '(' and b == ')': closes a loop
                        if ((t & PLUGMASK) == 0) emit(t | CLOSED, 0, 0);
                    }
                }
            }
            std::swap(cur, nxt);
        }
        // end of row: shift plugs one position to the right (position 13 must be empty, guaranteed by canR)
        Map sh;
        sh.init(std::max<size_t>(1024, cur.size()));
        for (uint32_t idx : cur.used) {
            uint64_t s = cur.keys[idx];
            uint64_t pl = s & PLUGMASK;
            uint64_t rest = s & ~PLUGMASK;
            pl = (pl << 2) & PLUGMASK;
            sh.add(rest | pl, cur.vals[idx]);
        }
        std::swap(cur, sh);
    }
    int total = 0;
    for (uint32_t idx : cur.used)
        if ((cur.keys[idx] & CLOSED) && (cur.keys[idx] & PLUGMASK) == 0) total = std::min(6, total + cur.vals[idx]);
    return total;
}

#ifdef UNIT_TEST
// reads: W, then W lines of W chars ('.' blank or digit); prints the saturated solution count
int main() {
    if (scanf("%d", &W) != 1) return 1;
    char buf[64];
    for (int i = 0; i < W; ++i) { if (scanf("%63s", buf) != 1) return 1; for (int j = 0; j < W; ++j) clue[i][j] = buf[j] == '.' ? -1 : buf[j] - '0'; }
    printf("%d\n", countSolutions());
}
#else
int main(int argc, char** argv) {
    if (argc < 3) finish(0, "usage: check <input> <output> [ref]");
    Reader in(argv[1]);
    long long mode;
    if (!in.readInt(mode, 0, 1)) finish(0, "bad input file");
    const char lo = (mode == 0) ? '0' : '1';

    Reader out(argv[2]);
    std::string line;
    bool tooLong = false;
    int ones = 0;
    for (int i = 0; i < 12; ++i) {
        if (!out.line(line, 64, &tooLong)) fail("output has fewer than 12 lines");
        if (tooLong || line.size() != 12) fail("line " + std::to_string(i + 1) + " does not have exactly 12 characters");
        for (int j = 0; j < 12; ++j) {
            char t = TEMPLATE[i][j], ch = line[j];
            if (t == ' ') {
                if (ch != ' ') fail("line " + std::to_string(i + 1) + " column " + std::to_string(j + 1) + " must be a space");
                clue[i][j] = -1;
            } else {
                if (ch < lo || ch > '3') fail("line " + std::to_string(i + 1) + " column " + std::to_string(j + 1) + " must be an allowed digit");
                clue[i][j] = ch - '0';
                if (ch == '1') ++ones;
            }
        }
    }
    // anything after the 12 lines must be whitespace only
    if (!out.atEofIgnoringWs()) fail("unexpected content after the 12 lines");

    int c = countSolutions();
    double u = ones / 56.0;
    double L;
    switch (c) {
        case 0: L = 0; break;
        case 1: L = 50 + 50 * u; break;
        case 2: L = 40 + 10 * u; break;
        case 3: L = 30 + 10 * u; break;
        case 4: L = 20 + 10 * u; break;
        case 5: L = 10 + 10 * u; break;
        default: L = 1 + 9 * u; break;
    }
    double pts = L;
    if (c == 1) {
        int E = 56 - ones;          // physical deficit 56*(1-u)
        if (E == 0) pts = 100;
        else pts = bandScore(L, 44.8 / (double)E);
    }
    finish(pts, "OK solutions=" + std::string(c >= 6 ? ">=6" : std::to_string(c)) + " ones=" + std::to_string(ones));
}
#endif
