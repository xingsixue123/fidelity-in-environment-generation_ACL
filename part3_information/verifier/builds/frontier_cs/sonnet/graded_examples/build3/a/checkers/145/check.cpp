// Checker for problem 145 "Number Loop Construction".
// usage: check <input> <contestant output> <reference (unused)>
// Prints diagnostics, and as last line "POINTS <x>".
#include "counting.h"
using namespace std;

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

static void finish(double pts, const char* why) {
    if (why && *why) printf("%s\n", why);
    if (pts < 0) pts = 0;
    if (pts > 100) pts = 100;
    printf("POINTS %.6f\n", pts);
    exit(0);
}

// points for a solution count c (capped at 6) and number of clue cells equal to 1
static double scoreOf(long long c, int ones) {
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
    double P = L;
    if (c == 1) {
        int E = 56 - ones;  // E = 56*(1-u)
        if (E == 0) P = 100;
        else if (L <= 60) P = L;
        else {
            double r = 44.8 / (double)E;
            P = min(100.0, 60 + log(r));
        }
    }
    return P;
}

#ifndef NO_MAIN
int main(int argc, char** argv) {
    if (argc < 3) finish(0, "usage error");
    // ---- input: a single integer mode (0 or 1)
    int mode = 0;
    {
        FILE* f = fopen(argv[1], "r");
        if (f) {
            int m;
            if (fscanf(f, "%d", &m) == 1) mode = (m == 1) ? 1 : 0;
            fclose(f);
        }
    }
    // sanity: template has 56 clue cells
    int tq = 0;
    for (int i = 0; i < 12; i++) {
        if (strlen(TEMPLATE[i]) != 12) finish(0, "internal: bad template");
        for (int j = 0; j < 12; j++) tq += TEMPLATE[i][j] == '?';
    }
    if (tq != 56) finish(0, "internal: template does not have 56 clue cells");

    // ---- read contestant output (bounded)
    FILE* f = fopen(argv[2], "rb");
    if (!f) finish(0, "cannot open output");
    const size_t LIMIT = 1 << 20;
    string data;
    {
        char buf[65536];
        size_t n;
        while ((n = fread(buf, 1, sizeof buf, f)) > 0) {
            data.append(buf, n);
            if (data.size() > LIMIT) break;
        }
        fclose(f);
    }
    if (data.size() > LIMIT) finish(0, "output too large");
    // split into lines on '\n'
    vector<string> lines;
    {
        size_t pos = 0;
        while (pos < data.size()) {
            size_t e = data.find('\n', pos);
            if (e == string::npos) {
                lines.push_back(data.substr(pos));
                break;
            }
            lines.push_back(data.substr(pos, e - pos));
            pos = e + 1;
        }
    }
    for (auto& s : lines)
        if (!s.empty() && s.back() == '\r') s.pop_back();  // tolerate CRLF
    while (!lines.empty() && lines.back().empty()) lines.pop_back();  // tolerate trailing empty lines
    if (lines.size() != 12) finish(0, "wrong number of lines (need exactly 12)");
    int clue[12][12];
    int ones = 0;
    for (int i = 0; i < 12; i++) {
        if (lines[i].size() != 12) {
            char msg[100];
            snprintf(msg, sizeof msg, "line %d has length %zu (need exactly 12)", i + 1, lines[i].size());
            finish(0, msg);
        }
        for (int j = 0; j < 12; j++) {
            char c = lines[i][j];
            if (TEMPLATE[i][j] == ' ') {
                if (c != ' ') finish(0, "blank template position not preserved");
                clue[i][j] = -1;
            } else {
                int lo = (mode == 0) ? '0' : '1';
                if (c < lo || c > '3') finish(0, "digit not allowed at clue position");
                clue[i][j] = c - '0';
                if (c == '1') ones++;
            }
        }
    }
    size_t mx = 0;
    // CPU guard: the exact DP is fast (<~3 s) even for the weakest puzzles; if it ever takes
    // longer than 6 s of CPU, the puzzle is certainly very weakly constrained: assume >= 6 solutions.
    long long c = nl::countLoops(12, clue, 6, &mx, 6.0);
    if (c < 0) {
        printf("DP time guard hit: assuming >= 6 solutions\n");
        c = 6;
    }
    double P = scoreOf(c, ones);
    printf("solutions(capped at 6)=%lld ones=%d maxstates=%zu\n", c, ones, mx);
    finish(P, "");
}
#endif
