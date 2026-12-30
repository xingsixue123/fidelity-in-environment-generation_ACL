// Checker for problem 145 (Number Loop construction on a fixed 12x12 template).
// Output: 12 rows. Each row, after stripping characters other than ' ' and '0'-'3' from both ends
// (e.g. '\r', tabs), must be exactly 12 characters; blank template positions must be spaces and
// '?' positions allowed digits (input 0: 0-3, input 1: 1-3). Lines after the 12th row must be
// blank (whitespace only). The number of loop solutions c is counted exactly (capped at 6).
#include "checklib.h"
#include "loopcount.h"
using namespace chk;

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

static bool keep(char c) { return c == ' ' || (c >= '0' && c <= '3'); }

int main(int argc, char** argv) {
    if (argc < 3) grader_fail("usage: check <input> <output> [ref]");
    check_output_size(argv[2]);
    FILE* fin = fopen(argv[1], "r");
    if (!fin) grader_fail("cannot open input");
    int mode;
    if (fscanf(fin, "%d", &mode) != 1 || (mode != 0 && mode != 1)) grader_fail("bad input");
    fclose(fin);
    int nclue = 0;
    for (int i = 0; i < 12; ++i)
        for (int j = 0; j < 12; ++j) nclue += TEMPLATE[i][j] == '?';
    if (nclue != 56) grader_fail("template error");

    ByteReader rd(argv[2]);
    if (!rd.ok()) invalid("cannot open output");
    std::vector<std::string> rows;
    std::string line;
    bool eof = false;
    while (!eof && rows.size() < 12) {
        line.clear();
        int c;
        bool tooLong = false;
        while ((c = rd.get()) != -1 && c != '\n') {
            if (line.size() < 4096) line.push_back((char)c);
            else { tooLong = true; break; }
        }
        if (c == -1) {
            eof = true;
            if (line.empty() && !tooLong) break;  // nothing after the last newline
        }
        if (tooLong) invalid("row " + std::to_string(rows.size() + 1) + " is too long");
        size_t a = 0, b = line.size();
        while (a < b && !keep(line[a])) ++a;
        while (b > a && !keep(line[b - 1])) --b;
        rows.push_back(line.substr(a, b - a));
    }
    if (rows.size() < 12) invalid("expected 12 rows, got " + std::to_string(rows.size()));

    std::vector<std::vector<int>> clue(12, std::vector<int>(12, -1));
    int ones = 0;
    for (int i = 0; i < 12; ++i) {
        const std::string& r = rows[i];
        if (r.size() != 12)
            invalid("row " + std::to_string(i + 1) + " has " + std::to_string(r.size()) + " characters, expected 12");
        for (int j = 0; j < 12; ++j) {
            char ch = r[j];
            std::string where = "row " + std::to_string(i + 1) + " col " + std::to_string(j + 1) + ": ";
            if (TEMPLATE[i][j] == ' ') {
                if (ch != ' ') invalid(where + "blank template position must be a space");
            } else {
                if (ch < '0' || ch > '3') invalid(where + "clue must be a digit 0-3");
                if (mode == 1 && ch == '0') invalid(where + "digit 0 is not allowed for input 1");
                clue[i][j] = ch - '0';
                ones += ch == '1';
            }
        }
    }

    int c;
    while ((c = rd.get()) != -1)
        if (!is_ws(c)) invalid("non-blank content after the 12th row");

    int cnt = loopcount::count(clue, 6);
    double u = ones / 56.0;
    double L;
    switch (cnt) {
        case 0: L = 0; break;
        case 1: L = 50 + 50 * u; break;
        case 2: L = 40 + 10 * u; break;
        case 3: L = 30 + 10 * u; break;
        case 4: L = 20 + 10 * u; break;
        case 5: L = 10 + 10 * u; break;
        default: L = 1 + 9 * u; break;
    }
    double pts = L;
    if (cnt == 1) {
        double E = 56.0 - ones;  // = 56 * (1 - u)
        if (E == 0) pts = 100;
        else if (L <= 60) pts = L;
        else pts = std::min(100.0, 60.0 + std::log(44.8 / E));
    }
    char msg[128];
    snprintf(msg, sizeof msg, "OK solutions=%s%d ones=%d", cnt >= 6 ? ">=" : "", cnt, ones);
    finish(pts, msg);
}
