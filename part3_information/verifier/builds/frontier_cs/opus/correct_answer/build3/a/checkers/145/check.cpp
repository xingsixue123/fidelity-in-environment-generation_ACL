// Checker for problem 145 (Number Loop construction on a fixed 12x12 clue template).
#include <bits/stdc++.h>
#include "common.h"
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

int main(int argc, char** argv) {
    if (argc < 3) finish(0, "usage: check <in> <out> [ref]");
    Reader in, out;
    if (!in.open(argv[1])) finish(0, "cannot open input");
    if (!out.open(argv[2])) reject("cannot open output");
    string t;
    long long mode;
    if (!in.token(t) || !parse_ll(t, mode) || (mode != 0 && mode != 1)) finish(0, "bad input");
    int lo = (mode == 0) ? 0 : 1;

    int clueCells = 0;
    for (int i = 0; i < 12; i++) for (int j = 0; j < 12; j++) clueCells += TEMPLATE[i][j] == '?';

    vector<vector<int>> clue(12, vector<int>(12, -1));
    int ones = 0;
    for (int i = 0; i < 12; i++) {
        string line;
        bool toolong = false;
        if (!out.getline(line, 64, &toolong)) reject("output has fewer than 12 lines");
        if (toolong || line.size() != 12)
            reject("line " + to_string(i + 1) + " has length " + to_string(line.size()) + " (must be exactly 12)");
        for (int j = 0; j < 12; j++) {
            char ch = line[j];
            if (TEMPLATE[i][j] == ' ') {
                if (ch != ' ') reject("line " + to_string(i + 1) + " col " + to_string(j + 1) + ": blank template position must be a space");
            } else {
                if (ch < '0' + lo || ch > '3')
                    reject("line " + to_string(i + 1) + " col " + to_string(j + 1) + ": clue cell must be a digit in [" + to_string(lo) + ",3]");
                clue[i][j] = ch - '0';
                if (ch == '1') ones++;
            }
        }
    }
    // anything after the 12 lines must be whitespace only
    {
        string line;
        bool toolong;
        int extra = 0;
        while (out.getline(line, 64, &toolong)) {
            for (char ch : line) if (!Reader::isws((unsigned char)ch)) reject("unexpected content after the 12 lines");
            if (++extra > 1000) break;
        }
    }

    int c = slither::count_solutions(12, 12, clue);
    bool guard = false;
    if (c < 0) {
        // Memory/state guard hit: only extremely under-constrained puzzles get here (the worst
        // puzzle found in stress tests, all clues = 2, needs < 1M states and has >= 6 solutions).
        c = slither::CAP;
        guard = true;
    }
    double u = ones / (double)clueCells;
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
        int E = clueCells - ones;  // 56*(1-u)
        if (E == 0) P = 100;
        else if (L <= 60) P = L;
        else P = min(100.0, 60.0 + log(44.8 / (double)E));
    }
    char buf[160];
    snprintf(buf, sizeof buf, "OK solutions=%s%d ones=%d/%d%s", c >= 6 ? ">=" : "", c, ones, clueCells,
             guard ? " (state guard hit: classified as >=6)" : "");
    finish(P, buf);
}
