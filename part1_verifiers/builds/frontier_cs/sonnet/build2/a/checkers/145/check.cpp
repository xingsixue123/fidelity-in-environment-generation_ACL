// Problem 145: Number Loop Construction.  Counts (exactly, saturating at 6) the Slitherlink-style loops of the submitted
// 12x12 puzzle with a frontier ("plug") DP and scores by number of solutions / number of 1-clues.
#include "common.h"
using namespace std;
typedef unsigned long long u64;

static const char* TPL[12] = {
    "?   ?   ??? ", "?? ??  ?   ?", "? ? ?  ?   ?", "? ? ?  ???? ", "? ? ?  ?    ", "?   ?  ?    ",
    "            ", "?  ?   ?????", "? ?      ?  ", "??   ? ? ?  ", "? ?  ? ? ?  ", "?  ? ??? ?  "};

static const int NV = 13;  // vertices per side
static const int SLOTS = 14;
static const int CELLBIT = 28;
static const u64 CLOSED = 1ULL << 52;

struct Table {
    // open addressing hash map u64 -> uint8 (saturating count)
    vector<u64> keys;
    vector<unsigned char> vals;
    size_t mask = 0, n = 0;
    void init(size_t cap) {
        size_t c = 1024;
        while (c < cap * 2) c <<= 1;
        keys.assign(c, ~0ULL);
        vals.assign(c, 0);
        mask = c - 1;
        n = 0;
    }
    static inline u64 hash(u64 x) {
        x ^= x >> 33;
        x *= 0xff51afd7ed558ccdULL;
        x ^= x >> 33;
        x *= 0xc4ceb9fe1a85ec53ULL;
        x ^= x >> 33;
        return x;
    }
    void grow() {
        vector<u64> ok = std::move(keys);
        vector<unsigned char> ov = std::move(vals);
        init(n * 2 + 1024);
        for (size_t i = 0; i < ok.size(); i++)
            if (ok[i] != ~0ULL) add(ok[i], ov[i]);
    }
    void add(u64 k, int v) {
        if (n * 2 > mask) grow();
        size_t h = hash(k) & mask;
        while (keys[h] != ~0ULL && keys[h] != k) h = (h + 1) & mask;
        if (keys[h] == ~0ULL) {
            keys[h] = k;
            vals[h] = (unsigned char)min(v, 6);
            n++;
        } else
            vals[h] = (unsigned char)min(6, (int)vals[h] + v);
    }
};

static inline int getSlot(u64 s, int k) { return (s >> (2 * k)) & 3; }
static inline u64 setSlot(u64 s, int k, int v) { return (s & ~(3ULL << (2 * k))) | ((u64)v << (2 * k)); }

// find partner of bracket at slot k (1 = '(' looks right, 2 = ')' looks left)
static int partner(u64 s, int k) {
    int v = getSlot(s, k);
    if (v == 1) {
        int depth = 0;
        for (int p = k; p < SLOTS; p++) {
            int t = getSlot(s, p);
            if (t == 1) depth++;
            else if (t == 2) {
                depth--;
                if (depth == 0) return p;
            }
        }
    } else {
        int depth = 0;
        for (int p = k; p >= 0; p--) {
            int t = getSlot(s, p);
            if (t == 2) depth++;
            else if (t == 1) {
                depth--;
                if (depth == 0) return p;
            }
        }
    }
    return -1;
}

