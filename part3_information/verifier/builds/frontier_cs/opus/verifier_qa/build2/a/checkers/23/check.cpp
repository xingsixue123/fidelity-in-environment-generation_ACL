// Checker for problem 23 (A=B substring test).
// Usage: check <input file> <contestant output> <reference file (unused)>
#include "abb.h"
#include <cstdio>
#include <cstdlib>
#include <string>
#include <vector>

static void finish(double p, const char* msg) {
    if (msg && *msg) printf("%s\n", msg);
    if (!(p == p) || p < 0) p = 0;
    if (p > 100) p = 100;
    printf("POINTS %.6f\n", p);
    fflush(stdout);
    exit(0);
}

int main(int argc, char** argv) {
    if (argc < 3) { printf("usage: check in out [ref]\n"); finish(0, "bad arguments"); }
    // ---- input: Tid
    unsigned long long tid = 0;
    {
        FILE* f = fopen(argv[1], "rb");
        if (!f) finish(0, "cannot open input");
        char buf[256]; size_t n = fread(buf, 1, sizeof(buf) - 1, f); buf[n] = 0; fclose(f);
        char* p = buf; while (*p && (*p < '0' || *p > '9')) p++;
        if (!*p) finish(0, "input has no Tid");
        tid = strtoull(p, nullptr, 10);
    }
    // ---- contestant program (anything beyond 1 MiB cannot be a valid <=1000-line program)
    std::string text;
    {
        FILE* f = fopen(argv[2], "rb");
        if (!f) finish(0, "cannot open contestant output");
        const size_t CAP = 1 << 20;
        text.resize(CAP + 1);
        size_t n = fread(&text[0], 1, CAP + 1, f); fclose(f);
        if (n > CAP) finish(0, "invalid program: output too large");
        text.resize(n);
    }
    std::vector<abb::Instr> prog; std::string err;
    if (!abb::parseProgram(text, prog, err)) { std::string m = "invalid program: " + err; finish(0, m.c_str()); }

    abb::Machine M; M.load(prog);
    int fam = abb::familyOf(tid);
    double sum = 0; long long cnt = 0; long long totalE = 0;
    std::string out; long long E;
    auto runOne = [&](const std::string& s, const std::string& t) {
        std::string in = s + "S" + t;
        long long L = (long long)in.size();
        long long C = std::max<long long>(2 * L * L, 50);
        int maxLen = (int)(2 * (2 * L + 10));
        char expect = (s.find(t) != std::string::npos) ? '1' : '0';
        abb::Status st = M.run(in, 2 * C, maxLen, out, E);
        char msg[600];
        if (st == abb::TOO_MANY) { snprintf(msg, sizeof msg, "fail on string #%lld (%.200s): more than %lld executions", cnt + 1, in.c_str(), 2 * C); finish(0, msg); }
        if (st == abb::TOO_LONG) { snprintf(msg, sizeof msg, "fail on string #%lld (%.200s): string longer than %d after execution %lld", cnt + 1, in.c_str(), maxLen, E); finish(0, msg); }
        if (!(out.size() == 1 && out[0] == expect)) {
            snprintf(msg, sizeof msg, "fail on string #%lld (%.200s): expected %c, got \"%.40s\"%s", cnt + 1, in.c_str(), expect, out.c_str(), out.size() > 40 ? "..." : "");
            finish(0, msg);
        }
        sum += abb::stringScore(E, C); cnt++; totalE += E;
    };
    if (fam <= 6) {
        std::vector<abb::Pair> ps; abb::smallFamily(fam, tid / 100, ps);
        for (auto& pr : ps) runOne(pr.s, pr.t);
    } else {
        long long lo, hi; abb::blockRange(fam, lo, hi);
        std::vector<std::string> ex(abb::EX_COUNT);
        for (int i = 0; i < abb::EX_COUNT; i++) ex[i] = abb::exString(i);
        for (long long p = lo; p < hi; p++) runOne(ex[p / abb::EX_COUNT], ex[p % abb::EX_COUNT]);
    }
    char msg[200];
    snprintf(msg, sizeof msg, "family %d: %lld strings passed, %d instructions, total executions %lld", fam, cnt, (int)prog.size(), totalE);
    finish(cnt ? sum / cnt : 0, msg);
}
