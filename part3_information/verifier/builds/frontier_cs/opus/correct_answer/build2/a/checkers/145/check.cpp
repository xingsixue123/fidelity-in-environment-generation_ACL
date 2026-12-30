// Checker for problem 145 (Number Loop construction on a fixed 12x12 template).
#include "chk.h"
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

int main(int argc, char** argv) {
    if (argc < 3) finish(0, "usage: check in out [ref]");
    Reader in(argv[1]);
    long long mode;
    if (!in.readInt(mode, 0, 1)) finish(0, "bad input");
    char lo = mode == 0 ? '0' : '1';

    // read the raw output (a valid one is ~160 bytes)
    FILE* f = fopen(argv[2], "rb");
    if (!f) fail("cannot open output");
    std::string raw; char buf[4096]; size_t got;
    while ((got = fread(buf, 1, sizeof buf, f)) > 0) { raw.append(buf, got); if (raw.size() > 100000) { fclose(f); fail("output too large"); } }
    fclose(f);
    std::vector<std::string> lines;
    { std::string cur; for (char ch : raw) { if (ch == '\n') { lines.push_back(cur); cur.clear(); } else cur.push_back(ch); } if (!cur.empty()) lines.push_back(cur); }
    for (auto& l : lines) if (!l.empty() && l.back() == '\r') l.pop_back();
    while (!lines.empty()) {   // tolerate trailing blank lines
        bool blank = true; for (char ch : lines.back()) if (!isspace((unsigned char)ch)) blank = false;
        if (blank && lines.size() > 12) lines.pop_back(); else break;
    }
    if (lines.size() != 12) fail("expected exactly 12 lines, got " + std::to_string(lines.size()));
    std::vector<std::vector<int>> clue(12, std::vector<int>(12, -1));
    int ones = 0, nclue = 0;
    for (int r = 0; r < 12; r++) {
        if (lines[r].size() != 12) fail("line " + std::to_string(r + 1) + " does not have exactly 12 characters");
        for (int c = 0; c < 12; c++) {
            char t = TEMPLATE[r][c], o = lines[r][c];
            if (t == ' ') { if (o != ' ') fail("line " + std::to_string(r + 1) + ": blank template position must be a space"); }
            else {
                if (o < lo || o > '3') fail("line " + std::to_string(r + 1) + ": clue position must hold an allowed digit");
                clue[r][c] = o - '0'; nclue++; if (o == '1') ones++;
            }
        }
    }
    if (nclue != 56) finish(0, "internal error: template clue count");
    uint64_t sols = loopcount::count(12, 12, clue, 6);
    int cnum = (int)std::min<uint64_t>(sols, 6);
    double u = ones / 56.0;
    double L;
    switch (cnum) {
        case 0: L = 0; break;
        case 1: L = 50 + 50 * u; break;
        case 2: L = 40 + 10 * u; break;
        case 3: L = 30 + 10 * u; break;
        case 4: L = 20 + 10 * u; break;
        case 5: L = 10 + 10 * u; break;
        default: L = 1 + 9 * u; break;
    }
    double p = L;
    if (cnum == 1) {
        int E = 56 - ones;   // physical deficit 56*(1-u)
        if (E == 0) p = 100;
        else if (L <= 60) p = L;
        else p = std::min(100.0, 60 + std::log(44.8 / E));
    }
    std::string cs = cnum >= 6 ? ">=6" : std::to_string(cnum);
    finish(p, "OK solutions=" + cs + " ones=" + std::to_string(ones) + "/56");
}
