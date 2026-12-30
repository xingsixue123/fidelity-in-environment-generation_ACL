// Checker for problem 145 (Number Loop construction: 12x12 Slitherlink with a fixed clue template).
// usage: check <input> <contestant output> <reference (unused)>
#include <bits/stdc++.h>
using namespace std;
// ---------- streaming token reader (whitespace separated, bounded) ----------
struct Reader {
    FILE* f;
    unsigned char buf[1 << 16];
    size_t pos = 0, len = 0;
    unsigned long long total = 0;
    bool over = false;  // exceeded byte cap
    unsigned long long cap = 400ull << 20;  // max bytes consumed
    explicit Reader(FILE* ff) : f(ff) {}
    int get() {
        if (pos == len) {
            if (!f) return -1;
            len = fread(buf, 1, sizeof buf, f);
            pos = 0;
            if (len == 0) return -1;
            total += len;
            if (total > cap) { over = true; len = 0; return -1; }
        }
        return buf[pos++];
    }
    int peek() {
        int c = get();
        if (c >= 0) --pos;
        return c;
    }
    static bool isws(int c) { return c == ' ' || c == '\n' || c == '\t' || c == '\r' || c == '\v' || c == '\f'; }
    // reads next token (<= maxlen chars). returns false at EOF / too long / over
    bool token(string& t, size_t maxlen = 64) {
        t.clear();
        int c;
        while ((c = get()) >= 0 && isws(c)) {}
        if (c < 0) return false;
        while (c >= 0 && !isws(c)) {
            if (t.size() >= maxlen) return false;
            t.push_back((char)c);
            c = get();
        }
        return true;
    }
    bool integer(long long& v) {
        string t;
        if (!token(t, 24)) return false;
        size_t i = 0;
        bool neg = false;
        if (t[0] == '+' || t[0] == '-') { neg = t[0] == '-'; i = 1; }
        if (i >= t.size() || t.size() - i > 18) return false;
        long long r = 0;
        for (; i < t.size(); i++) {
            if (t[i] < '0' || t[i] > '9') return false;
            r = r * 10 + (t[i] - '0');
        }
        v = neg ? -r : r;
        return true;
    }
    // true iff only whitespace remains (and the cap was not hit)
    bool cleanEnd() {
        int c;
        while ((c = get()) >= 0 && isws(c)) {}
        return c < 0 && !over;
    }
};

static void finish(double pts, const char* why) {
    if (why && *why) printf("%s\n", why);
    if (pts < 0) pts = 0;
    if (pts > 100) pts = 100;
    printf("POINTS %.6f\n", pts);
    exit(0);
}
static void gradererr(const char* msg) {
    fprintf(stderr, "GRADER ERROR: %s\n", msg);
    printf("GRADER ERROR: %s\n", msg);
    exit(3);
}


// Slitherlink solution counter: plug DP over the (R+1)x(C+1) vertex grid.
// clue[i][j] in {-1 (none),0,1,2,3}. Returns min(#solutions, cap).
struct HT {
    vector<unsigned long long> keys;
    vector<unsigned int> val;
    size_t mask = 0, cnt = 0;
    static constexpr unsigned long long EMPTY = ~0ULL;
    void init(size_t capPow2) { keys.assign(capPow2, EMPTY); val.assign(capPow2, 0); mask = capPow2 - 1; cnt = 0; }
    void clear() { fill(keys.begin(), keys.end(), EMPTY); cnt = 0; }
    static inline size_t hsh(unsigned long long k) { k ^= k >> 33; k *= 0xff51afd7ed558ccdULL; k ^= k >> 33; k *= 0xc4ceb9fe1a85ec53ULL; k ^= k >> 33; return (size_t)k; }
    void grow() {
        vector<unsigned long long> ok; vector<unsigned int> ov; ok.swap(keys); ov.swap(val);
        size_t ncap = (mask + 1) * 2; keys.assign(ncap, EMPTY); val.assign(ncap, 0); mask = ncap - 1; cnt = 0;
        for (size_t i = 0; i < ok.size(); i++) if (ok[i] != EMPTY) add(ok[i], ov[i], 1u << 30);
    }
    void add(unsigned long long k, unsigned int c, unsigned int cap) {
        if ((cnt + 1) * 2 > mask + 1) grow();
        size_t h = hsh(k) & mask;
        while (true) {
            if (keys[h] == EMPTY) { keys[h] = k; val[h] = min(c, cap); cnt++; return; }
            if (keys[h] == k) { val[h] = min(val[h] + c, cap); return; }
            h = (h + 1) & mask;
        }
    }
};

