// Checker for problem 23 (A=B substring program).
// The owner's string generator is not available; gen.h deterministically generates a set of
// input strings from Tid (see DECISIONS.md).  Any failing string (wrong answer, execution limit
// 2*max(2L^2,50), length limit 2*(2L+10)) makes the whole file score 0; otherwise the file score
// is the mean of the per-string scores.
#include "common.h"
#include "abeval.h"
#include "gen.h"
using namespace chk;

int main(int argc, char **argv) {
    if (argc < 3) finish(0, "usage: check <in> <out> [ref]");
    Reader in, out;
    if (!in.open(argv[1])) finish(0, "cannot open input");
    long long tid = readInt(in, 0, 4000000000LL, "Tid");
    if (!out.open(argv[2])) fail("cannot open contestant output");

    std::vector<ab::Instr> prog;
    std::string line;
    long long lineNo = 0;
    while (true) {
        bool tooLong = false;
        if (!out.readLine(line, 200, &tooLong)) break;
        lineNo++;
        if (tooLong) fail("program line " + std::to_string(lineNo) + " is too long");
        size_t lo = 0, hi = line.size();
        while (lo < hi && Reader::isSpace((unsigned char)line[lo])) lo++;
        while (hi > lo && Reader::isSpace((unsigned char)line[hi - 1])) hi--;
        if (lo == hi) continue;  // blank lines are ignored
        std::string t = line.substr(lo, hi - lo);
        ab::Instr ins;
        std::string err = ab::parseLine(t, ins);
        if (!err.empty()) fail("program line " + std::to_string(lineNo) + ": " + err);
        prog.push_back(ins);
        if (prog.size() > 1000) fail("program has more than 1000 instructions");
    }

    std::vector<abgen::Case> cases = abgen::generate(tid);
    ab::Machine M(prog);
    double sum = 0;
    long long maxE = 0;
    for (size_t i = 0; i < cases.size(); i++) {
        const std::string &s = cases[i].input;
        long long L = (long long)s.size();
        long long C = std::max(2 * L * L, 50LL);
        ab::Result r = M.run(s, 2 * C, (size_t)(2 * (2 * L + 10)));
        std::string shown = s.size() > 60 ? s.substr(0, 60) + "..." : s;
        if (r.status == 1) fail("string #" + std::to_string(i + 1) + " (" + shown + "): execution limit exceeded");
        if (r.status == 2) fail("string #" + std::to_string(i + 1) + " (" + shown + "): string length limit exceeded");
        if (r.status != 0) fail("internal interpreter error");
        std::string expect(1, (char)('0' + cases[i].answer));
        if (r.output != expect)
            fail("string #" + std::to_string(i + 1) + " (" + shown + "): expected " + expect + ", got '" +
                 (r.output.size() > 20 ? r.output.substr(0, 20) + "..." : r.output) + "'");
        double E = (double)r.execs;
        double Lx = 60.0 * std::max(0.0, (2.0 * C - E) / C);
        double P;
        if (r.execs == 0) P = 100;
        else if (Lx <= 60) P = Lx;
        else P = std::min(100.0, 60 + std::log((double)C / E));
        sum += P;
        maxE = std::max(maxE, r.execs);
    }
    double mean = cases.empty() ? 0 : sum / cases.size();
    finish(mean, "OK " + std::to_string(cases.size()) + " strings, " + std::to_string(prog.size()) +
                     " instructions, max executions " + std::to_string(maxE));
}
