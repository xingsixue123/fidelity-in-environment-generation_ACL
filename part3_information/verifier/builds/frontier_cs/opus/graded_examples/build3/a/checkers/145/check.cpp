// Checker for problem 145 (Number Loop construction on a fixed 12x12 template).
#include <bits/stdc++.h>
#include "loopcount.h"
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

static void out(double p) { if (!(p >= 0)) p = 0; if (p > 100) p = 100; printf("POINTS %.6f\n", p); exit(0); }

int main(int argc, char** argv) {
    if (argc < 3) out(0);
    int mode = 0;
    { FILE* f = fopen(argv[1], "r"); if (!f || fscanf(f, "%d", &mode) != 1) out(0); fclose(f); }
    char lo = (mode == 1) ? '1' : '0';

    // read output (bounded)
    string data;
    { FILE* f = fopen(argv[2], "rb"); if (!f) out(0);
      char buf[4096]; size_t k;
      while ((k = fread(buf, 1, sizeof buf, f)) > 0) { data.append(buf, k); if (data.size() > (1 << 20)) { fclose(f); out(0); } }
      fclose(f); }
    vector<string> lines; { string cur; for (char ch : data) { if (ch == '\n') { lines.push_back(cur); cur.clear(); } else cur.push_back(ch); } if (!cur.empty()) lines.push_back(cur); }
    for (auto& l : lines) if (!l.empty() && l.back() == '\r') l.pop_back();
    // lines beyond 12 must be blank
    for (size_t i = 12; i < lines.size(); i++) for (char ch : lines[i]) if (ch != ' ' && ch != '\t') out(0);
    if (lines.size() < 12) out(0);
    vector<vector<int>> clue(12, vector<int>(12, -1));
    int ones = 0, nclue = 0;
    for (int i = 0; i < 12; i++) {
        string l = lines[i];
        // tolerate trimmed trailing spaces and trailing whitespace beyond column 12
        if (l.size() > 12) { for (size_t j = 12; j < l.size(); j++) if (l[j] != ' ' && l[j] != '\t') out(0); l.resize(12); }
        while (l.size() < 12) l.push_back(' ');
        for (int j = 0; j < 12; j++) {
            if (TEMPLATE[i][j] == '?') {
                if (l[j] < lo || l[j] > '3') out(0);
                clue[i][j] = l[j] - '0'; nclue++;
                if (l[j] == '1') ones++;
            } else {
                if (l[j] != ' ') out(0);
            }
        }
    }
    int c = LoopCounter::count(clue);
    double u = ones / 56.0;
    double L;
    switch (c) {
        case 0: out(0);
        case 1: L = 50 + 50 * u; break;
        case 2: L = 40 + 10 * u; break;
        case 3: L = 30 + 10 * u; break;
        case 4: L = 20 + 10 * u; break;
        case 5: L = 10 + 10 * u; break;
        default: L = 1 + 9 * u; break;
    }
    if (c != 1) out(L);
    double E = 56.0 * (1 - u);
    if (ones == 56) out(100);
    if (L <= 60) out(L);
    out(min(100.0, 60 + log(44.8 / E)));
}
