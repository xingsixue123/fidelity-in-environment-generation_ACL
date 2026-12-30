// Checker for problem 145 (Number Loop Construction).
// Usage: check <input> <contestant output> <reference(unused)>
#include <cstdio>
#include <cstdlib>
#include <cmath>
#include <string>
#include <vector>
#include <algorithm>
#include "slither.h"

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

static void finish(double p, const char* msg) {
    if (!(p == p) || p < 0) p = 0;
    if (p > 100) p = 100;
    printf("%s\n", msg);
    printf("POINTS %.6f\n", p);
    fflush(stdout);
    exit(0);
}

static inline bool isAllowedRowChar(int ch) { return ch == ' ' || (ch >= '0' && ch <= '3'); }
static inline bool isWs(int ch) { return ch == ' ' || ch == '\t' || ch == '\n' || ch == '\r' || ch == '\v' || ch == '\f'; }

struct Stream {
    FILE* f; char buf[1 << 16]; size_t len = 0, pos = 0; bool eof = false;
    explicit Stream(FILE* f_) : f(f_) {}
    int get() {
        if (pos < len) return (unsigned char)buf[pos++];
        if (eof) return -1;
        len = fread(buf, 1, sizeof buf, f); pos = 0;
        if (len == 0) { eof = true; return -1; }
        return (unsigned char)buf[pos++];
    }
};

// Reads one line (up to '\n' or EOF) with O(1) memory. Strips characters other than ' ' and '0'-'3'
// from both ends. Sets `core` to the first up-to-13 characters of the stripped line and `coreLen`
// to its full length. Returns false if EOF was hit before any character of this line was read.
static bool readRow(Stream& s, std::string& core, long long& coreLen) {
    core.clear(); coreLen = 0;
    int ch = s.get();
    if (ch < 0) return false;
    bool started = false;          // seen first allowed char
    long long sinceStart = 0;      // chars stored/seen since first allowed char
    long long lastAllowed = -1;    // index (since start) of last allowed char
    while (ch >= 0 && ch != '\n') {
        if (!started) {
            if (isAllowedRowChar(ch)) { started = true; }
        }
        if (started) {
            if (isAllowedRowChar(ch)) lastAllowed = sinceStart;
            if (sinceStart < 13) core.push_back((char)ch);
            sinceStart++;
        }
        ch = s.get();
    }
    coreLen = lastAllowed + 1;
    if (coreLen < (long long)core.size()) core.resize((size_t)coreLen);
    return true;
}

int main(int argc, char** argv) {
    if (argc < 3) finish(0, "usage: check <input> <output> [ref]");
    FILE* fin = fopen(argv[1], "r");
    int mode = 0;
    if (!fin || fscanf(fin, "%d", &mode) != 1) { if (fin) fclose(fin); finish(0, "cannot read input"); }
    fclose(fin);
    const char minDigit = (mode == 1) ? '1' : '0';

    FILE* fout = fopen(argv[2], "rb");
    if (!fout) finish(0, "cannot open contestant output");
    Stream s(fout);

    std::vector<std::vector<int>> clue(12, std::vector<int>(12, -1));
    int nClues = 0, ones = 0;
    for (int r = 0; r < 12; r++) {
        std::string core; long long coreLen;
        if (!readRow(s, core, coreLen)) {
            char m[96]; snprintf(m, sizeof m, "invalid: output has only %d rows", r); finish(0, m);
        }
        if (coreLen != 12) {
            char m[128]; snprintf(m, sizeof m, "invalid: row %d has length %lld after stripping (need 12)", r + 1, coreLen); finish(0, m);
        }
        for (int c = 0; c < 12; c++) {
            char ch = core[c];
            if (TEMPLATE[r][c] == ' ') {
                if (ch != ' ') { char m[128]; snprintf(m, sizeof m, "invalid: row %d col %d must be a space", r + 1, c + 1); finish(0, m); }
            } else {
                if (ch < minDigit || ch > '3') { char m[128]; snprintf(m, sizeof m, "invalid: row %d col %d must be a digit %c-3", r + 1, c + 1, minDigit); finish(0, m); }
                clue[r][c] = ch - '0';
                nClues++;
                if (ch == '1') ones++;
            }
        }
    }
    // Anything after the 12th row must be whitespace only.
    for (int ch = s.get(); ch >= 0; ch = s.get())
        if (!isWs(ch)) finish(0, "invalid: non-whitespace content after the 12th row");
    fclose(fout);
    if (nClues != 56) finish(0, "internal: template clue count mismatch");

    uint64_t c = slither::countLoops(12, 12, clue, 6);
    double u = ones / 56.0;
    double P;
    if (c == 0) P = 0;
    else if (c >= 6) P = 1 + 9 * u;
    else if (c == 5) P = 10 + 10 * u;
    else if (c == 4) P = 20 + 10 * u;
    else if (c == 3) P = 30 + 10 * u;
    else if (c == 2) P = 40 + 10 * u;
    else {
        int E = 56 - ones;
        double L = 50 + 50 * u;
        if (E == 0) P = 100;
        else if (L <= 60) P = L;
        else P = std::min(100.0, 60 + std::log(44.8 / E));
    }
    char m[160];
    snprintf(m, sizeof m, "solutions(capped at 6)=%llu ones=%d/56", (unsigned long long)c, ones);
    finish(P, m);
}
