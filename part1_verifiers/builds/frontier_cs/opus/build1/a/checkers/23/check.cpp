// Checker for problem 23 (A=B substring program).
// usage: check <input> <output> <ref>
//
// The input holds Tid. From Tid we deterministically generate a fixed list of input
// strings "sSt" (see gen_cases), run the submitted A=B program on each one with an
// indexed interpreter, and score every string separately:
//   C = max(2L^2, 50), limit 2C executions, x = E executions,
//   P = 60*max(0,(2C-E)/C) if that is <= 60, else min(100, 60+ln(C/E)).
// The program must be correct (and within limits) on every string; otherwise 0.
#include "ckcommon.h"
#include <algorithm>
#include <cstdint>
using namespace ck;

// ------------------------------------------------------------------ generator
struct Rng {
    uint64_t s;
    explicit Rng(uint64_t seed) : s(seed) {}
    uint64_t next() {
        uint64_t z = (s += 0x9E3779B97F4A7C15ULL);
        z = (z ^ (z >> 30)) * 0xBF58476D1CE4E5B9ULL;
        z = (z ^ (z >> 27)) * 0x94D049BB133111EBULL;
        return z ^ (z >> 31);
    }
    int range(int lo, int hi) { if (hi <= lo) return lo; return lo + (int)(next() % (uint64_t)(hi - lo + 1)); }  // inclusive
};

static std::string randStr(Rng& r, int len, const std::string& alpha) {
    std::string s(len, 'a');
    for (auto& ch : s) ch = alpha[r.next() % alpha.size()];
    return s;
}
static std::string pickAlpha(Rng& r, int k) {  // k distinct letters of {a,b,c}, random order
    std::string a = "abc";
    for (int i = 2; i > 0; i--) std::swap(a[i], a[r.next() % (i + 1)]);
    return a.substr(0, k);
}
static std::string rep(const std::string& x, int k) { std::string s; for (int i = 0; i < k; i++) s += x; return s; }
static char otherThan(Rng& r, char c) { std::string a = "abc"; a.erase(a.find(c), 1); return a[r.next() % 2]; }

