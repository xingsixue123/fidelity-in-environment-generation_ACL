// Checker for problem 145 (Number Loop Construction).
// usage: check <input> <contestant output> <reference (unused)>
// Output must be exactly 12 lines of exactly 12 characters (a trailing '\r' per
// line is tolerated; whitespace-only lines after the 12th line are tolerated).
#include "common.h"
#include "loopcount.h"
#include <algorithm>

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
    if (argc < 3) reject("usage");
    Reader in(argv[1]);
    int mode;
    if (!in.readInt(mode, 0, 1)) reject("bad input");
    const char lo = mode == 0 ? '0' : '1';

    Reader out(argv[2]);
    std::vector<std::string> rows;
    std::string line;
    bool tooLong;
    while (rows.size() < 12 && out.readLine(line, 64, tooLong)) {
        if (tooLong) reject("line too long");
        rows.push_back(line);
    }
    if (rows.size() < 12) reject("fewer than 12 lines");
    while (out.readLine(line, 1 << 20, tooLong)) {
        for (char ch : line)
            if (!Reader::isWS((unsigned char)ch)) reject("extra content after the 12 lines");
    }
    std::vector<std::vector<int>> clue(12, std::vector<int>(12, -1));
    int total = 0, ones = 0;
    for (int i = 0; i < 12; i++) {
        if (rows[i].size() != 12) reject("a line does not have exactly 12 characters");
        for (int j = 0; j < 12; j++) {
            char ch = rows[i][j];
            if (TEMPLATE[i][j] == ' ') {
                if (ch != ' ') reject("blank template position is not a space");
            } else {
                if (ch < lo || ch > '3') reject("clue position does not hold an allowed digit");
                clue[i][j] = ch - '0';
                total++;
                ones += (ch == '1');
            }
        }
    }
    if (total != 56) reject("internal: template clue count");
    size_t peak = 0;
    int c = loopcount::countLoops(12, 12, clue, &peak);
    double u = ones / 56.0;
    double pts;
    switch (c) {
        case 0: pts = 0; break;
        case 1: {
            double L = 50 + 50 * u;
            int E = 56 - ones;  // physical deficit 56*(1-u)
            if (E == 0) pts = 100;
            else if (L <= 60) pts = L;
            else pts = std::min(100.0, 60.0 + std::log(44.8 / E));
            break;
        }
        case 2: pts = 40 + 10 * u; break;
        case 3: pts = 30 + 10 * u; break;
        case 4: pts = 20 + 10 * u; break;
        case 5: pts = 10 + 10 * u; break;
        default: pts = 1 + 9 * u; break;
    }
    char msg[160];
    snprintf(msg, sizeof msg, "ok, solutions=%s%d ones=%d/56 (dp states peak %zu)", c >= loopcount::CAP ? ">=" : "", c, ones, peak);
    finish(pts, msg);
}
