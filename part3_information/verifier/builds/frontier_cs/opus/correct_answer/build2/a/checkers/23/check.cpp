// Checker for problem 23 (A=B substring program).
#include "chk.h"
#include "abvm.h"
#include "gen.h"
using namespace chk;

int main(int argc, char** argv) {
    if (argc < 3) finish(0, "usage: check in out [ref]");
    Reader in(argv[1]);
    long long tid;
    if (!in.readInt(tid, 0, 4000000000LL)) finish(0, "bad input");
    FILE* f = fopen(argv[2], "rb");
    if (!f) fail("cannot open output");
    std::string text; char buf[4096]; size_t got;
    while ((got = fread(buf, 1, sizeof buf, f)) > 0) { text.append(buf, got); if (text.size() > 200000) { fclose(f); fail("program text too large"); } }
    fclose(f);
    std::vector<abvm::Instr> prog;
    std::string err = abvm::parseProgram(text, prog);
    if (!err.empty()) fail("invalid program: " + err);

    abvm::Machine M(prog);
    auto cases = abgen::generate(tid);
    double total = 0;
    std::string detail;
    for (size_t i = 0; i < cases.size(); i++) {
        const auto& cs = cases[i];
        long long l = (long long)cs.input.size();
        long long C = std::max(2 * l * l, 50LL);
        long long stepLimit = 2 * C;
        int lenLimit = (int)(2 * (2 * l + 10));
        auto r = M.run(cs.input, stepLimit, lenLimit);
        std::string tag = "string " + std::to_string(i + 1) + " (L=" + std::to_string(l) + ")";
        if (!r.ok) fail(tag + ": " + r.err);
        std::string expect = cs.answer ? "1" : "0";
        if (r.output != expect) fail(tag + ": wrong output (expected " + expect + ")");
        double x = (double)r.steps;
        double L = 60.0 * std::max(0.0, (2.0 * C - x) / (double)C);
        double p = scoreMin(x, (double)C, L);
        total += p;
        detail += " E" + std::to_string(i + 1) + "=" + std::to_string(r.steps) + "/" + std::to_string(C);
    }
    finish(total / cases.size(), "OK" + detail);
}
