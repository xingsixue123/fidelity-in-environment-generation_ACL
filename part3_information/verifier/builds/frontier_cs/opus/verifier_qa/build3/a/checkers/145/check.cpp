// Checker for problem 145 (Number Loop Construction).
// usage: check <input (0 or 1)> <contestant output> <reference (unused)>
//
// Format: the first 12 lines are the rows.  From both ends of each row, characters other than ' ' and
// '0'..'3' are stripped (this tolerates '\r'); the row must then be exactly 12 characters and match
// the template (space at blank positions, an allowed digit at '?' positions).  Lines after the 12th
// must be blank (whitespace only).
// Score: c = number of loop solutions capped at 6 (exact frontier DP, see loopcount.h), u = #1s / 56.
#include <bits/stdc++.h>
#include "common.h"
#include "loopcount.h"
using namespace chk;

static const char* TEMPLATE[12] = {
    "?   ?   ??? ", "?? ??  ?   ?", "? ? ?  ?   ?", "? ? ?  ???? ", "? ? ?  ?    ", "?   ?  ?    ",
    "            ", "?  ?   ?????", "? ?      ?  ", "??   ? ? ?  ", "? ?  ? ? ?  ", "?  ? ??? ?  ",
};

static bool keep_char(char c) { return c == ' ' || (c >= '0' && c <= '3'); }

int main(int argc, char** argv) {
    if (argc < 3) grader_fail("usage: check <input> <output> [ref]");
    int mode = -1;
    {
        FILE* fi = fopen(argv[1], "r");
        if (!fi) grader_fail("cannot open input");
        if (fscanf(fi, "%d", &mode) != 1 || (mode != 0 && mode != 1)) grader_fail("bad input: expected 0 or 1");
        fclose(fi);
    }
    int nq = 0;
    for (auto& row : TEMPLATE)
        for (int j = 0; j < 12; j++) nq += (row[j] == '?');
    if (nq != 56) grader_fail("template corrupted");

    Reader r(argv[2], 1ULL << 30);
    if (!r.opened()) invalid("cannot open contestant output");
    std::vector<std::vector<int>> clue(12, std::vector<int>(12, -1));
    int ones = 0;
    for (int i = 0; i < 12; i++) {
        std::string line;
        bool overlong = false;
        bool got = r.line(line, 1 << 20, &overlong);
        if (r.too_large()) invalid("output too large");
        if (!got) invalid("fewer than 12 lines");
        if (overlong) invalid("row " + std::to_string(i + 1) + " is far too long");
        size_t a = 0, b = line.size();
        while (a < b && !keep_char(line[a])) a++;
        while (b > a && !keep_char(line[b - 1])) b--;
        std::string row = line.substr(a, b - a);
        if (row.size() != 12)
            invalid("row " + std::to_string(i + 1) + " has " + std::to_string(row.size()) + " characters, expected 12");
        for (int j = 0; j < 12; j++) {
            char t = TEMPLATE[i][j], c = row[j];
            if (t == ' ') {
                if (c != ' ') invalid("row " + std::to_string(i + 1) + " column " + std::to_string(j + 1) + ": expected a space");
            } else {
                int lo = (mode == 0) ? 0 : 1;
                if (c < '0' + lo || c > '3')
                    invalid("row " + std::to_string(i + 1) + " column " + std::to_string(j + 1) + ": expected a digit in " +
                            std::to_string(lo) + "..3");
                clue[i][j] = c - '0';
                ones += (c == '1');
            }
        }
    }
    {
        int c;
        while ((c = r.getc()) != -1)
            if (!is_ws(c)) invalid("non-blank content after the 12th row");
        if (r.too_large()) invalid("output too large");
    }

    int cnt = loopcount::count(12, 12, clue, 6);
    double u = ones / 56.0;
    double pts;
    switch (cnt) {
        case 0: pts = 0; break;
        case 1: {
            double L = 50 + 50 * u;
            double E = 56.0 - ones;
            if (ones == 56) pts = 100;
            else if (L <= 60) pts = L;
            else pts = log_band(44.8 / E);
            break;
        }
        case 2: pts = 40 + 10 * u; break;
        case 3: pts = 30 + 10 * u; break;
        case 4: pts = 20 + 10 * u; break;
        case 5: pts = 10 + 10 * u; break;
        default: pts = 1 + 9 * u; break;
    }
    char msg[200];
    snprintf(msg, sizeof msg, "OK: solutions=%s ones=%d/56", cnt >= 6 ? ">=6" : std::to_string(cnt).c_str(), ones);
    finish(pts, msg);
}