// Returns list of (s, t) pairs. Every string has 3 <= |s|+1+|t| <= 1000.
static std::vector<std::pair<std::string, std::string>> gen_cases(uint64_t tid) {
    Rng r(tid * 0x100000001B3ULL + 0x23AB23AB23ULL);
    std::vector<std::pair<std::string, std::string>> v;
    auto sub = [&](const std::string& s, int len) { len = std::max(1, std::min(len, (int)s.size())); int p = r.range(0, (int)s.size() - len); return s.substr(p, len); };
    // 1-2: minimal strings (L = 3)
    { char x = "abc"[r.next() % 3]; v.push_back({std::string(1, x), std::string(1, x)}); }
    { char x = "abc"[r.next() % 3]; v.push_back({std::string(1, x), std::string(1, otherThan(r, x))}); }
    // 3: |t| > |s|, t contains s
    { std::string s = randStr(r, r.range(1, 3), "abc"); std::string t = randStr(r, r.range(0, 2), "abc") + s + randStr(r, r.range(1, 2), "abc"); v.push_back({s, t}); }
    // 4-5: |s| = |t| equal / differing in one char
    { std::string s = randStr(r, r.range(10, 30), "abc"); v.push_back({s, s}); }
    { std::string s = randStr(r, r.range(10, 30), "abc"); std::string t = s; int p = r.range(0, (int)t.size() - 1); t[p] = otherThan(r, t[p]); v.push_back({s, t}); }
    // 6-7: prefix / suffix
    { std::string s = randStr(r, r.range(50, 150), pickAlpha(r, r.range(2, 3))); v.push_back({s, s.substr(0, r.range(5, 30))}); }
    { std::string s = randStr(r, r.range(50, 150), pickAlpha(r, r.range(2, 3))); int k = r.range(5, 30); v.push_back({s, s.substr(s.size() - k)}); }
    // 8: unary text, pattern ends with a letter absent from the text
    { std::string a = pickAlpha(r, 2); v.push_back({std::string(r.range(40, 80), a[0]), std::string(r.range(3, 10), a[0]) + a[1]}); }
    // 9-10: periodic near miss (negative) and periodic hit (positive)
    { std::string a = pickAlpha(r, 2); int rr = r.range(2, 4); std::string s = rep(std::string(rr, a[0]) + a[1], r.range(15, 30)); v.push_back({s, std::string(rr + 1, a[0])}); }
    { std::string a = pickAlpha(r, 2); int rr = r.range(2, 4); std::string s = rep(std::string(rr, a[0]) + a[1], r.range(15, 30)); v.push_back({s, std::string(rr, a[0]) + a[1] + std::string(rr, a[0])}); }
    // 11-12: single-character pattern present / absent
    { std::string s = randStr(r, r.range(200, 300), "abc"); v.push_back({s, std::string(1, s[r.range(0, (int)s.size() - 1)])}); }
    { std::string a = pickAlpha(r, 3); v.push_back({randStr(r, r.range(200, 300), a.substr(0, 2)), std::string(1, a[2])}); }
    // 13-16: random medium, half planted
    for (int i = 0; i < 4; i++) {
        int L = r.range(20, 300); int k = r.range(1, 3); std::string al = pickAlpha(r, k);
        int ls = r.range(L / 3, L - 2); int lt = L - 1 - ls;
        std::string s = randStr(r, ls, al), t;
        if (lt <= ls && (r.next() & 1)) t = sub(s, lt); else t = randStr(r, lt, al);
        v.push_back({s, t});
    }
    // 17: |t| about |s|/2, planted
    { std::string s = randStr(r, r.range(150, 250), pickAlpha(r, 2)); v.push_back({s, sub(s, (int)s.size() / 2)}); }
    // 18: planted then last char mutated (near miss)
    { std::string s = randStr(r, r.range(200, 400), pickAlpha(r, 2)); std::string t = sub(s, r.range(10, 60)); t.back() = otherThan(r, t.back()); v.push_back({s, t}); }
    // 19: long text, planted pattern (L ~ 1000)
    { int L = r.range(950, 1000); int ls = r.range(700, 900); std::string s = randStr(r, ls, "abc"); v.push_back({s, sub(s, L - 1 - ls)}); }
    // 20: long, |s| ~ |t|, two letters, mutated in the middle (L ~ 1000)
    { int L = r.range(950, 1000); int ls = L / 2 + r.range(0, 20); int lt = L - 1 - ls; std::string s = randStr(r, ls, pickAlpha(r, 2)); std::string t = sub(s, lt); int p = (int)t.size() / 2; t[p] = otherThan(r, t[p]); v.push_back({s, t}); }
    // 21: long unary-ish text "x...xy" with pattern "x..xy" (hit only at the end) or "x..xz" (miss)
    { std::string a = pickAlpha(r, 3); int ls = r.range(600, 700); std::string s = std::string(ls - 1, a[0]) + a[1]; int lt = r.range(100, 250); std::string t = std::string(lt - 1, a[0]) + ((r.next() & 1) ? a[1] : a[2]); v.push_back({s, t}); }
    // 22: medium-large random, planted
    { int ls = r.range(400, 500); std::string s = randStr(r, ls, "abc"); v.push_back({s, sub(s, r.range(20, 100))}); }
    // 23: |t| > |s| in the unary world (L ~ 800)
    { std::string a = pickAlpha(r, 1); int k = r.range(380, 400); v.push_back({std::string(k, a[0]), std::string(k + 1, a[0])}); }
    // 24: long pattern equal to the whole text except one char at the end
    { int ls = r.range(300, 400); std::string s = randStr(r, ls, pickAlpha(r, 2)); std::string t = s; t.back() = otherThan(r, t.back()); v.push_back({s, t}); }
    return v;
}

// ------------------------------------------------------------------ program
struct Instr { std::string lhs, rhs; bool ret; };

