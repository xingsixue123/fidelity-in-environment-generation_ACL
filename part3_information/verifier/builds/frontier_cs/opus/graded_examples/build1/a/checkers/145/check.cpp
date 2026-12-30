// Checker for problem 145 (Number Loop construction on a fixed 12x12 template).
#include "common.h"
#include "loopcount.h"
using namespace chk;

static const char *TEMPLATE[12] = {
    "?   ?   ??? ", "?? ??  ?   ?", "? ? ?  ?   ?", "? ? ?  ???? ",
    "? ? ?  ?    ", "?   ?  ?    ", "            ", "?  ?   ?????",
    "? ?      ?  ", "??   ? ? ?  ", "? ?  ? ? ?  ", "?  ? ??? ?  "};

int main(int argc, char **argv) {
    if (argc < 3) finish(0, "usage: check <in> <out> [ref]");
    Reader in, out;
    if (!in.open(argv[1])) finish(0, "cannot open input");
    int mode = (int)readInt(in, 0, 1, "input mode");
    if (!out.open(argv[2])) fail("cannot open contestant output");

    std::vector<std::vector<int>> clue(12, std::vector<int>(12, -1));
    int ones = 0, nclue = 0;
    for (int r = 0; r < 12; r++) {
        std::string line;
        bool tooLong = false;
        if (!out.readLine(line, 100, &tooLong)) fail("output has fewer than 12 lines");
        if (tooLong || line.size() != 12)
            fail("line " + std::to_string(r + 1) + " does not have exactly 12 characters");
        for (int c = 0; c < 12; c++) {
            char ch = line[c];
            if (TEMPLATE[r][c] == ' ') {
                if (ch != ' ') fail("blank template position (" + std::to_string(r + 1) + "," + std::to_string(c + 1) + ") must be a space");
            } else {
                int lo = mode == 0 ? 0 : 1;
                if (ch < '0' + lo || ch > '3')
                    fail("clue position (" + std::to_string(r + 1) + "," + std::to_string(c + 1) + ") has a disallowed character");
                clue[r][c] = ch - '0';
                nclue++;
                if (ch == '1') ones++;
            }
        }
    }
    if (!out.seekEof()) fail("extra output after the 12 lines");

    int c = loopcount::count(12, 12, clue, 6);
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
        double E = 56.0 * (1 - u);
        if (ones == 56) P = 100;
        else if (L <= 60) P = L;
        else P = std::min(100.0, 60 + std::log(44.8 / E));
    }
    finish(P, "OK solutions=" + std::string(c >= 6 ? ">=6" : std::to_string(c)) + " ones=" + std::to_string(ones));
}