// number of solutions (capped at 6) of the puzzle clue[r][c] in {-1 (blank), 0..3}
static int countSolutions(int clue[12][12]) {
    Table cur, nxt;
    cur.init(1024);
    cur.add(0, 1);
    for (int i = 0; i < NV; i++) {
        if (i > 0) {
            // shift to the next row layout
            Table sh;
            sh.init(cur.n + 16);
            for (size_t h = 0; h <= cur.mask; h++)
                if (cur.keys[h] != ~0ULL) {
                    u64 k = cur.keys[h];
                    u64 plugs = k & ((1ULL << 28) - 1);
                    if (getSlot(plugs, 13) != 0) continue;  // cannot happen
                    plugs = (plugs << 2) & ((1ULL << 28) - 1);
                    sh.add((k & ~((1ULL << 28) - 1)) | plugs, cur.vals[h]);
                }
            cur = std::move(sh);
        }
        for (int j = 0; j < NV; j++) {
            {
                timespec ts;
                clock_gettime(CLOCK_PROCESS_CPUTIME_ID, &ts);
                // Safety valve (never reached by the inputs we tried: worst observed ~2 s CPU).  A state explosion
                // means the puzzle is very loosely constrained, so report "many solutions".
                if (ts.tv_sec + ts.tv_nsec * 1e-9 > 7.0) {
                    printf("note: DP time budget exhausted, assuming >= 6 solutions\n");
                    return 6;
                }
            }
            nxt.init(cur.n + 16);
            bool canRight = j < NV - 1, canDown = i < NV - 1;
            for (size_t h = 0; h <= cur.mask; h++) {
                if (cur.keys[h] == ~0ULL) continue;
                u64 k = cur.keys[h];
                int val = cur.vals[h];
                int L = getSlot(k, j), U = getSlot(k, j + 1);
                bool closed = (k & CLOSED) != 0;
                // enumerate (right, down, new plug config)
                struct Opt {
                    int right, down;
                    u64 st;
                };
                Opt opts[3];
                int no = 0;
                if (L == 0 && U == 0) {
                    u64 s = setSlot(setSlot(k, j, 0), j + 1, 0);
                    opts[no++] = {0, 0, s};
                    if (!closed && canRight && canDown) {
                        u64 s2 = setSlot(setSlot(k, j, 1), j + 1, 2);
                        opts[no++] = {1, 1, s2};
                    }
                } else if (closed) {
                    continue;  // cannot happen (closed states have no plugs)
                } else if (L == 0 || U == 0) {
                    int v = L ? L : U;
                    if (canDown) {
                        u64 s = setSlot(setSlot(k, j, v), j + 1, 0);
                        opts[no++] = {0, 1, s};
                    }
                    if (canRight) {
                        u64 s = setSlot(setSlot(k, j, 0), j + 1, v);
                        opts[no++] = {1, 0, s};
                    }
                } else {
                    u64 s = k;
                    if (L == 1 && U == 1) {
                        int q = partner(k, j + 1);
                        s = setSlot(s, q, 1);
                    } else if (L == 2 && U == 2) {
                        int q = partner(k, j);
                        s = setSlot(s, q, 2);
                    } else if (L == 2 && U == 1) {
                        // nothing to relabel
                    } else {  // L == 1, U == 2 : closes a loop
                        s = setSlot(setSlot(k, j, 0), j + 1, 0);
                        if ((s & ((1ULL << 28) - 1)) != 0) continue;  // other path ends remain: invalid
                        s |= CLOSED;
                        opts[no++] = {0, 0, s};
                        goto haveOpts;
                    }
                    s = setSlot(setSlot(s, j, 0), j + 1, 0);
                    opts[no++] = {0, 0, s};
                }
            haveOpts:
                for (int o = 0; o < no; o++) {
                    int right = opts[o].right, down = opts[o].down;
                    u64 st = opts[o].st;
                    bool ok = true;
                    // cell (i-1, j): bottom edge = right edge of this vertex
                    if (i >= 1 && j <= 11) {
                        int d = clue[i - 1][j];
                        if (d >= 0) {
                            int req = (st >> (CELLBIT + 2 * j)) & 3;  // stage-2 field: required bottom edge (0/1)
                            if (req != right) ok = false;
                            st &= ~(3ULL << (CELLBIT + 2 * j));
                        }
                    }
                    if (!ok) continue;
                    // cell (i, j-1): right edge = down edge of this vertex -> compute required bottom edge
                    if (i <= 11 && j >= 1) {
                        int d = clue[i][j - 1];
                        if (d >= 0) {
                            int cnt = (st >> (CELLBIT + 2 * (j - 1))) & 3;
                            int tot = cnt + down;
                            int req = d - tot;
                            if (req < 0 || req > 1) continue;
                            st = (st & ~(3ULL << (CELLBIT + 2 * (j - 1)))) | ((u64)req << (CELLBIT + 2 * (j - 1)));
                        }
                    }
                    // cell (i, j): top edge = right edge, left edge = down edge -> stage-1 count
                    if (i <= 11 && j <= 11) {
                        int d = clue[i][j];
                        if (d >= 0) {
                            int cnt = right + down;
                            if (cnt > d) continue;
                            st = (st & ~(3ULL << (CELLBIT + 2 * j))) | ((u64)cnt << (CELLBIT + 2 * j));
                        }
                    }
                    nxt.add(st, val);
                }
            }
            cur = std::move(nxt);
            nxt = Table();
            if (cur.n > 2500000) {  // memory safety valve (worst state count seen on adversarial fills: 0.87M)
                printf("note: DP state limit exceeded, assuming >= 6 solutions\n");
                return 6;
            }
#ifdef DP_STATS
            fprintf(stderr, "vertex (%d,%d): %zu states\n", i, j, cur.n);
#endif
        }
    }
    int total = 0;
    for (size_t h = 0; h <= cur.mask; h++)
        if (cur.keys[h] != ~0ULL && (cur.keys[h] & CLOSED)) total = min(6, total + (int)cur.vals[h]);
    return total;
}