static int charIndex(char c) {
    if (c >= 'a' && c <= 'z') return c - 'a';
    if (c >= 'A' && c <= 'Z') return 26 + (c - 'A');
    if (c >= '0' && c <= '9') return 52 + (c - '0');
    return -1;
}
static const int NCH = 62;
static const int OFF2 = NCH, OFF3 = NCH + NCH * NCH, NCODES = NCH + NCH * NCH + NCH * NCH * NCH;
static inline int code1(int a) { return a; }
static inline int code2(int a, int b) { return OFF2 + a * NCH + b; }
static inline int code3(int a, int b, int c) { return OFF3 + (a * NCH + b) * NCH + c; }
static int codeOf(const std::string& s) {
    if (s.size() == 1) return code1(charIndex(s[0]));
    if (s.size() == 2) return code2(charIndex(s[0]), charIndex(s[1]));
    return code3(charIndex(s[0]), charIndex(s[1]), charIndex(s[2]));
}

// ------------------------------------------------------------------ interpreter
// The string is kept as an ordered array of blocks. Each block counts, for every
// pattern of interest, the occurrences starting inside it; per pattern a bitmask over
// block order says which blocks contain one. Global counts drive the "first applicable
// instruction" query through a bitset over instruction indices.
static const int CAP = 128;           // max chars per block
static const int MAXB = 512;          // max blocks (string length <= 4020 -> far fewer)
static const int MW = MAXB / 64;      // mask words

struct Block { int len; uint8_t c[CAP + 8]; uint16_t* cnt; };

struct Interp {
    int P = 0;                         // patterns of interest
    std::vector<int> patOfCode;        // code -> pattern id or -1
    std::vector<int> patLen, patCode, patInstr;
    std::vector<uint64_t> mask;        // P * MW
    std::vector<int> gcnt;
    std::vector<int> present, presentPos;  // patterns with gcnt > 0 (others have all-zero masks)
    std::vector<uint64_t> active;      // instruction bitset
    int emptyInstr = -1;               // first instruction with empty lhs (always applicable)
    std::vector<Instr> prog;
    std::vector<int> progRhsLen; std::vector<std::array<uint8_t, 3>> progRhs;
    std::vector<Block*> blocks;        // ordered
    std::vector<Block*> pool;
    std::vector<uint16_t> cntStore;
    long long totalLen = 0;

