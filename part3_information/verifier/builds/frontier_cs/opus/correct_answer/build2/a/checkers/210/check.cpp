// Checker / simulator for problem 210 (blue side fighter scheduling).
#include "chk.h"
using namespace chk;

struct Fighter { int x, y; long long G, C, fuel = 0, mis = 0; int movedFrame = -1; };

// Integer token with optional sign; values beyond +-4e18 saturate (so a huge transfer request is simply capped).
static bool parseLL(const char* s, size_t n, long long& v) {
    size_t i = 0; bool neg = false;
    if (i < n && (s[i] == '+' || s[i] == '-')) { neg = s[i] == '-'; i++; }
    if (i >= n) return false;
    const long long CAP = 4000000000000000000LL;
    long long r = 0;
    for (; i < n; i++) {
        if (s[i] < '0' || s[i] > '9') return false;
        if (r < CAP) { r = r * 10 + (s[i] - '0'); if (r > CAP) r = CAP; }
    }
    v = neg ? -r : r; return true;
}

int main(int argc, char** argv) {
    if (argc < 3) finish(0, "usage: check in out [ref]");
    Reader in(argv[1]);
    long long n, m;
    if (!in.readInt(n, 1, 100000) || !in.readInt(m, 1, 100000)) finish(0, "bad input");
    std::vector<std::string> grid(n);
    for (auto& row : grid) { in.token(row, 100000); row.resize(m, '.'); }
    std::vector<int> redAt(n * m, -1), blueAt(n * m, -1);
    long long nb; in.readInt(nb, 0, 100000000);
    std::vector<long long> bFuel(nb), bMis(nb);
    for (long long i = 0; i < nb; i++) {
        long long x, y, g, c, d, v;
        in.readInt(x, 0, n - 1); in.readInt(y, 0, m - 1);
        in.readInt(g, -1e18, 1e18); in.readInt(c, -1e18, 1e18); in.readInt(d, -1e18, 1e18); in.readInt(v, -1e18, 1e18);
        bFuel[i] = std::max(0LL, g); bMis[i] = std::max(0LL, c); blueAt[x * m + y] = (int)i;
    }
    long long nr; in.readInt(nr, 0, 100000000);
    std::vector<long long> rDef(nr), rVal(nr), rRecv(nr, 0);
    std::vector<char> rDead(nr, 0);
    long long W = 0;
    for (long long i = 0; i < nr; i++) {
        long long x, y, g, c, d, v;
        in.readInt(x, 0, n - 1); in.readInt(y, 0, m - 1);
        in.readInt(g, -1e18, 1e18); in.readInt(c, -1e18, 1e18); in.readInt(d, -1e18, 1e18); in.readInt(v, -1e18, 1e18);
        rDef[i] = d; rVal[i] = v; W += v; redAt[x * m + y] = (int)i;
    }
    long long k; in.readInt(k, 0, 1000);
    std::vector<Fighter> F(k);
    for (auto& f : F) {
        long long x, y, G, C;
        in.readInt(x, 0, n - 1); in.readInt(y, 0, m - 1); in.readInt(G, 0, 1e18); in.readInt(C, 0, 1e18);
        f.x = (int)x; f.y = (int)y; f.G = G; f.C = C;
    }
    const int DX[4] = {-1, 1, 0, 0}, DY[4] = {0, 0, -1, 1};   // 0 up, 1 down, 2 left, 3 right
    const int MAXFRAMES = 15000;

    FILE* fo = fopen(argv[2], "rb");
    if (!fo) finish(0, "WRONG: cannot open output");
    std::vector<char> buf(1 << 20);
    size_t blen = 0, bpos = 0; bool beof = false;
    // Reads one line into `line` (at most 512 chars kept; longer lines flagged). Returns false at EOF
    // when nothing was read.
    auto readLine = [&](std::string& line, bool& tooLong) -> bool {
        line.clear(); tooLong = false; bool any = false;
        // skip blank lines and leading whitespace in bulk (blank lines are ignored anyway)
        while (true) {
            if (bpos == blen) {
                if (beof) return false;
                blen = fread(buf.data(), 1, buf.size(), fo); bpos = 0;
                if (blen == 0) { beof = true; return false; }
            }
            const char* b = buf.data();
            while (bpos < blen && (b[bpos] == '\n' || b[bpos] == ' ' || b[bpos] == '\r' || b[bpos] == '\t')) bpos++;
            if (bpos < blen) break;
        }
        while (true) {
            if (bpos == blen) {
                if (beof) return any;
                blen = fread(buf.data(), 1, buf.size(), fo); bpos = 0;
                if (blen == 0) { beof = true; return any; }
            }
            any = true;
            const char* st = buf.data() + bpos;
            const char* nl = (const char*)memchr(st, '\n', blen - bpos);
            size_t take = nl ? (size_t)(nl - st) : blen - bpos;
            if (!tooLong) {
                size_t room = 512 - std::min<size_t>(512, line.size());
                if (take > room) { line.append(st, room); tooLong = true; } else line.append(st, take);
            }
            bpos += take;
            if (nl) { bpos++; return true; }
        }
    };
    int frame = 0;
    long long V = 0, executed = 0, ignored = 0;
    std::string line;
    const long long MAXLINES = 10000000;   // hard cap on processed command lines (adversarial outputs only)
    long long lines = 0;
    while (frame < MAXFRAMES && lines < MAXLINES) {
        lines++;
        // read one line (keep at most 512 chars; longer lines are malformed)
        bool tooLong = false;
        if (!readLine(line, tooLong)) break;
        if (tooLong) { ignored++; continue; }
        // allocation-free tokenisation: up to 5 tokens are kept (more means malformed anyway)
        int nt = 0; size_t ts[6], tl[6];
        { size_t i = 0, L = line.size();
          while (i < L) { while (i < L && isspace((unsigned char)line[i])) i++; size_t j = i; while (j < L && !isspace((unsigned char)line[j])) j++;
                          if (j > i) { if (nt < 6) { ts[nt] = i; tl[nt] = j - i; } nt++; } i = j; } }
        if (nt == 0) continue;
        auto tokIs = [&](int t, const char* w) { size_t wl = strlen(w); return tl[t] == wl && memcmp(line.data() + ts[t], w, wl) == 0; };
        if (nt == 1 && tokIs(0, "OK")) { frame++; continue; }
        if (nt > 4) { ignored++; continue; }
        long long a[4]; int na = 0;
        bool ok = true;
        for (int i = 1; i < nt; i++) { long long v; if (!parseLL(line.data() + ts[i], tl[i], v)) { ok = false; break; } a[na++] = v; }
        if (!ok || na == 0 || a[0] < 0 || a[0] >= k) { ignored++; continue; }
        int cmdId = tokIs(0, "move") ? 0 : tokIs(0, "attack") ? 1 : tokIs(0, "fuel") ? 2 : tokIs(0, "missile") ? 3 : -1;
        Fighter& f = F[a[0]];
        bool success = false;
        if (cmdId == 0 && na == 2) {
            long long d = a[1];
            if (d >= 0 && d < 4 && f.movedFrame != frame && f.fuel >= 1) {
                long long nx = f.x + DX[d], ny = f.y + DY[d];
                if (nx >= 0 && nx < n && ny >= 0 && ny < m) {
                    int r = redAt[nx * m + ny];
                    if (r < 0 || rDead[r]) { f.x = (int)nx; f.y = (int)ny; f.fuel--; f.movedFrame = frame; success = true; }
                }
            }
        } else if (cmdId == 1 && na == 3) {
            long long d = a[1], cnt = a[2];
            if (d >= 0 && d < 4 && cnt >= 0 && cnt <= f.mis) {
                long long nx = f.x + DX[d], ny = f.y + DY[d];
                if (nx >= 0 && nx < n && ny >= 0 && ny < m) {
                    int r = redAt[nx * m + ny];
                    if (r >= 0 && !rDead[r]) {
                        f.mis -= cnt; rRecv[r] += cnt; success = true;
                        if (rRecv[r] >= rDef[r]) { rDead[r] = 1; V += rVal[r]; }
                    }
                }
            }
        } else if ((cmdId == 2 || cmdId == 3) && na == 2) {
            long long cnt = a[1];
            int b = blueAt[(long long)f.x * m + f.y];
            if (b >= 0 && cnt >= 0) {
                if (cmdId == 2) { long long t = std::min({cnt, bFuel[b], f.G - f.fuel}); if (t < 0) t = 0; bFuel[b] -= t; f.fuel += t; }
                else { long long t = std::min({cnt, bMis[b], f.C - f.mis}); if (t < 0) t = 0; bMis[b] -= t; f.mis += t; }
                success = true;
            }
        }
        if (success) executed++; else ignored++;
    }
    fclose(fo);
    double Plow = W > 0 ? 100.0 * (double)V / (double)W : 0.0;
    double p;
    if (Plow <= 60) p = std::max(0.0, Plow);
    else { double A = 0.6 * (double)W; p = (A > 0 && V > 0) ? std::min(100.0, 60 + std::log((double)V / A)) : std::max(0.0, Plow); }
    finish(p, "OK V=" + std::to_string(V) + " W=" + std::to_string(W) + " frames=" + std::to_string(frame) +
              " executed=" + std::to_string(executed) + " ignored=" + std::to_string(ignored));
}
