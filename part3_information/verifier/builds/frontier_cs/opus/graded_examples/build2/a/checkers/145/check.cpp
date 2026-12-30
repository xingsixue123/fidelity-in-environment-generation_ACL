// Checker for problem 145 (Number Loop Construction).
// usage: check <input> <contestant output> <reference(ignored)>
// Prints diagnostics and, as the last line, "POINTS <x>".
#include <cstdio>
#include <cstdlib>
#include <cmath>
#include <string>
#include <vector>
#include "loopcount.h"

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

static void finish(double pts, const char* msg) {
    if (msg && *msg) printf("%s\n", msg);
    if (!(pts >= 0)) pts = 0;
    if (pts > 100) pts = 100;
    printf("POINTS %.6f\n", pts);
    fflush(stdout);
    exit(0);
}

int main(int argc, char** argv) {
    if (argc < 3) finish(0, "usage: check <in> <out> [ref]");
    // ---- input: mode 0 (digits 0-3) or 1 (digits 1-3)
    int mode = 0;
    {
        FILE* f = fopen(argv[1], "rb");
        if (f) {
            int v;
            if (fscanf(f, "%d", &v) == 1 && v == 1) mode = 1;
            fclose(f);
        }
    }
    // ---- read contestant output (keep the first 64 KiB; the rest must be whitespace)
    FILE* f = fopen(argv[2], "rb");
    if (!f) finish(0, "cannot open output");
    const size_t KEEP = 1 << 16;
    std::string data;
    bool extraJunk = false;
    {
        static char buf[1 << 16];
        size_t n;
        while ((n = fread(buf, 1, sizeof(buf), f)) > 0) {
            for (size_t k = 0; k < n; k++) {
                char ch = buf[k];
                if (data.size() < KEEP) data.push_back(ch);
                else if (!(ch == ' ' || ch == '\n' || ch == '\r' || ch == '\t')) extraJunk = true;
            }
        }
        fclose(f);
    }
    // split into lines, strip one trailing '\r' per line
    std::vector<std::string> lines;
    {
        std::string cur;
        for (char ch : data) {
            if (ch == '\n') { if (!cur.empty() && cur.back() == '\r') cur.pop_back(); lines.push_back(cur); cur.clear(); }
            else cur.push_back(ch);
        }
        if (!cur.empty() && cur.back() == '\r') cur.pop_back();
        if (!cur.empty()) lines.push_back(cur);
    }
    if (lines.size() < 12) finish(0, "invalid: fewer than 12 lines");
    for (size_t k = 12; k < lines.size(); k++)
        for (char ch : lines[k])
            if (!(ch == ' ' || ch == '\t' || ch == '\r')) finish(0, "invalid: extra non-blank content after 12 lines");
    if (extraJunk) finish(0, "invalid: extra non-blank content after 12 lines");

    std::vector<std::vector<int>> clue(12, std::vector<int>(12, -1));
    int ones = 0, nclues = 0;
    for (int r = 0; r < 12; r++) {
        const std::string& L = lines[r];
        if (L.size() != 12) {
            char msg[128];
            snprintf(msg, sizeof msg, "invalid: line %d has length %d (expected 12)", r + 1, (int)L.size());
            finish(0, msg);
        }
        for (int c = 0; c < 12; c++) {
            char t = TEMPLATE[r][c], ch = L[c];
            if (t == ' ') {
                if (ch != ' ') {
                    char msg[128];
                    snprintf(msg, sizeof msg, "invalid: row %d col %d must be a space", r + 1, c + 1);
                    finish(0, msg);
                }
            } else {
                int lo = mode == 1 ? 1 : 0;
                if (ch < '0' + lo || ch > '3') {
                    char msg[128];
                    snprintf(msg, sizeof msg, "invalid: row %d col %d must be a digit in [%d,3]", r + 1, c + 1, lo);
                    finish(0, msg);
                }
                clue[r][c] = ch - '0';
                nclues++;
                if (ch == '1') ones++;
            }
        }
    }
    if (nclues != 56) finish(0, "internal: template clue count mismatch");

    unsigned long long c = loopcount::count_loops(12, 12, clue, 6);
    double u = ones / 56.0;
    double P;
    if (c == 0) P = 0;
    else if (c >= 6) P = 1 + 9 * u;
    else if (c == 5) P = 10 + 10 * u;
    else if (c == 4) P = 20 + 10 * u;
    else if (c == 3) P = 30 + 10 * u;
    else if (c == 2) P = 40 + 10 * u;
    else {
        double L = 50 + 50 * u;
        int E = 56 - ones;  // physical deficit 56*(1-u), exact integer
        if (E == 0) P = 100;
        else if (L <= 60) P = L;
        else P = std::min(100.0, 60 + std::log(44.8 / E));
    }
    printf("solutions(capped at 6)=%llu ones=%d u=%.6f\n", c, ones, u);
    finish(P, "");
}
