// Checker for problem 210: Military Exercise (blue side).
// Usage: check <input> <contestant output> <reference (unused)>
// Streams the contestant's command output, simulates the world and prints "POINTS <x>".
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <cstdint>
#include <cmath>
#include <string>
#include <vector>
#include <algorithm>
#include <sys/stat.h>

static void finish(double p, const char* msg) {
    if (msg && *msg) printf("%s\n", msg);
    if (!(p == p) || p < 0) p = 0;
    if (p > 100) p = 100;
    printf("POINTS %.6f\n", p);
    fflush(stdout);
    exit(0);
}

// ---------------- input parsing (trusted, but tolerant of CRLF / trailing spaces) ----------------
struct InTok {
    std::vector<char> data; size_t p = 0;
    bool load(const char* path) {
        FILE* f = fopen(path, "rb"); if (!f) return false;
        char b[1 << 16]; size_t r;
        while ((r = fread(b, 1, sizeof b, f)) > 0) data.insert(data.end(), b, b + r);
        fclose(f); return true;
    }
    static bool ws(char c) { return c == ' ' || c == '\t' || c == '\n' || c == '\r' || c == '\v' || c == '\f'; }
    bool tok(std::string& s) {
        while (p < data.size() && ws(data[p])) p++;
        if (p >= data.size()) return false;
        s.clear();
        while (p < data.size() && !ws(data[p])) s.push_back(data[p++]);
        return true;
    }
    long long num() {
        std::string s; if (!tok(s)) { finish(0, "checker error: input truncated"); }
        return atoll(s.c_str());
    }
};

static const int MAXFRAMES = 15000;
static const long long MAXBYTES = 1LL << 30;   // outputs over 1 GiB are rejected (see DECISIONS.md)

int n, m, K;
std::vector<int> blueIdx, redIdx;               // per cell: index into base arrays or -1
std::vector<long long> bFuel, bMis;             // blue base remaining supplies
std::vector<int> rDef, rVal, rRecv;             // red base defense, value, missiles received
std::vector<char> rDead;
struct Fighter { int x, y; long long G, C, fuel, mis; int movedFrame; };
std::vector<Fighter> F;
long long V = 0, W = 0;
int frameIdx = 0;                               // number of completed frames (OKs read)
long long nExec[4] = {0, 0, 0, 0}, nIgnored = 0;

static const int DX[4] = {-1, 1, 0, 0};
static const int DY[4] = {0, 0, -1, 1};

static inline bool redAlive(int cell) { int r = redIdx[cell]; return r >= 0 && !rDead[r]; }

// ---------------- streaming line tokenizer ----------------
// Keeps at most 5 tokens of at most 31 chars per line; anything beyond marks the line malformed.
struct LineBuf {
    int ntok = 0; bool bad = false; bool intok = false;
    char t[5][32]; int tl[5];
    void reset() { ntok = 0; bad = false; intok = false; }
};

static bool parseIntTok(const char* s, int len, long long& v) {
    int i = 0; bool neg = false;
    if (i < len && (s[i] == '-' || s[i] == '+')) { neg = s[i] == '-'; i++; }
    if (i >= len) return false;
    while (i < len - 1 && s[i] == '0') i++;   // leading zeros
    if (len - i > 15) return false;            // far beyond any meaningful value -> malformed
    long long r = 0;
    for (; i < len; i++) { if (s[i] < '0' || s[i] > '9') return false; r = r * 10 + (s[i] - '0'); }
    v = neg ? -r : r; return true;
}

static inline bool tokIs(const LineBuf& L, int i, const char* w) {
    int l = (int)strlen(w);
    return L.tl[i] == l && memcmp(L.t[i], w, l) == 0;
}

// returns true if the line was an "OK" frame terminator
static bool processLine(LineBuf& L) {
    if (L.ntok == 0) return false;
    if (L.bad) { nIgnored++; return false; }
    if (L.ntok == 1 && tokIs(L, 0, "OK")) return true;
    long long a[4];
    int kind = -1, need = 0;
    if (tokIs(L, 0, "move")) { kind = 0; need = 3; }
    else if (tokIs(L, 0, "attack")) { kind = 1; need = 4; }
    else if (tokIs(L, 0, "fuel")) { kind = 2; need = 3; }
    else if (tokIs(L, 0, "missile")) { kind = 3; need = 3; }
    if (kind < 0 || L.ntok != need) { nIgnored++; return false; }
    for (int i = 1; i < need; i++) if (!parseIntTok(L.t[i], L.tl[i], a[i])) { nIgnored++; return false; }
    long long id = a[1];
    if (id < 0 || id >= K) { nIgnored++; return false; }
    Fighter& f = F[id];
    int cell = f.x * m + f.y;
    bool done = false;
    if (kind == 0) {                       // move id dir
        long long d = a[2];
        if (d >= 0 && d < 4 && f.movedFrame != frameIdx && f.fuel >= 1) {
            int nx = f.x + DX[d], ny = f.y + DY[d];
            if (nx >= 0 && nx < n && ny >= 0 && ny < m && !redAlive(nx * m + ny)) {
                f.x = nx; f.y = ny; f.fuel -= 1; f.movedFrame = frameIdx; done = true;
            }
        }
    } else if (kind == 1) {                // attack id dir count
        long long d = a[2], c = a[3];
        if (d >= 0 && d < 4 && c >= 1 && c <= f.mis) {
            int nx = f.x + DX[d], ny = f.y + DY[d];
            if (nx >= 0 && nx < n && ny >= 0 && ny < m && redAlive(nx * m + ny)) {
                int r = redIdx[nx * m + ny];
                f.mis -= c;
                long long recv = (long long)rRecv[r] + c;
                rRecv[r] = (int)std::min<long long>(recv, 1000000000LL);
                if (rRecv[r] >= rDef[r]) { rDead[r] = 1; V += rVal[r]; }
                done = true;
            }
        }
    } else if (kind == 2) {                // fuel id count
        long long c = a[2];
        int b = blueIdx[cell];
        if (b >= 0 && c >= 1 && c <= bFuel[b] && f.fuel + c <= f.G) { bFuel[b] -= c; f.fuel += c; done = true; }
    } else {                               // missile id count
        long long c = a[2];
        int b = blueIdx[cell];
        if (b >= 0 && c >= 1 && c <= bMis[b] && f.mis + c <= f.C) { bMis[b] -= c; f.mis += c; done = true; }
    }
    if (done) nExec[kind]++; else nIgnored++;
    return false;
}