    void setup(const std::vector<Instr>& pr) {
        prog = pr;
        patOfCode.assign(NCODES, -1);
        int n = prog.size();
        active.assign((n + 63) / 64 + 1, 0);
        for (int i = 0; i < n; i++) {
            if (emptyInstr >= 0) break;  // later instructions can never run
            const std::string& l = prog[i].lhs;
            if (l.empty()) { emptyInstr = i; break; }
            int cd = codeOf(l);
            if (patOfCode[cd] >= 0) continue;  // shadowed duplicate
            patOfCode[cd] = P++;
            patLen.push_back(l.size()); patCode.push_back(cd); patInstr.push_back(i);
        }
        progRhsLen.resize(n); progRhs.resize(n);
        for (int i = 0; i < n; i++) {
            progRhsLen[i] = prog[i].rhs.size();
            for (int j = 0; j < progRhsLen[i]; j++) progRhs[i][j] = (uint8_t)charIndex(prog[i].rhs[j]);
        }
        mask.assign((size_t)std::max(P, 1) * MW, 0);
        gcnt.assign(std::max(P, 1), 0);
        presentPos.assign(std::max(P, 1), -1); present.clear();
        cntStore.assign((size_t)MAXB * std::max(P, 1), 0);
        pool.clear();
        static Block storage[MAXB];
        for (int i = MAXB - 1; i >= 0; i--) { storage[i].cnt = &cntStore[(size_t)i * std::max(P, 1)]; pool.push_back(&storage[i]); }
    }
    // --- mask helpers (bit index = block order index)
    inline void setBit(int pid, int bi) { mask[(size_t)pid * MW + (bi >> 6)] |= 1ULL << (bi & 63); }
    inline void clrBit(int pid, int bi) { mask[(size_t)pid * MW + (bi >> 6)] &= ~(1ULL << (bi & 63)); }
    int usedWords() const { return std::min(MW, (int)(blocks.size() + 1) / 64 + 1); }
    void insertBitAll(int at) {  // shift bits >= at up by one (new zero bit at 'at')
        int UW = usedWords();
        for (int p : present) {
            uint64_t* m = &mask[(size_t)p * MW];
            for (int w = UW - 1; w >= 0; w--) {
                int lo = w * 64;
                if (lo + 63 < at) break;
                uint64_t carry = (w > 0 && at < lo) ? (m[w - 1] >> 63) : 0;  // bit lo-1 moves up only if >= at
                if (at <= lo) m[w] = (m[w] << 1) | carry;
                else {
                    int b = at - lo; uint64_t lowMask = (1ULL << b) - 1;
                    m[w] = (m[w] & lowMask) | ((m[w] & ~lowMask) << 1);
                }
            }
        }
    }
    void removeBitAll(int at) {  // remove bit 'at', shift higher bits down
        int UW = std::min(MW, usedWords() + 1);
        for (int p : present) {
            uint64_t* m = &mask[(size_t)p * MW];
            for (int w = 0; w < UW; w++) {
                int lo = w * 64;
                if (lo + 63 < at) continue;
                uint64_t nextLow = (w + 1 < UW) ? (m[w + 1] & 1ULL) : 0;
                if (at <= lo) m[w] = (m[w] >> 1) | (nextLow << 63);
                else {
                    int b = at - lo; uint64_t lowMask = (1ULL << b) - 1;
                    m[w] = (m[w] & lowMask) | ((m[w] >> 1) & ~lowMask) | (nextLow << 63);
                }
            }
        }
    }
    inline void incP(int bi, int pid) {
        Block* b = blocks[bi];
        if (b->cnt[pid]++ == 0) setBit(pid, bi);
        if (gcnt[pid]++ == 0) {
            int ins = patInstr[pid]; active[ins >> 6] |= 1ULL << (ins & 63);
            presentPos[pid] = present.size(); present.push_back(pid);
        }
    }
    inline void decP(int bi, int pid) {
        Block* b = blocks[bi];
        if (--b->cnt[pid] == 0) clrBit(pid, bi);
        if (--gcnt[pid] == 0) {
            int ins = patInstr[pid]; active[ins >> 6] &= ~(1ULL << (ins & 63));
            int pos = presentPos[pid], last = present.back();
            present[pos] = last; presentPos[last] = pos; present.pop_back(); presentPos[pid] = -1;
        }
    }
    // chars at (bi,o), (bi,o)+1, +2 ; -1 if beyond end
    inline void chars3(int bi, int o, int out[3]) {
        int nb = blocks.size();
        for (int t = 0; t < 3; t++) {
            while (bi < nb && o >= blocks[bi]->len) { o -= blocks[bi]->len; bi++; }
            out[t] = (bi < nb) ? blocks[bi]->c[o] : -1;
            o++;
        }
    }
    template <bool ADD>
    inline void touch(int bi, int o) {  // add/remove all n-grams starting at (bi,o)
        int ch[3]; chars3(bi, o, ch);
        if (ch[0] < 0) return;
        int p = patOfCode[code1(ch[0])];
        if (p >= 0) { if (ADD) incP(bi, p); else decP(bi, p); }
        if (ch[1] < 0) return;
        p = patOfCode[code2(ch[0], ch[1])];
        if (p >= 0) { if (ADD) incP(bi, p); else decP(bi, p); }
        if (ch[2] < 0) return;
        p = patOfCode[code3(ch[0], ch[1], ch[2])];
        if (p >= 0) { if (ADD) incP(bi, p); else decP(bi, p); }
    }
    Block* newBlock() { Block* b = pool.back(); pool.pop_back(); b->len = 0; return b; }
    void freeBlock(Block* b) { pool.push_back(b); }

