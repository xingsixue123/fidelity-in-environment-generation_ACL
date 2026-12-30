// Exact counter of single-loop (slitherlink style) solutions, saturating at `cap`.
// Grid of R x C faces (cells), (R+1) x (C+1) vertices.  clue[r][c] in {-1 (blank), 0..4}.
// Vertex-based frontier (plug) DP in row-major vertex order; for every vertex we decide
// its right and down edges (degree must be 0 or 2).  State: down-plug label of every vertex
// column, the pending "left" plug, one bit per face column holding the top edge of the face
// whose bottom edge is still undecided (only for clue faces), and a "loop already closed"
// flag.  Face clues are checked exactly when the face's bottom edge is decided, and
// pruned earlier with partial bounds.  A loop may only be closed when no other plug is
// open; afterwards every further edge must be absent.
#pragma once
#include <cstdint>
#include <cstring>
#include <vector>
#include <algorithm>

namespace loopcount {

typedef unsigned long long u64;

static inline u64 mix(u64 x) {
    x += 0x9e3779b97f4a7c15ULL;
    x = (x ^ (x >> 30)) * 0xbf58476d1ce4e5b9ULL;
    x = (x ^ (x >> 27)) * 0x94d049bb133111ebULL;
    return x ^ (x >> 31);
}

// Open addressing table of packed slots: key | (count << KB); slot==0 means empty
// (counts are always >= 1).
struct Table {
    std::vector<u64> slot;
    u64 mask = 0;
    size_t n = 0;
    int KB = 0;
    u64 keymask = 0;
    u64 cap = 0;
    void init(size_t want, int kb, u64 cp) {
        KB = kb; keymask = (kb >= 64) ? ~0ULL : ((1ULL << kb) - 1); cap = cp;
        size_t c = 1024;
        while (c < want * 2) c <<= 1;
        if (slot.size() != c) slot.assign(c, 0);
        else std::fill(slot.begin(), slot.end(), 0ULL);
        mask = c - 1; n = 0;
    }
    void rehash() {
        std::vector<u64> old;
        old.swap(slot);
        slot.assign(old.size() * 2, 0);
        mask = slot.size() - 1; n = 0;
        for (u64 s : old) if (s) {
            u64 h = mix(s & keymask) & mask;
            while (slot[h]) h = (h + 1) & mask;
            slot[h] = s; n++;
        }
    }
    inline void add(u64 key, u64 cnt) {
        if ((n + 1) * 4 > slot.size() * 3) rehash();
        u64 h = mix(key) & mask;
        while (true) {
            u64 s = slot[h];
            if (!s) { slot[h] = key | (cnt << KB); n++; return; }
            if ((s & keymask) == key) {
                u64 c = (s >> KB) + cnt;
                if (c > cap) c = cap;
                slot[h] = key | (c << KB);
                return;
            }
            h = (h + 1) & mask;
        }
    }
};

static size_t g_peak_states = 0;  // diagnostics

// Returns min(number of solutions, cap).  Needs C+1 <= 13 and cap < 2^(64-keybits).
inline u64 count_loops(int R, int C, const std::vector<std::vector<int>>& clue, u64 cap) {
    const int W = C + 1;            // vertex columns
    const int LEFT_SH = 3 * W;
    const int TOP_SH = 3 * W + 3;
    const int CLOSED_SH = TOP_SH + C;
    const int KB = CLOSED_SH + 1;
    if (KB >= 63) return 0;
    {
        u64 maxcap = (KB >= 63) ? 1 : ((1ULL << (64 - KB)) - 1);
        if (cap > maxcap) cap = maxcap;
    }
    const u64 keymask = (1ULL << KB) - 1;
    auto get3 = [](u64 s, int sh) { return (int)((s >> sh) & 7ULL); };

    Table cur, nxt;
    cur.init(1, KB, cap);
    cur.add(0, 1);
    g_peak_states = 1;
    int lab[16];
    for (int i = 0; i <= R; i++) {
        for (int j = 0; j <= C; j++) {
            nxt.init(cur.n, KB, cap);
            const bool canRight = (j < C), canDown = (i < R);
            const bool faceAbove = (i >= 1 && j < C);            // face (i-1, j): exact check
            const int clueAbove = faceAbove ? clue[i - 1][j] : -1;
            const int clueBelow = (i < R && j < C) ? clue[i][j] : -1;          // face (i, j): top=r, left=d
            const int clueBelowLeft = (i < R && j >= 1) ? clue[i][j - 1] : -1; // face (i, j-1): right=d
            for (u64 s0 : cur.slot) {
                if (!s0) continue;
                const u64 s = s0 & keymask;
                const u64 cnt = s0 >> KB;
                for (int k = 0; k < W; k++) lab[k] = get3(s, 3 * k);
                const int left = get3(s, LEFT_SH);
                const bool closed = (s >> CLOSED_SH) & 1ULL;
                const int up = lab[j];
                const int topbit = (j < C) ? (int)((s >> (TOP_SH + j)) & 1ULL) : 0;
                const int rightOld = (j + 1 < W) ? (lab[j + 1] != 0) : 0;  // V(i-1, j+1)
                // partial info for face (i, j-1): top bit and left (= plug j-1, already of row i)
                const int blTop = (j >= 1) ? (int)((s >> (TOP_SH + j - 1)) & 1ULL) : 0;
                const int blLeft = (j >= 1) ? (lab[j - 1] != 0) : 0;
                for (int rd = 0; rd < 4; rd++) {
                    const int r = rd & 1, d = (rd >> 1) & 1;
                    if (r && !canRight) continue;
                    if (d && !canDown) continue;
                    if (closed && (r || d)) continue;
                    const int deg = (up != 0) + (left != 0) + r + d;
                    if (deg != 0 && deg != 2) continue;
                    if (clueAbove >= 0) {
                        int c = topbit + (up != 0) + rightOld + r;
                        if (c != clueAbove) continue;
                    }
                    if (clueBelow >= 0) {   // top + left known, right + bottom pending
                        int c = r + d;
                        if (c > clueBelow || c + 2 < clueBelow) continue;
                    }
                    if (clueBelowLeft >= 0) {  // top + left + right known, bottom pending
                        int c = blTop + blLeft + d;
                        if (c > clueBelowLeft || c + 1 < clueBelowLeft) continue;
                    }
                    int nl[16];
                    for (int k = 0; k < W; k++) nl[k] = lab[k];
                    int nleft = 0;
                    bool nclosed = closed;
                    if (up && left) {
                        if (up == left) {
                            bool other = false;
                            for (int k = 0; k < W; k++) if (k != j && lab[k]) { other = true; break; }
                            if (other) continue;
                            nclosed = true;
                            nl[j] = 0;
                        } else {
                            const int a = left, b = up;
                            nl[j] = 0;
                            for (int k = 0; k < W; k++) if (nl[k] == b) nl[k] = a;
                        }
                    } else if (up || left) {
                        const int L = up ? up : left;
                        nl[j] = d ? L : 0;
                        nleft = r ? L : 0;
                    } else {
                        if (r && d) { nl[j] = 7; nleft = 7; }
                        else { nl[j] = 0; nleft = 0; }
                    }
                    int mp[8] = {0, 0, 0, 0, 0, 0, 0, 0};
                    int nxtl = 1;
                    u64 ns = 0;
                    for (int k = 0; k < W; k++) {
                        int x = nl[k];
                        if (x) { if (!mp[x]) mp[x] = nxtl++; x = mp[x]; }
                        ns |= (u64)x << (3 * k);
                    }
                    {
                        int x = nleft;
                        if (x) { if (!mp[x]) mp[x] = nxtl++; x = mp[x]; }
                        ns |= (u64)x << LEFT_SH;
                    }
                    if (nxtl > 8) continue;
                    u64 tops = (s >> TOP_SH) & ((1ULL << C) - 1);
                    if (j < C) {
                        tops &= ~(1ULL << j);
                        if (clueBelow >= 0 && r) tops |= (1ULL << j);
                    }
                    ns |= tops << TOP_SH;
                    if (nclosed) ns |= 1ULL << CLOSED_SH;
                    nxt.add(ns, cnt);
                }
            }
            std::swap(cur, nxt);
            if (cur.n > g_peak_states) g_peak_states = cur.n;
            if (cur.n == 0) return 0;
        }
    }
    u64 total = 0;
    for (u64 s0 : cur.slot)
        if (s0 && (((s0 & keymask) >> CLOSED_SH) & 1ULL)) {
            total += s0 >> KB;
            if (total > cap) total = cap;
        }
    return total;
}

}  // namespace loopcount
