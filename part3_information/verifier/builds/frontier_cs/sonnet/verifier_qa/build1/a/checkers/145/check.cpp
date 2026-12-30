// Problem 145 (Number Loop Construction): count loop solutions (capped at 6) of the submitted 12x12 clue grid.
// usage: check <input> <contestant output> <reference (unused)>
// Solution counting: frontier ("plug") DP over the 13x13 grid vertices with connectivity labels, clue constraints
// checked through "forced bottom edge" bits, counts saturating at 6.
#include "tok.h"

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

static int clueV[12][12];

struct Ent { uint64_t k; uint64_t v; };
struct HMap {
    vector<Ent> t;
    size_t mask = 0, n = 0;
    static constexpr uint64_t EMPTY = ~0ULL;
    void init(size_t cap) {
        size_t c = 1024;
        while (c * 6 / 10 < cap) c <<= 1;
        t.assign(c, Ent{EMPTY, 0});
        mask = c - 1;
        n = 0;
    }
    static inline uint64_t hsh(uint64_t x) {
        x ^= x >> 33; x *= 0xff51afd7ed558ccdULL; x ^= x >> 33; x *= 0xc4ceb9fe1a85ec53ULL; x ^= x >> 33;
        return x;
    }
    inline void add(uint64_t k, uint64_t v) {
        if ((n + 1) * 10 > t.size() * 6) grow();
        size_t i = hsh(k) & mask;
        while (true) {
            Ent& e = t[i];
            if (e.k == EMPTY) { e.k = k; e.v = v > 6 ? 6 : v; n++; return; }
            if (e.k == k) { uint64_t s = e.v + v; e.v = s > 6 ? 6 : s; return; }
            i = (i + 1) & mask;
        }
    }
    void grow() {
        vector<Ent> old = std::move(t);
        size_t c = old.size() * 2;
        t.assign(c, Ent{EMPTY, 0});
        mask = c - 1;
        n = 0;
        for (auto& e : old) if (e.k != EMPTY) add(e.k, e.v);
    }
    void compact(vector<Ent>& out) const {
        out.clear();
        out.reserve(n);
        for (auto& e : t) if (e.k != EMPTY) out.push_back(e);
    }
};

// returns number of loop solutions capped at 6.
// State = 14 two-bit "slots" (0 empty, 1 '(' , 2 ')') describing the frontier plugs in geometric order with their
// non-crossing connectivity, 12 "forced bottom edge" bits (one per clue column), and a "loop closed" flag.
// At vertex (r,c): slot c = left plug, slot c+1 = up plug; they are replaced by (down plug, right plug).
static int countSolutions() {
    HMap nxt;
    vector<Ent> cur;
    cur.push_back(Ent{0, 1});
    const uint64_t SLOTMASK = (1ULL << 28) - 1;
    for (int r = 0; r <= 12; r++) {
        for (int c = 0; c <= 12; c++) {
            nxt.init(cur.size() + 16);
            const bool oldClue = (r >= 1 && c <= 11 && clueV[r - 1][c] >= 0);
            const bool newClue = (c >= 1 && r <= 11 && clueV[r][c - 1] >= 0);
            const int newD = newClue ? clueV[r][c - 1] : 0;
            const uint64_t pairMask = 15ULL << (2 * c);
            for (size_t idx = 0; idx < cur.size(); idx++) {
                const uint64_t key = cur[idx].k;
                const uint64_t cnt = cur[idx].v;
                uint64_t slots = key & SLOTMASK;
                uint32_t fb = (key >> 28) & 0xFFF;
                const uint64_t closed = (key >> 40) & 1;
                const int Lp = (slots >> (2 * c)) & 3, U = (slots >> (2 * c + 2)) & 3;
                int fbReq = -1;
                if (oldClue) fbReq = (fb >> c) & 1;
                fb &= ~(1u << c);
                const uint64_t rest = slots & ~pairMask;
                int leftEdge = 0;
                if (newClue) leftEdge = ((slots >> (2 * (c - 1))) & 3) ? 1 : 0;
                const int inDeg = (Lp ? 1 : 0) + (U ? 1 : 0);
                for (int R = 0; R <= 1; R++) {
                    if (R && (c == 12 || closed)) continue;
                    if (fbReq >= 0 && R != fbReq) continue;
                    for (int D = 0; D <= 1; D++) {
                        if (D && (r == 12 || closed)) continue;
                        const int deg = inDeg + R + D;
                        if (deg != 0 && deg != 2) continue;
                        uint32_t nfb = fb;
                        if (newClue) {
                            int need = newD - (Lp ? 1 : 0) - leftEdge - D;
                            if (need < 0 || need > 1) continue;
                            nfb |= (uint32_t)need << (c - 1);
                        }
                        uint64_t ns = rest;       // new slots
                        uint64_t nclosed = closed;
                        if (inDeg == 0) {
                            if (R && D) ns |= (1ULL << (2 * c)) | (2ULL << (2 * c + 2));   // '(' at D, ')' at R
                        } else if (inDeg == 1) {
                            const uint64_t x = Lp ? Lp : U;
                            if (D) ns |= x << (2 * c);
                            else ns |= x << (2 * c + 2);
                        } else {
                            if (Lp == 1 && U == 2) {
                                if (rest) continue;      // closing a loop while other plugs exist
                                nclosed = 1;
                            } else if (Lp == 2 && U == 1) {
                                // different components: ends join, nothing else changes
                            } else if (Lp == 1 && U == 1) {
                                int depth = 1, j = c + 2;
                                for (; j < 14; j++) {
                                    int sy = (ns >> (2 * j)) & 3;
                                    if (sy == 1) depth++;
                                    else if (sy == 2 && --depth == 0) break;
                                }
                                ns = (ns & ~(3ULL << (2 * j))) | (1ULL << (2 * j));
                            } else {  // Lp == 2 && U == 2
                                int depth = 1, j = c - 1;
                                for (; j >= 0; j--) {
                                    int sy = (ns >> (2 * j)) & 3;
                                    if (sy == 2) depth++;
                                    else if (sy == 1 && --depth == 0) break;
                                }
                                ns = (ns & ~(3ULL << (2 * j))) | (2ULL << (2 * j));
                            }
                        }
                        if (c == 12) ns <<= 2;        // row change: shift the frontier by one slot (slot 13 is empty)
                        nxt.add(ns | ((uint64_t)nfb << 28) | (nclosed << 40), cnt);
                    }
                }
            }
            nxt.compact(cur);
        }
    }
    int total = 0;
    for (auto& e : cur) if ((e.k >> 40) & 1) total += (int)e.v;
    return min(total, 6);
}

