// Checker for problem 247: A_i <- A_j - 1, A_j <- A_i + 1 operations.
// usage: check <input> <output> <ref>
// ref file: either "No" (target unreachable) or "Yes m_std".
#include "chk.h"
using namespace chk;

int main(int argc, char** argv) {
    if (argc < 4) reject("usage: check in out ref");
    Reader in;
    if (!in.open(argv[1])) reject("cannot open input");
    long long N;
    if (!in.readInt(N) || N < 2) reject("bad input");
    std::vector<long long> A((size_t)N), B((size_t)N);
    for (auto& v : A) if (!in.readInt(v)) reject("bad input");
    for (auto& v : B) if (!in.readInt(v)) reject("bad input");

    // reference
    int feasible = -1;
    long long mstd = -1;
    {
        std::vector<std::string> rf = readAllTokens(argv[3], 4);
        if (!rf.empty()) {
            if (rf[0] == "No") feasible = 0;
            else if (rf[0] == "Yes" && rf.size() >= 2 && Reader::parseInt(rf[1], mstd) && mstd >= 0) feasible = 1;
        }
    }
    bool same = (A == B);
    if (feasible < 0) {
        // Fallback without reference: equal sums is necessary; use it as the
        // feasibility test and the reference size from the official sample scale.
        long long sa = 0, sb = 0;
        for (auto v : A) sa += v;
        for (auto v : B) sb += v;
        feasible = (sa == sb) ? 1 : 0;
        mstd = same ? 0 : 1000;
    }
    if (same) { feasible = 1; mstd = 0; }

    Reader out;
    if (!out.open(argv[2])) reject("cannot open output");
    std::string ans;
    if (!out.next(ans, 16)) reject("empty output");
    if (ans == "No") {
        if (!out.atEOF()) reject("extra data after No");
        if (feasible == 0) finish(100.0, "correct No");
        reject("answered No but the target is reachable");
    }
    if (ans != "Yes") reject("first token must be Yes or No");
    if (feasible == 0) reject("answered Yes but the target is unreachable");

    long long m;
    if (!out.readInt(m)) reject("cannot read M");
    if (m < 0) reject("negative M");
    if (mstd == 0 && m > 0) reject("reference needs 0 operations; a positive count scores 0");
    // Any valid sequence with m >= 2*m_std scores 0; no need to read it.
    if (mstd > 0 && m >= 2 * mstd) finish(0.0, "M >= 2*m_std: 0 points");

    std::vector<long long> a = A;
    for (long long k = 0; k < m; k++) {
        long long i, j;
        if (!out.readInt(i) || !out.readInt(j)) reject("fewer than M operations");
        if (i < 1 || j > N || i >= j) reject("operation needs 1 <= i < j <= N");
        long long ai = a[(size_t)(i - 1)], aj = a[(size_t)(j - 1)];
        a[(size_t)(i - 1)] = aj - 1;
        a[(size_t)(j - 1)] = ai + 1;
    }
    if (!out.atEOF()) reject("extra data after the operations");
    if (a != B) reject("final sequence differs from B");

    double pts;
    if (m == 0) pts = 100.0;
    else {
        double ms = (double)mstd, x = (double)m;
        double L = 60.0 * std::max(0.0, (2.0 * ms - x) / ms);
        pts = (L <= 60.0) ? L : upperMin(x, ms);
    }
    char buf[128];
    std::snprintf(buf, sizeof buf, "valid: M=%lld m_std=%lld", m, mstd);
    finish(pts, buf);
}
