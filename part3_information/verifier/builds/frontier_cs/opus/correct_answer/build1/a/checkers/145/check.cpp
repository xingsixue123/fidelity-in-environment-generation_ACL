// Checker for problem 145 (Number Loop construction on a fixed 12x12 clue template).
#include "ckio.h"
#include "slither.h"
#include <vector>
#include <string>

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
    if (argc < 3) fail("usage: check in out [ref]");
    Reader in(argv[1]);
    long long mode;
    if (!in.read_int(mode, 0, 1)) fail("bad input file");
    const char lo = mode == 0 ? '0' : '1';

    // Read the whole output (it must be tiny); anything over 64 KiB cannot be 12 lines of 12 chars.
    FILE* f = fopen(argv[2], "rb");
    if (!f) fail("cannot open output");
    std::string data;
    char buf[4096];
    size_t got;
    while ((got = fread(buf, 1, sizeof buf, f)) > 0) {
        data.append(buf, got);
        if (data.size() > 65536) { fclose(f); fail("output too large"); }
    }
    fclose(f);
    std::vector<std::string> lines;
    {
        size_t st = 0;
        for (;;) {
            size_t nl = data.find('\n', st);
            std::string ln = data.substr(st, nl == std::string::npos ? std::string::npos : nl - st);
            if (!ln.empty() && ln.back() == '\r') ln.pop_back();
            lines.push_back(ln);
            if (nl == std::string::npos) break;
            st = nl + 1;
        }
    }
    // tolerate trailing empty lines (e.g. the final newline)
    while (!lines.empty() && lines.back().empty()) lines.pop_back();
    if (lines.size() != 12) fail("expected exactly 12 lines, got %zu", lines.size());
    int clues = 0, ones = 0;
    std::vector<int> clue(144, -1);
    for (int i = 0; i < 12; i++) {
        if (lines[i].size() != 12) fail("line %d has length %zu, expected exactly 12 characters", i + 1, lines[i].size());
        for (int j = 0; j < 12; j++) {
            char ch = lines[i][j];
            if (TEMPLATE[i][j] == ' ') {
                if (ch != ' ') fail("line %d col %d must be a space (blank template position)", i + 1, j + 1);
            } else {
                if (ch < lo || ch > '3') fail("line %d col %d: '%c' is not an allowed digit (%c-3)", i + 1, j + 1, ch, lo);
                clue[i * 12 + j] = ch - '0';
                clues++;
                if (ch == '1') ones++;
            }
        }
    }
    if (clues != 56) fail("internal: template clue count %d", clues);
    // State guard keeps memory well below 256 MB (the loosest template filling, all 2s, peaks below 1M states).
    // A frontier that large only arises from very weakly constrained puzzles; treat it as ">= 6 solutions".
    int c = slither::count_solutions(12, 12, clue, 2500000);
    if (c < 0) { note("state guard hit: classified as >= 6 solutions"); c = 6; }
    if (c > 6) c = 6;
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
    note("solutions=%s%d ones=%d/56", c >= 6 ? ">=" : "", c, ones);
    if (c == 0) finish(0.0);
    if (c != 1) finish(L);
    int E = 56 - ones;  // physical deficit
    if (E == 0) finish(100.0);
    finish(log_band(L, 44.8 / (double)E));
}
