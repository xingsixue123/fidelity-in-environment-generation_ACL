// Problem 247: reach B from A with operations (i<j): A_i <- A_j - 1, A_j <- A_i + 1 (minimize m).
#include "common.h"
#include <algorithm>
#include <cctype>
using namespace chk;

// Stored data (owner), used only if the reference file is missing: m_std per test, -1 for the
// impossible instances; identified by an FNV-1a hash of (N, A, B).
static unsigned long long hashInst(const std::vector<long long>& A, const std::vector<long long>& B) {
    unsigned long long h = 1469598103934665603ULL;
    auto mix = [&](long long v) { h ^= (unsigned long long)v; h *= 1099511628211ULL; };
    mix((long long)A.size());
    for (long long v : A) mix(v);
    for (long long v : B) mix(v);
    return h;
}
#include "fallback.h"  // static const unsigned long long FALLBACK[][2] = {{hash, m_std or -1}, ...}

int main(int argc, char** argv) {
    if (argc < 3) envError("usage: check <input> <output> [reference]");
    std::vector<std::string> in = readAllTokens(argv[1]);
    if (in.empty()) envError("cannot read input");
    long long N = std::atoll(in[0].c_str());
    if (N < 2 || (long long)in.size() < 1 + 2 * N) envError("input truncated");
    std::vector<long long> A((size_t)N), B((size_t)N);
    for (long long i = 0; i < N; i++) {
        A[(size_t)i] = std::atoll(in[(size_t)(1 + i)].c_str());
        B[(size_t)i] = std::atoll(in[(size_t)(1 + N + i)].c_str());
    }

    // Reference: a single token, either the stored operation count m_std or "No" for an
    // instance where the goal is unreachable.
    bool known = false, possible = true;
    long long mstd = -1;
    if (argc >= 4) {
        std::vector<std::string> ref = readAllTokens(argv[3], 1);
        if (!ref.empty()) {
            long long v;
            if (ref[0] == "No") { known = true; possible = false; }
            else if (parseIntStrict(ref[0], v) == 1 && v >= 0) { known = true; mstd = v; }
        }
    }
    if (!known) {
        unsigned long long h = hashInst(A, B);
        for (auto& e : FALLBACK)
            if (e[0] == h) {
                known = true;
                if ((long long)e[1] < 0) possible = false;
                else mstd = (long long)e[1];
            }
    }
    if (!known) envError("no reference data for this instance");

    TokenReader out;
    out.what = "output";
    out.openOutput(argv[2]);
    std::string t;
    if (!out.next(t)) reject("empty output");
    std::string low = t;
    for (char& c : low) c = (char)std::tolower((unsigned char)c);
    if (low == "no") {
        out.expectEnd();
        if (possible) reject("answered No, but the instance is solvable");
        finish(100.0, "OK: correct No");
    }
    if (low != "yes") reject("first token " + shown(t) + " is neither Yes nor No");
    if (!possible) reject("answered Yes on an unsolvable instance");

    long long m = readInt(out, "M");
    if (m < 0) reject("negative operation count");
    // Any m >= 2*m_std scores 0 regardless of validity; stop early instead of simulating
    // an unbounded sequence. (For m_std = 0 every positive m scores 0.)
    if (m > 0 && m >= 2 * mstd)
        finish(0.0, "operation count " + std::to_string(m) + " >= 2*m_std = " + std::to_string(2 * mstd) + " (0 points; sequence not checked)");
    std::vector<long long> cur = A;
    for (long long k = 0; k < m; k++) {
        long long i = readInt(out, "i_" + std::to_string(k + 1)), j = readInt(out, "j_" + std::to_string(k + 1));
        if (i < 1 || i >= j || j > N) reject("operation " + std::to_string(k + 1) + ": need 1 <= i < j <= N");
        long long ai = cur[(size_t)(i - 1)], aj = cur[(size_t)(j - 1)];
        cur[(size_t)(i - 1)] = aj - 1;
        cur[(size_t)(j - 1)] = ai + 1;
    }
    out.expectEnd();
    if (cur != B) reject("after " + std::to_string(m) + " operations A != B");

    double P;
    if (m == 0) P = 100.0;
    else {
        double L = 60.0 * std::max(0.0, (2.0 * (double)mstd - (double)m) / (double)mstd);
        P = logBand(L, (double)mstd / (double)m);
    }
    finish(P, "OK: m = " + std::to_string(m) + ", m_std = " + std::to_string(mstd));
}
