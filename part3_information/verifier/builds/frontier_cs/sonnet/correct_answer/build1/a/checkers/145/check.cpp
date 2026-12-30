// Problem 145 (Number Loop Construction): fill the clue template, count loop solutions exactly (capped at 6) with a
// frontier DP, award points by solution-count bucket and number of 1-clues.
#include "ckcommon.h"
#include "slither.h"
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

// points for a puzzle with `cnt` solutions (capped at 6) and `ones` clue cells equal to 1
static double scoreOf(int cnt, int ones) {
    double u = ones / 56.0;
    double P;
    switch (cnt) {
        case 0: P = 0; break;
        case 1: {
            double L = 50.0 + 50.0 * u;
            double E = 56.0 * (1.0 - u);
            if (ones == 56) P = 100;
            else if (L <= 60.0) P = L;
            else P = min(100.0, 60.0 + log(44.8 / E));
            break;
        }
        case 2: P = 40 + 10 * u; break;
        case 3: P = 30 + 10 * u; break;
        case 4: P = 20 + 10 * u; break;
        case 5: P = 10 + 10 * u; break;
        default: P = 1 + 9 * u; break;
    }
    return P;
}

int main(int argc, char** argv) {
    if (argc < 3) finish(0, "usage");
    Reader in;
    if (!in.open(argv[1])) finish(0, "cannot open input");
    long long mode;
    if (!in.readInt(mode) || (mode != 0 && mode != 1)) finish(0, "bad input");

    Reader out;
    if (!out.open(argv[2], 1 << 20)) finish(0, "cannot open output");
    vector<string> rows;
    string ln;
    while (out.line(ln, 4096)) rows.push_back(ln);
    // trailing blank lines are tolerated, anything else beyond 12 lines is not
    while ((int)rows.size() > 12) {
        string t = rows.back();
        for (char ch : t) if (ch != ' ' && ch != '\t' && ch != '\r') finish(0, "more than 12 lines");
        rows.pop_back();
    }
    if (rows.size() < 12) {
        // a missing last row would be an all-blank line that got dropped only if the template row is blank; be strict otherwise
        finish(0, "fewer than 12 lines");
    }
    vector<vector<int>> clue(12, vector<int>(12, -1));
    int ones = 0, clues = 0;
    for (int r = 0; r < 12; r++) {
        string s = rows[r];
        if (s.size() > 12) finish(0, "line longer than 12 characters");
        s.resize(12, ' ');  // tolerate stripped trailing spaces
        for (int c = 0; c < 12; c++) {
            char t = TEMPLATE[r][c], ch = s[c];
            if (t == ' ') {
                if (ch != ' ') finish(0, "non-blank character at a blank template position");
            } else {
                int lo = mode == 0 ? '0' : '1';
                if (ch < lo || ch > '3') finish(0, "disallowed digit at a clue position");
                clue[r][c] = ch - '0';
                clues++;
                if (ch == '1') ones++;
            }
        }
    }
    if (clues != 56) finish(0, "template mismatch");
    // guard: if the frontier explodes (never seen below ~1M states) the puzzle is wildly under-constrained: treat as >= 6 solutions
    int cnt = SlitherCounter::count(12, 12, clue, 6, nullptr, 1900000);
    if (cnt < 0) cnt = 6;
    double P = scoreOf(cnt, ones);
    char b[160]; snprintf(b, sizeof b, "ok: solutions(capped)=%d ones=%d", cnt, ones);
    finish(P, b);
}