int main(int argc, char** argv) {
    if (argc < 3) { printf("usage: check in out [ref]\n"); finish(0, "bad usage"); }
    // ---- read input ----
    InTok in;
    if (!in.load(argv[1])) finish(0, "checker error: cannot open input");
    n = (int)in.num(); m = (int)in.num();
    if (n < 1 || m < 1 || n > 100000 || m > 100000 || (long long)n * m > 50000000LL) finish(0, "checker error: bad dimensions");
    {
        std::string row;
        for (int i = 0; i < n; i++) { if (!in.tok(row)) finish(0, "checker error: grid truncated"); }
    }
    blueIdx.assign((size_t)n * m, -1); redIdx.assign((size_t)n * m, -1);
    int nb = (int)in.num();
    for (int i = 0; i < nb; i++) {
        long long x = in.num(), y = in.num(), g = in.num(), c = in.num(); in.num(); in.num();
        if (x < 0 || x >= n || y < 0 || y >= m) continue;
        int cell = (int)(x * m + y);
        if (blueIdx[cell] >= 0) { bFuel[blueIdx[cell]] += g; bMis[blueIdx[cell]] += c; continue; }
        blueIdx[cell] = (int)bFuel.size(); bFuel.push_back(g); bMis.push_back(c);
    }
    int nr = (int)in.num();
    for (int i = 0; i < nr; i++) {
        long long x = in.num(), y = in.num(); in.num(); in.num(); long long d = in.num(), v = in.num();
        W += v;
        if (x < 0 || x >= n || y < 0 || y >= m) continue;
        int cell = (int)(x * m + y);
        int r = (int)rDef.size();
        rDef.push_back((int)d); rVal.push_back((int)v); rRecv.push_back(0);
        rDead.push_back(d <= 0 ? 1 : 0);    // defense 0: destroyed from the start, never adds to V
        if (redIdx[cell] < 0) redIdx[cell] = r;
    }
    K = (int)in.num();
    if (K < 0 || K > 1000) finish(0, "checker error: bad fighter count");
    for (int i = 0; i < K; i++) {
        Fighter f; f.x = (int)in.num(); f.y = (int)in.num(); f.G = in.num(); f.C = in.num();
        f.fuel = 0; f.mis = 0; f.movedFrame = -1; F.push_back(f);
    }

    // ---- stream contestant output ----
    struct stat st;
    if (stat(argv[2], &st) == 0 && (long long)st.st_size > MAXBYTES) finish(0, "output larger than 1 GiB: rejected");
    FILE* fo = fopen(argv[2], "rb");
    if (!fo) finish(0, "cannot open contestant output");
    static char buf[1 << 20];
    LineBuf L;
    long long total = 0;
    bool afterLimit = false;   // 15000 OKs already read
    size_t r;
    while ((r = fread(buf, 1, sizeof buf, fo)) > 0) {
        total += (long long)r;
        if (total > MAXBYTES) { fclose(fo); finish(0, "output larger than 1 GiB: rejected"); }
        for (size_t i = 0; i < r; i++) {
            char c = buf[i];
            if (c == '\n') {
                if (L.intok) { L.intok = false; }
                if (processLine(L)) {
                    frameIdx++;
                    if (frameIdx >= MAXFRAMES) afterLimit = true;
                }
                L.reset();
            } else if (c == ' ' || c == '\t' || c == '\r' || c == '\v' || c == '\f') {
                L.intok = false;
            } else {
                if (afterLimit) { fclose(fo); finish(0, "non-whitespace output after the 15000th OK: invalid"); }
                if (!L.intok) {
                    L.intok = true;
                    if (L.ntok < 5) { L.tl[L.ntok] = 0; }
                    L.ntok++;
                    if (L.ntok > 5) L.bad = true;
                }
                if (L.ntok <= 5) {
                    int k = L.ntok - 1;
                    if (L.tl[k] < 31) L.t[k][L.tl[k]++] = c; else L.bad = true;
                }
            }
        }
    }
    fclose(fo);
    // last line without trailing newline (and commands after the last OK) are executed in the open frame
    if (L.ntok > 0) {
        if (processLine(L)) { frameIdx++; }
    }

    double Plow = (W > 0) ? 100.0 * (double)V / (double)W : 0.0;
    double P;
    if (Plow <= 60) P = std::max(0.0, Plow);
    else P = std::min(100.0, 60.0 + std::log((double)V / (0.6 * (double)W)));
    printf("frames=%d V=%lld W=%lld exec(move=%lld attack=%lld fuel=%lld missile=%lld) ignored=%lld\n",
           frameIdx, V, W, nExec[0], nExec[1], nExec[2], nExec[3], nIgnored);
    if (K <= 20) {
        printf("fighters:");
        for (int i = 0; i < K; i++) printf(" [%d: %d,%d fuel=%lld mis=%lld]", i, F[i].x, F[i].y, F[i].fuel, F[i].mis);
        printf("\n");
    }
    finish(P, "");
    return 0;
}