int main(int argc, char** argv) {
    install_guard(9.0);
    if (argc < 3) grader_failure("usage");
    FILE* fin = fopen(argv[1], "r");
    if (!fin) grader_failure("cannot open input");
    int mode;
    if (fscanf(fin, "%d", &mode) != 1 || (mode != 0 && mode != 1)) grader_failure("bad input");
    fclose(fin);

    // ---- read output ----
    FILE* f = fopen(argv[2], "rb");
    if (!f) fail("cannot open output");
    string data;
    char buf[1 << 14];
    size_t rr;
    while ((rr = fread(buf, 1, sizeof buf, f)) > 0) {
        data.append(buf, rr);
        if (data.size() > (1 << 20)) fail("output too large");
    }
    fclose(f);
    vector<string> lines;
    {
        size_t st = 0;
        for (size_t i = 0; i <= data.size(); i++) {
            if (i == data.size() || data[i] == '\n') {
                if (i == data.size() && st == i) break;   // no empty "line" after the final newline
                lines.push_back(data.substr(st, i - st));
                st = i + 1;
            }
        }
    }
    if (lines.size() < 12) fail("fewer than 12 lines");
    for (size_t i = 12; i < lines.size(); i++) {
        string t = lines[i];
        if (!t.empty() && t.back() == '\r') t.pop_back();
        if (!t.empty()) fail("extra non-empty output after the 12th row");
    }
    string rows[12];
    for (int i = 0; i < 12; i++) {
        string t = lines[i];
        size_t a = 0, b = t.size();
        auto keep = [](char ch) { return ch == ' ' || (ch >= '0' && ch <= '3'); };
        while (b > a && !keep(t[b - 1])) b--;
        while (a < b && !keep(t[a])) a++;
        rows[i] = t.substr(a, b - a);
        if (rows[i].size() != 12) fail("row " + to_string(i + 1) + " does not have exactly 12 characters");
    }
    int ones = 0;
    for (int i = 0; i < 12; i++)
        for (int j = 0; j < 12; j++) {
            char ch = rows[i][j];
            clueV[i][j] = -1;
            if (TEMPLATE[i][j] == ' ') {
                if (ch != ' ') fail("blank template position (" + to_string(i + 1) + "," + to_string(j + 1) + ") is not a space");
            } else {
                if (ch < '0' || ch > '3') fail("clue position (" + to_string(i + 1) + "," + to_string(j + 1) + ") is not a digit 0-3");
                if (mode == 1 && ch == '0') fail("digit 0 is not allowed in mode 1");
                clueV[i][j] = ch - '0';
                if (ch == '1') ones++;
            }
        }
    int c = countSolutions();
    double u = ones / 56.0, L = 0, P = 0;
    if (c == 0) L = 0;
    else if (c >= 6) L = 1 + 9 * u;
    else if (c == 5) L = 10 + 10 * u;
    else if (c == 4) L = 20 + 10 * u;
    else if (c == 3) L = 30 + 10 * u;
    else if (c == 2) L = 40 + 10 * u;
    else L = 50 + 50 * u;
    if (c == 1) {
        double E = 56.0 * (1.0 - u);
        if (ones == 56) P = 100;
        else if (L <= 60.0) P = L;
        else P = min(100.0, 60.0 + log(44.8 / E));
    } else P = L;
    char out[200];
    snprintf(out, sizeof out, "ok: solutions=%d%s ones=%d", c, c >= 6 ? "+" : "", ones);
    finish(P, out);
}