    void load(const std::string& s) {
        for (Block* b : blocks) { std::fill(b->cnt, b->cnt + std::max(P, 1), 0); freeBlock(b); }
        blocks.clear();
        std::fill(mask.begin(), mask.end(), 0);
        std::fill(gcnt.begin(), gcnt.end(), 0);
        std::fill(active.begin(), active.end(), 0);
        std::fill(presentPos.begin(), presentPos.end(), -1); present.clear();
        totalLen = s.size();
        for (size_t i = 0; i < s.size(); i += CAP / 2) {
            Block* b = newBlock();
            size_t e = std::min(s.size(), i + CAP / 2);
            for (size_t j = i; j < e; j++) b->c[b->len++] = (uint8_t)charIndex(s[j]);
            blocks.push_back(b);
        }
        for (int bi = 0; bi < (int)blocks.size(); bi++)
            for (int o = 0; o < blocks[bi]->len; o++) touch<true>(bi, o);
    }
    // split block bi in half (counts consistent before and after)
    void split(int bi) {
        Block* a = blocks[bi];
        Block* b = newBlock();
        int h = a->len / 2;
        // remove n-grams of moved positions from a (they will be re-added to b)
        for (int o = h; o < a->len; o++) touch<false>(bi, o);
        b->len = a->len - h;
        std::memcpy(b->c, a->c + h, b->len);
        a->len = h;
        blocks.insert(blocks.begin() + bi + 1, b);
        insertBitAll(bi + 1);
        // n-grams of the new block positions: chars unchanged, so re-adding is exact
        for (int o = 0; o < b->len; o++) touch<true>(bi + 1, o);
    }
    // merge block bi+1 into bi (requires combined length <= CAP)
    void mergeNext(int bi) {
        Block* a = blocks[bi]; Block* b = blocks[bi + 1];
        for (int p : present) {
            if (b->cnt[p]) {
                if (a->cnt[p] == 0) setBit(p, bi);
                a->cnt[p] += b->cnt[p]; b->cnt[p] = 0;
            }
        }
        std::memcpy(a->c + a->len, b->c, b->len);
        a->len += b->len; b->len = 0;
        blocks.erase(blocks.begin() + bi + 1);
        removeBitAll(bi + 1);
        freeBlock(b);
    }
    void removeEmpty(int bi) {
        Block* b = blocks[bi];
        blocks.erase(blocks.begin() + bi);
        removeBitAll(bi);
        freeBlock(b);
    }
    // leftmost occurrence of pattern pid -> (bi, o)
    bool findLeftmost(int pid, int& rbi, int& ro) {
        const uint64_t* m = &mask[(size_t)pid * MW];
        int bi = -1;
        for (int w = 0; w < MW; w++) if (m[w]) { bi = w * 64 + __builtin_ctzll(m[w]); break; }
        if (bi < 0) return false;
        int len = patLen[pid], cd = patCode[pid];
        Block* b = blocks[bi];
        for (int o = 0; o < b->len; o++) {
            int ch[3];
            if (o + 2 < b->len) { ch[0] = b->c[o]; ch[1] = b->c[o + 1]; ch[2] = b->c[o + 2]; }
            else chars3(bi, o, ch);
            int c;
            if (len == 1) c = code1(ch[0]);
            else if (len == 2) { if (ch[1] < 0) continue; c = code2(ch[0], ch[1]); }
            else { if (ch[1] < 0 || ch[2] < 0) continue; c = code3(ch[0], ch[1], ch[2]); }
            if (c == cd) { rbi = bi; ro = o; return true; }
        }
        return false;  // should not happen
    }
    // replace k chars at (bi,o) by w[0..wl)
    void edit(int bi, int o, int k, const uint8_t* w, int wl) {
        if (blocks.empty()) {  // empty string: only an empty-lhs insertion can happen here
            if (wl == 0) return;
            Block* b = newBlock(); blocks.push_back(b);
            for (int i = 0; i < wl; i++) b->c[b->len++] = w[i];
            for (int i = 0; i < wl; i++) touch<true>(0, i);
            totalLen = wl;
            return;
        }
        if (blocks[bi]->len + 3 > CAP) {
            split(bi);
            if (o >= blocks[bi]->len) { o -= blocks[bi]->len; bi++; }
        }
        // positions before the edit (up to 2)
        int pb[2], po[2], np = 0;
        {
            int cb = bi, co = o;
            for (int t = 0; t < 2; t++) {
                if (co > 0) co--;
                else { if (cb == 0) break; cb--; co = blocks[cb]->len - 1; }
                pb[np] = cb; po[np] = co; np++;
            }
        }
        for (int t = 0; t < np; t++) touch<false>(pb[t], po[t]);
        // remove n-grams of the k replaced positions
        {
            int cb = bi, co = o;
            for (int t = 0; t < k; t++) {
                while (co >= blocks[cb]->len) { co -= blocks[cb]->len; cb++; }
                touch<false>(cb, co);
                co++;
            }
        }
        // delete k chars
        {
            int rem = k, cb = bi, co = o;
            while (rem > 0) {
                Block* b = blocks[cb];
                int take = std::min(rem, b->len - co);
                if (take > 0) {
                    std::memmove(b->c + co, b->c + co + take, b->len - co - take);
                    b->len -= take; rem -= take;
                }
                if (rem > 0) { cb++; co = 0; }
            }
        }
        // insert w at (bi, o)
        {
            Block* b = blocks[bi];
            if (wl) {
                std::memmove(b->c + o + wl, b->c + o, b->len - o);
                for (int i = 0; i < wl; i++) b->c[o + i] = w[i];
                b->len += wl;
            }
        }
        totalLen += wl - k;
        // re-add n-grams: positions before, then inserted ones
        for (int t = 0; t < np; t++) touch<true>(pb[t], po[t]);
        for (int i = 0; i < wl; i++) touch<true>(bi, o + i);
        // cleanup empty blocks (bi and possibly the following ones)
        for (int j = std::min((int)blocks.size() - 1, bi + 2); j >= bi; j--)
            if (j >= 0 && j < (int)blocks.size() && blocks[j]->len == 0) removeEmpty(j);
        // merge small blocks around bi
        if (bi < (int)blocks.size() && blocks[bi]->len < CAP / 8) {
            if (bi + 1 < (int)blocks.size() && blocks[bi]->len + blocks[bi + 1]->len <= CAP / 2) mergeNext(bi);
            else if (bi > 0 && blocks[bi - 1]->len + blocks[bi]->len <= CAP / 2) mergeNext(bi - 1);
        }
    }
    int firstApplicable() {
        int lim = emptyInstr >= 0 ? emptyInstr : (int)prog.size();
        for (size_t w = 0; w < active.size(); w++) {
            if (active[w]) {
                int i = (int)(w * 64) + __builtin_ctzll(active[w]);
                return i < lim ? i : (emptyInstr >= 0 ? emptyInstr : -1);
            }
            if ((int)(w * 64 + 64) > lim) break;
        }
        return emptyInstr;
    }
    std::string current() const {
        std::string s;
        static const char* ALPHA = "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789";
        for (Block* b : blocks) for (int i = 0; i < b->len; i++) s.push_back(ALPHA[b->c[i]]);
        return s;
    }
    // returns 0 ok, 1 exec limit, 2 length limit; fills result and steps
    int run(const std::string& input, long long maxSteps, long long maxLen, std::string& result, long long& steps) {
        load(input);
        steps = 0;
        while (true) {
            int ins = firstApplicable();
            if (ins < 0) { result = current(); return 0; }
            if (++steps > maxSteps) return 1;
            int bi = 0, o = 0;
            int k = prog[ins].lhs.size();
            if (k > 0) {
                int pid = patOfCode[codeOf(prog[ins].lhs)];
                if (!findLeftmost(pid, bi, o)) { result = "<internal error>"; return 3; }
            }
            if (prog[ins].ret) { result = prog[ins].rhs; return 0; }
            edit(bi, o, k, progRhs[ins].data(), progRhsLen[ins]);
            if (totalLen > maxLen) return 2;
            if ((int)blocks.size() > MAXB - 16) load(current());  // defensive re-blocking
        }
    }
};