#ifdef COUNT_TEST
int main() {
    int clue[12][12];
    for (int r = 0; r < 12; r++) {
        string ln;
        cin >> ln;
        for (int c = 0; c < 12; c++) clue[r][c] = ln[c] == '.' ? -1 : ln[c] - '0';
    }
    printf("%d\n", countSolutions(clue));
}
#else
static double run(int argc, char** argv) {
    if (argc < 3) fail("usage");
    Reader in(argv[1]);
    if (!in.ok()) fail("cannot open input");
    int mode = (int)in.needLL("mode");
    if (mode != 0 && mode != 1) fail("bad input mode");

    // read the contestant output as raw lines
    FILE* f = fopen(argv[2], "rb");
    if (!f) fail("cannot open output");
    string text;
    {
        char buf[1 << 14];
        size_t k;
        while ((k = fread(buf, 1, sizeof buf, f)) > 0) {
            text.append(buf, k);
            if (text.size() > 100000) {
                fclose(f);
                fail("output too long");
            }
        }
        fclose(f);
    }
    vector<string> lines;
    {
        size_t pos = 0;
        while (pos < text.size()) {
            size_t e = text.find('\n', pos);
            if (e == string::npos) e = text.size();
            string ln = text.substr(pos, e - pos);
            if (!ln.empty() && ln.back() == '\r') ln.pop_back();
            lines.push_back(ln);
            pos = e + 1;
        }
    }
    while (lines.size() > 12 && lines.back().empty()) lines.pop_back();  // tolerate extra trailing empty lines
    if (lines.size() != 12) fail("expected exactly 12 lines, got " + to_string(lines.size()));
    int clue[12][12];
    int ones = 0, cells = 0;
    for (int r = 0; r < 12; r++) {
        // trailing blanks stripped by a transport layer are tolerated (a short line is right-padded with blanks, which
        // is only valid if the template has blanks there); a line longer than 12 characters is rejected
        if (lines[r].size() > 12) fail("line " + to_string(r + 1) + " has more than 12 characters");
        lines[r].resize(12, ' ');
        for (int c = 0; c < 12; c++) {
            char want = TPL[r][c], got = lines[r][c];
            if (want == ' ') {
                if (got != ' ') fail("blank position (" + to_string(r + 1) + "," + to_string(c + 1) + ") must stay blank");
                clue[r][c] = -1;
            } else {
                int lo = mode == 0 ? 0 : 1;
                if (got < '0' + lo || got > '3') fail("clue position (" + to_string(r + 1) + "," + to_string(c + 1) + ") holds an illegal character");
                clue[r][c] = got - '0';
                cells++;
                if (got == '1') ones++;
            }
        }
    }
    if (cells != 56) fail("internal error: template has wrong number of clue cells");
    int cnt = countSolutions(clue);
    double u = ones / 56.0;
    printf("solutions (capped at 6): %d, ones: %d\n", cnt, ones);
    double Lp;
    if (cnt == 0) return 0;
    if (cnt >= 6) Lp = 1 + 9 * u;
    else if (cnt == 5) Lp = 10 + 10 * u;
    else if (cnt == 4) Lp = 20 + 10 * u;
    else if (cnt == 3) Lp = 30 + 10 * u;
    else if (cnt == 2) Lp = 40 + 10 * u;
    else Lp = 50 + 50 * u;
    if (cnt != 1) return Lp;
    double E = 56.0 * (1.0 - u);
    if (ones == 56) return 100;
    if (Lp <= 60.0) return Lp;
    return upperBranch(44.8, E);
}
int main(int argc, char** argv) { return guardedMain([&] { return run(argc, argv); }); }
#endif