static size_t g_maxStates = 0;
static unsigned long long countLoops(int R, int C, const vector<vector<int>>& clue, unsigned int cap, size_t stateLimit, bool& aborted) {
    aborted = false;
    const int S = C + 2;                  // plug slots
    const int REQ = 2 * S;                // reqB bits start
    const int FIN = REQ + C;              // finished flag bit
    HT cur, nxt;
    cur.init(1 << 10); nxt.init(1 << 10);
    cur.add(0, 1, cap);
    auto getp = [&](unsigned long long st, int k) { return (int)((st >> (2 * k)) & 3); };
    auto setp = [&](unsigned long long st, int k, int v) { st &= ~(3ULL << (2 * k)); st |= (unsigned long long)v << (2 * k); return st; };
    const unsigned long long PLUGMASK = (1ULL << (2 * S)) - 1;
    for (int i = 0; i <= R; i++) {
        if (i >= 1) {
            // shift plugs by one slot at the start of a row
            nxt.clear();
            for (size_t h = 0; h <= cur.mask; h++) if (cur.keys[h] != HT::EMPTY) {
                unsigned long long st = cur.keys[h];
                unsigned long long pl = st & PLUGMASK;
                if (getp(st, C + 1) != 0) continue;
                unsigned long long np = (pl << 2) & PLUGMASK;
                unsigned long long ns = (st & ~PLUGMASK) | np;
                nxt.add(ns, cur.val[h], cap);
            }
            swap(cur, nxt);
        }
        for (int j = 0; j <= C; j++) {
            nxt.clear();
            for (size_t h = 0; h <= cur.mask; h++) {
                if (cur.keys[h] == HT::EMPTY) continue;
                unsigned long long st = cur.keys[h];
                unsigned int cn = cur.val[h];
                int left = getp(st, j), up = getp(st, j + 1);
                bool finished = (st >> FIN) & 1;
                int deg = (left != 0) + (up != 0);
                // enumerate options
                struct Opt { int r, d; unsigned long long ns; };
                Opt opts[2]; int no = 0;
                auto tryOpt = [&](int r, int d, unsigned long long ns) { opts[no++] = {r, d, ns}; };
                if (deg == 0) {
                    tryOpt(0, 0, st);
                    if (!finished && j < C && i < R) {
                        unsigned long long ns = setp(setp(st, j, 1), j + 1, 2);
                        tryOpt(1, 1, ns);
                    }
                } else if (deg == 1) {
                    int x = left ? left : up;
                    if (j < C) tryOpt(1, 0, setp(setp(st, j, 0), j + 1, x));
                    if (i < R) tryOpt(0, 1, setp(setp(st, j, x), j + 1, 0));
                } else {
                    unsigned long long ns = st;
                    bool ok = true;
                    if (left == 1 && up == 1) {
                        int depth = 1, k = j + 2, found = -1;
                        for (; k < S; k++) { int v = getp(st, k); if (v == 1) depth++; else if (v == 2) { depth--; if (depth == 0) { found = k; break; } } }
                        if (found < 0) ok = false; else ns = setp(ns, found, 1);
                        ns = setp(setp(ns, j, 0), j + 1, 0);
                    } else if (left == 2 && up == 2) {
                        int depth = 1, k = j - 1, found = -1;
                        for (; k >= 0; k--) { int v = getp(st, k); if (v == 2) depth++; else if (v == 1) { depth--; if (depth == 0) { found = k; break; } } }
                        if (found < 0) ok = false; else ns = setp(ns, found, 2);
                        ns = setp(setp(ns, j, 0), j + 1, 0);
                    } else if (left == 2 && up == 1) {
                        ns = setp(setp(ns, j, 0), j + 1, 0);
                    } else {  // left == 1, up == 2 : closes the loop
                        ns = setp(setp(ns, j, 0), j + 1, 0);
                        if ((ns & PLUGMASK) != 0 || finished) ok = false;
                        else ns |= 1ULL << FIN;
                    }
                    if (ok) tryOpt(0, 0, ns);
                }
                for (int o = 0; o < no; o++) {
                    int r = opts[o].r, d = opts[o].d;
                    unsigned long long ns = opts[o].ns;
                    // clue of the cell above-right... (1): cell (i-1, j) closes with its bottom edge r
                    if (i >= 1 && j < C && clue[i - 1][j] >= 0) {
                        int need = (st >> (REQ + j)) & 1;
                        if (need != r) continue;
                    }
                    if (j < C) ns &= ~(1ULL << (REQ + j));
                    // (2): cell (i, j-1) -> needed bottom edge
                    if (i < R && j >= 1 && clue[i][j - 1] >= 0) {
                        int T = left != 0;
                        int Lc = getp(st, j - 1) != 0;
                        int s = T + Lc + d;
                        int nb = clue[i][j - 1] - s;
                        if (nb < 0 || nb > 1) continue;
                        if (nb) ns |= 1ULL << (REQ + j - 1); else ns &= ~(1ULL << (REQ + j - 1));
                    }
                    nxt.add(ns, cn, cap);
                }
            }
            swap(cur, nxt);
            if (cur.cnt > g_maxStates) g_maxStates = cur.cnt;
            if (cur.cnt > stateLimit) { aborted = true; return cap; }
        }
    }
    unsigned long long total = 0;
    for (size_t h = 0; h <= cur.mask; h++) if (cur.keys[h] != HT::EMPTY && ((cur.keys[h] >> FIN) & 1)) total += cur.val[h];
    return min<unsigned long long>(total, cap);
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
int main(int argc, char** argv) {
    if (argc < 3) gradererr("usage");
    FILE* fi = fopen(argv[1], "rb");
    if (!fi) gradererr("cannot open input");
    Reader in(fi);
    long long mode;
    if (!in.integer(mode) || (mode != 0 && mode != 1)) gradererr("bad input mode");
    int clueCells = 0;
    for (int i = 0; i < 12; i++) {
        if (strlen(TEMPLATE[i]) != 12) gradererr("template row length");
        for (int j = 0; j < 12; j++) if (TEMPLATE[i][j] == '?') clueCells++;
    }
    if (clueCells != 56) gradererr("template must have 56 clue cells");

    FILE* fo = fopen(argv[2], "rb");
    if (!fo) finish(0, "cannot open output");
    Reader out(fo);
    out.cap = 16ull << 20;  // a legitimate answer is ~170 bytes
    // split into lines
    vector<string> lines;
    {
        string cur;
        int ch;
        bool any = false;
        while ((ch = out.get()) >= 0) {
            any = true;
            if (ch == '\n') { lines.push_back(cur); cur.clear(); any = false; }
            else { if (cur.size() < 100000) cur.push_back((char)ch); }
        }
        if (out.over) finish(0, "invalid: output too large");
        if (any || !cur.empty()) lines.push_back(cur);
    }
    if (lines.size() < 12) finish(0, "invalid: fewer than 12 lines");
    vector<vector<int>> clue(12, vector<int>(12, -1));
    int ones = 0;
    auto okc = [](char c) { return c == ' ' || (c >= '0' && c <= '3'); };
    for (int i = 0; i < 12; i++) {
        string s = lines[i];
        // strip anything that is not a space or a digit 0-3 from both ends
        size_t b = 0, e = s.size();
        while (b < e && !okc(s[b])) b++;
        while (e > b && !okc(s[e - 1])) e--;
        s = s.substr(b, e - b);
        if (s.size() != 12) {
            printf("row %d has %zu characters after stripping\n", i + 1, s.size());
            finish(0, "invalid: a row is not exactly 12 characters");
        }
        for (int j = 0; j < 12; j++) {
            char t = TEMPLATE[i][j], c = s[j];
            if (t == ' ') {
                if (c != ' ') finish(0, "invalid: non-blank character at a blank template position");
            } else {
                if (c < '0' || c > '3') finish(0, "invalid: clue cell is not a digit 0-3");
                if (mode == 1 && c == '0') finish(0, "invalid: digit 0 is not allowed in this mode");
                clue[i][j] = c - '0';
                if (c == '1') ones++;
            }
        }
    }
    for (size_t i = 12; i < lines.size(); i++) {
        string s = lines[i];
        if (!s.empty() && s.back() == '\r') s.pop_back();
        if (!s.empty()) finish(0, "invalid: extra non-empty line after the 12 rows");
    }
    bool aborted = false;
    unsigned long long c = countLoops(12, 12, clue, 6, 1800000, aborted);
    if (aborted) { printf("state limit exceeded while counting (treated as >= 6 solutions)\n"); c = 6; }
    double u = (double)ones / 56.0;
    double P;
    if (c == 0) P = 0;
    else if (c >= 6) P = 1 + 9 * u;
    else if (c == 5) P = 10 + 10 * u;
    else if (c == 4) P = 20 + 10 * u;
    else if (c == 3) P = 30 + 10 * u;
    else if (c == 2) P = 40 + 10 * u;
    else {
        double L = 50 + 50 * u;
        double E = 56.0 * (1 - u);
        if (ones == 56) P = 100;  // E == 0
        else if (L <= 60) P = L;
        else P = min(100.0, 60.0 + log(44.8 / E));
    }
    printf("solutions(capped)=%llu ones=%d u=%.4f (max dp states %zu)\n", c, ones, u, g_maxStates);
    finish(P, "");
}