// ------------------------------------------------------------------ main
int main(int argc, char** argv) {
    if (argc < 3) finish(0, "usage: check in out [ref]");
    FILE* fin = fopen(argv[1], "r");
    if (!fin) finish(0, "cannot open input");
    long long tid;
    if (fscanf(fin, "%lld", &tid) != 1) finish(0, "bad input");
    fclose(fin);

    // ---- parse the program
    Reader R(argv[2]);
    std::vector<Instr> prog;
    std::string line;
    bool tl = false;
    long long lineNo = 0;
    while (R.line(line, 4096, &tl)) {
        lineNo++;
        if (tl) reject("line " + std::to_string(lineNo) + " is too long");
        size_t a = 0, b = line.size();
        while (a < b && Reader::isws((unsigned char)line[a])) a++;
        while (b > a && Reader::isws((unsigned char)line[b - 1])) b--;
        if (a == b) continue;  // blank line
        std::string ln = line.substr(a, b - a);
        if (prog.size() >= 1000) reject("more than 1000 instructions");
        size_t eq = ln.find('=');
        if (eq == std::string::npos || ln.find('=', eq + 1) != std::string::npos)
            reject("line " + std::to_string(lineNo) + " must contain exactly one '='");
        Instr in; in.lhs = ln.substr(0, eq); std::string r = ln.substr(eq + 1);
        in.ret = false;
        if (r.compare(0, 8, "(return)") == 0) { in.ret = true; r = r.substr(8); }
        in.rhs = r;
        auto okStr = [](const std::string& s) {
            if (s.size() > 3) return false;
            for (char c : s) if (charIndex(c) < 0) return false;
            return true;
        };
        if (!okStr(in.lhs) || !okStr(in.rhs))
            reject("line " + std::to_string(lineNo) + ": strings must have length <= 3 over [a-zA-Z0-9]");
        prog.push_back(in);
    }

    Interp I;
    I.setup(prog);
    auto cases = gen_cases((uint64_t)tid);
    double sum = 0;
    int idx = 0;
    for (auto& cs : cases) {
        idx++;
        std::string input = cs.first + "S" + cs.second;
        long long L = input.size();
        long long C = std::max(2 * L * L, 50LL);
        long long maxSteps = 2 * C, maxLen = 2 * (2 * L + 10);
        std::string expect = cs.first.find(cs.second) != std::string::npos ? "1" : "0";
        std::string res; long long steps = 0;
        int st = I.run(input, maxSteps, maxLen, res, steps);
        if (st == 1) reject("string " + std::to_string(idx) + " (L=" + std::to_string(L) + "): execution limit exceeded");
        if (st == 2) reject("string " + std::to_string(idx) + " (L=" + std::to_string(L) + "): string length limit exceeded");
        if (st == 3) reject("interpreter internal error");
        if (res != expect) {
            std::string shown = res.size() > 40 ? res.substr(0, 40) + "..." : res;
            reject("string " + std::to_string(idx) + " (L=" + std::to_string(L) + "): wrong output '" + shown + "', expected " + expect);
        }
        double x = (double)steps, P;
        if (steps == 0) P = 100;
        else {
            double Lb = 60.0 * std::max(0.0, (2.0 * C - x) / (double)C);
            P = log_band_min(Lb, (double)C, x);
        }
        printf("case %d: L=%lld expect=%s E=%lld C=%lld points=%.4f\n", idx, L, expect.c_str(), steps, C, P);
        sum += P;
    }
    finish(sum / cases.size());
}
