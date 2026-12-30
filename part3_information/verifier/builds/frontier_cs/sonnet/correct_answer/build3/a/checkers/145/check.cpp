// Checker for 145 "Number Loop Construction".
#include "ck.h"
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

int main(int argc, char** argv) {
    if (argc < 3) fail("usage");
    long long mode;
    {
        string in;
        if (!readFile(argv[1], in, 1 << 16)) fail("cannot read input");
        Tok t(in);
        if (!t.nextInt(mode) || (mode != 0 && mode != 1)) fail("bad input");
    }
    string out;
    if (!readFile(argv[2], out, 1 << 20)) fail("output unreadable or too large");
    // split into lines; tolerate CRLF and a trailing newline; tolerate missing trailing spaces (padding)
    vector<string> lines;
    {
        string cur;
        for (char ch : out) {
            if (ch == '\n') { lines.push_back(cur); cur.clear(); }
            else cur.push_back(ch);
        }
        if (!cur.empty()) lines.push_back(cur);
    }
    for (auto& l : lines) while (!l.empty() && l.back() == '\r') l.pop_back();
    while (lines.size() > 12 && lines.back().empty()) lines.pop_back();
    if (lines.size() != 12) fail("output must have exactly 12 lines");
    LoopCounter lc; lc.n = 12; lc.m = 12; lc.clue.assign(12, vector<int>(12, -1));
    int ones = 0, clues = 0;
    char lo = mode == 0 ? '0' : '1';
    for (int i = 0; i < 12; i++) {
        string& l = lines[i];
        if (l.size() > 12) fail("line longer than 12 characters");
        l.resize(12, ' ');   // missing trailing spaces are tolerated
        for (int j = 0; j < 12; j++) {
            char tc = TEMPLATE[i][j], ch = l[j];
            if (tc == ' ') { if (ch != ' ') fail("non-blank character at a blank template position"); }
            else {
                if (ch < lo || ch > '3') fail("illegal digit at a clue position");
                lc.clue[i][j] = ch - '0'; clues++; if (ch == '1') ones++;
            }
        }
    }
    if (clues != 56) fail("internal: template mismatch");
    lc.cpuLimit = 5.0; lc.stateLimit = 30000000;
    int c = lc.countMITM(6);
    if (c < 0) c = 6;   // abort (CPU guard / state explosion): only loosely constrained puzzles get here, treated as ">=6 solutions"
    double u = ones / 56.0, P;
    if (c == 0) P = 0;
    else if (c >= 6) P = 1 + 9 * u;
    else if (c == 5) P = 10 + 10 * u;
    else if (c == 4) P = 20 + 10 * u;
    else if (c == 3) P = 30 + 10 * u;
    else if (c == 2) P = 40 + 10 * u;
    else {
        double L = 50 + 50 * u;
        if (L <= 60) P = L;
        else {
            double E = 56.0 * (1 - u);
            if (ones == 56) P = 100;
            else P = min(100.0, 60.0 + log(44.8 / E));
        }
    }
    char msg[100]; snprintf(msg, sizeof msg, "ok solutions=%d ones=%d", c, ones);
    emit(P, msg);
}
