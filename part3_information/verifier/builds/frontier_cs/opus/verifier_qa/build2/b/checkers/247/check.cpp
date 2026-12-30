// Checker for problem 247: (A_i, A_j) <- (A_j - 1, A_i + 1) operations to turn A into B.
#include "checklib.h"

using namespace chk;

static unsigned long long fnv(const std::vector<long long> &v) {
    unsigned long long h = 1469598103934665603ULL;
    for (long long x : v) {
        std::string s = std::to_string(x) + " ";
        for (char c : s) {
            h ^= (unsigned char)c;
            h *= 1099511628211ULL;
        }
    }
    return h;
}

// Stored references keyed by an FNV-1a hash of the input integers (fallback when the reference
// file is unavailable).  Value -1 means "impossible instance".
#include "stored247.h"

int main(int argc, char **argv) {
    usageCheck(argc);
    Reader in(argv[1]);
    long long N;
    if (!in.readLooseInt(N) || N < 2 || N > 1000000) finish(0.0, "bad test input");
    std::vector<long long> A(N), B(N), all;
    all.push_back(N);
    for (auto &v : A) {
        if (!in.readLooseInt(v)) finish(0.0, "bad test input (A)");
        all.push_back(v);
    }
    for (auto &v : B) {
        if (!in.readLooseInt(v)) finish(0.0, "bad test input (B)");
        all.push_back(v);
    }

    // Reference: "MSTD <m>" for a solvable instance or "IMPOSSIBLE" (no MSTD line).
    long long mstd = -2;  // -2 unknown, -1 impossible
    {
        std::string ref = slurp(argc > 3 ? argv[3] : nullptr), v;
        if (refValue(ref, "MSTD", v))
            mstd = std::atoll(v.c_str());
        else if (ref.find("IMPOSSIBLE") != std::string::npos)
            mstd = -1;
        if (mstd < -1 || (mstd == -2)) {
            unsigned long long h = fnv(all);
            for (auto &e : STORED247)
                if (e.hash == h) mstd = e.mstd;
        }
        if (mstd == -2) finish(0.0, "no reference known for this test (checker misconfigured)");
    }

    Reader out(argv[2]);
    checkOutputFile(out);
    std::string w;
    if (out.readWord(w, 8) != TOK_OK) reject("first token must be Yes or No");
    for (auto &c : w) c = (char)std::tolower((unsigned char)c);
    if (w == "no") {
        if (!out.atEOF()) reject("extra content after No");
        if (mstd == -1) finish(100.0, "OK: correct No on an impossible instance");
        reject("answered No, but the instance is solvable");
    }
    if (w != "yes") reject("first token must be Yes or No");
    if (mstd == -1) reject("answered Yes on an impossible instance");

    long long m;
    if (out.readInt(m, 0, 4000000000000000000LL) != TOK_OK) reject("missing or invalid operation count M");
    // With m >= 2*m_std (and m_std > 0) the score is 0 whether or not the sequence is valid.
    if (mstd > 0 && m >= 2 * mstd)
        finish(0.0, fmt("M=%lld >= 2*m_std=%lld: score is 0 regardless of validity", m, 2 * mstd));
    if (mstd == 0 && m > 0) finish(0.0, "m_std=0 and a positive operation count: 0 points");
    for (long long k = 0; k < m; ++k) {
        long long i, j;
        if (out.readInt(i, 1, N) != TOK_OK || out.readInt(j, 1, N) != TOK_OK)
            reject(fmt("operation %lld: missing or out-of-range indices", k + 1));
        if (!(i < j)) reject(fmt("operation %lld: need i < j", k + 1));
        long long ai = A[i - 1], aj = A[j - 1];
        A[i - 1] = aj - 1;
        A[j - 1] = ai + 1;
    }
    if (!out.atEOF()) reject("extra content after the M operations");
    if (A != B) reject("A does not equal B after the operations");

    double P;
    if (m == 0)
        P = 100.0;
    else {
        double low = 60.0 * std::max(0.0, (2.0 * mstd - m) / (double)mstd);
        P = bandScore(low, (double)mstd / (double)m);
    }
    finish(P, fmt("OK: M=%lld m_std=%lld", m, mstd));
}
