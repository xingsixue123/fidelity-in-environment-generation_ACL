// Checker for problem 145 (Number Loop construction).  usage: check <input> <output> <reference>
#include <bits/stdc++.h>
#include "slither.hpp"
using namespace std;

static void finish(double pts, const char* msg) {
    if (!(pts >= 0)) pts = 0;
    if (pts > 100) pts = 100;
    printf("%s\nPOINTS %.6f\n", msg, pts);
    exit(0);
}
static string slurp(const char* path, size_t cap) {
    string s;
    FILE* f = fopen(path, "rb");
    if (!f) return s;
    char buf[1 << 16];
    size_t n;
    while ((n = fread(buf, 1, sizeof buf, f)) > 0) {
        s.append(buf, n);
        if (s.size() > cap) break;
    }
    fclose(f);
    return s;
}

static const char* TPL[12] = {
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
    "?  ? ??? ?  "};

int main(int argc, char** argv) {
    if (argc < 3) finish(0, "usage");
    int mode = 0;
    {
        string in = slurp(argv[1], 1 << 16);
        mode = atoi(in.c_str());
        if (mode != 1) mode = 0;
    }
    string out = slurp(argv[2], 1 << 20);
    vector<string> lines;
    {
        size_t pos = 0;
        while (pos <= out.size()) {
            size_t e = out.find('\n', pos);
            if (e == string::npos) e = out.size();
            string ln = out.substr(pos, e - pos);
            if (!ln.empty() && ln.back() == '\r') ln.pop_back();
            lines.push_back(ln);
            pos = e + 1;
            if (e == out.size()) break;
        }
    }
    while (!lines.empty() && lines.back().empty()) lines.pop_back();
    if (lines.size() != 12) finish(0, "must output exactly 12 lines");
    vector<vector<int>> clue(12, vector<int>(12, -1));
    int clues = 0, ones = 0;
    for (int i = 0; i < 12; i++) {
        if (lines[i].size() != 12) finish(0, "each line must have exactly 12 characters");
        for (int j = 0; j < 12; j++) {
            char c = lines[i][j];
            if (TPL[i][j] == ' ') {
                if (c != ' ') finish(0, "blank position must be a space");
            } else {
                int lo = mode == 1 ? 1 : 0;
                if (c < '0' + lo || c > '3') finish(0, "digit out of the allowed range");
                clue[i][j] = c - '0';
                clues++;
                if (c == '1') ones++;
            }
        }
    }
    if (clues != 56) finish(0, "internal: template mismatch");
    SlitherCounter S(12, 12, clue, 6);
    S.stateBudget = 1500000;
    S.timeBudget = 6.0;
    long long c = S.count();
    bool aborted = false;
    if (c < 0) { c = 6; aborted = true; }
    double u = ones / 56.0, P;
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
        else if (L <= 60.0) P = L;
        else P = min(100.0, 60.0 + log(44.8 / E));
    }
    fprintf(stderr, "solutions(capped)=%lld%s ones=%d maxstates=%zu\n", c, aborted ? " (aborted, assumed >=6)" : "", ones, S.maxStates);
    finish(P, "ok");
}
