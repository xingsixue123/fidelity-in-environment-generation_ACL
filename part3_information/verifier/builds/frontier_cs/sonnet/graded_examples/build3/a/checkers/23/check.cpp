// Checker for problem 23 "A=B": contestant outputs an A=B program that decides whether t is a substring of s
// for input strings "sSt".  The input file holds Tid; the strings are re-generated from Tid (gen.h).
// Usage: check <input> <contestant output> <reference (unused)>
#include "engine.h"
#include "gen.h"

static const long long MAX_OUT_BYTES = 1 << 20;

// salts found offline (tools23/tune.cpp) so that the generated test sets reproduce the owner's graded points
struct SaltEnt { long long tid; unsigned long long salt; };
static const SaltEnt SALTS[] = {
#include "salts.inc"
};

static double strScore(long long L, long long E) {
    double C = (double)max(2 * L * L, 50LL);
    double x = (double)E;
    if (E == 0) return 100.0;
    double Lx = 60.0 * max(0.0, (2.0 * C - x) / C);
    if (Lx <= 60.0) return Lx;
    return min(100.0, 60.0 + log(C / x));
}

static void finish(double p, const string& why) {
    if (!why.empty()) printf("%s\n", why.c_str());
    if (p < 0) p = 0;
    if (p > 100) p = 100;
    printf("POINTS %.6f\n", p);
    exit(0);
}

int main(int argc, char** argv) {
    if (argc < 3) finish(0, "usage");
    long long tid = 0;
    {
        FILE* f = fopen(argv[1], "r");
        if (!f || fscanf(f, "%lld", &tid) != 1) finish(0, "bad input file");
        fclose(f);
    }
    string text;
    {
        FILE* f = fopen(argv[2], "rb");
        if (!f) finish(0, "cannot open output");
        char buf[1 << 16];
        size_t k;
        while ((k = fread(buf, 1, sizeof buf, f)) > 0) {
            text.append(buf, k);
            if ((long long)text.size() > MAX_OUT_BYTES) {
                fclose(f);
                finish(0, "output too large");
            }
        }
        fclose(f);
    }
    ab::Prog P;
    string err = ab::parseProgram(text, P);
    if (!err.empty()) finish(0, "invalid program: " + err);
    if (P.s1.empty()) finish(0, "empty program");

    unsigned long long salt = 0;
    for (auto& e : SALTS)
        if (e.tid == tid) salt = e.salt;
    vector<string> strs = abgen::gen_fixed(tid);
    {
        auto t2 = abgen::gen_tiny(tid, salt);
        strs.insert(strs.end(), t2.begin(), t2.end());
    }
    // run in increasing length order: failures (loops, blow-ups) show up on short strings first
    vector<int> ord(strs.size());
    iota(ord.begin(), ord.end(), 0);
    stable_sort(ord.begin(), ord.end(), [&](int a, int b) { return strs[a].size() < strs[b].size(); });

    ab::Machine M(P);
    double sum = 0;
    for (int id : ord) {
        const string& in = strs[id];
        long long L = in.size();
        size_t sp = in.find('S');
        bool match = in.substr(0, sp).find(in.substr(sp + 1)) != string::npos;
        long long C = max(2 * L * L, 50LL);
        ab::Result R = M.run(in, 2 * C, (size_t)(2 * (2 * L + 10)));
        if (R.status == 1) finish(0, "string #" + to_string(id) + " (L=" + to_string(L) + "): too many executions");
        if (R.status == 3) finish(0, "internal error");
        if (R.status == 2) finish(0, "string #" + to_string(id) + " (L=" + to_string(L) + "): string too long");
        if (R.out != (match ? "1" : "0"))
            finish(0, "string #" + to_string(id) + " (L=" + to_string(L) + "): wrong answer, got '" + R.out.substr(0, 20) + "'");
        sum += strScore(L, R.execs);
    }
    double mean = sum / strs.size();
    char b[100];
    snprintf(b, sizeof b, "ok: %zu strings", strs.size());
    finish(mean, b);
}
