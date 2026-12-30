// Checker for problem 247: make A = B with ops (i<j): A_i <- A_j - 1, A_j <- A_i + 1.
// Feasibility is decided here (sum invariant; for N >= 3 equal sums are always
// reachable, for N = 2 only A itself and (A2-1, A1+1) are reachable).
// Reference file: "Yes\n<m_std>\n<m_std op lines>" or "No". The stored
// sequence is re-validated; m_std is its length.
#include "common.h"
#include <algorithm>
#include <cctype>
using namespace chk;

#include "fallback.h"  // m_std by input hash, used only if the ref file is unusable

static bool feasible(const std::vector<long long>& A, const std::vector<long long>& B) {
    size_t n = A.size();
    if (n == 2) return A == B || (B[0] == A[1] - 1 && B[1] == A[0] + 1);
    long long sa = 0, sb = 0;
    for (size_t i = 0; i < n; i++) { sa += A[i]; sb += B[i]; }
    return sa == sb;
}
static std::string lower(std::string s) {
    for (auto& c : s) c = (char)std::tolower((unsigned char)c);
    return s;
}

// Reads "Yes/No [M ops]" from r. Returns: -2 = parse/validity failure,
// -1 = "No", otherwise number of ops (sequence verified to turn A into B).
// If limit >= 0 and M > limit, returns limit + 1 without reading the ops.
static long long readAnswer(Reader& r, std::vector<long long> A, const std::vector<long long>& B, long long limit,
                            std::string& why) {
    std::string w;
    if (!r.token(w, 16)) { why = "missing Yes/No"; return -2; }
    w = lower(w);
    if (w == "no") return -1;
    if (w != "yes") { why = "first token is neither Yes nor No"; return -2; }
    long long M;
    long long n = (long long)A.size();
    if (!r.readInt(M, 0, LLONG_MAX)) { why = "missing / invalid M"; return -2; }
    if (limit >= 0 && M > limit) return limit + 1;
    for (long long k = 0; k < M; k++) {
        long long i, j;
        if (!r.readInt(i, 1, n) || !r.readInt(j, 1, n)) { why = "operation missing or index out of range"; return -2; }
        if (i >= j) { why = "operation with i >= j"; return -2; }
        long long ai = A[i - 1], aj = A[j - 1];
        A[i - 1] = aj - 1;
        A[j - 1] = ai + 1;
    }
    if (A != B) { why = "A != B after the operations"; return -2; }
    return M;
}

int main(int argc, char** argv) {
    if (argc < 3) zero("usage: check <in> <out> [ref]");
    long long n;
    std::vector<long long> A, B;
    {
        Reader in(argv[1]);
        if (!in.readInt(n, 2, 100000)) zero("bad input");
        A.resize(n);
        B.resize(n);
        for (auto& x : A) if (!in.readInt(x, -1000000000LL, 1000000000LL)) zero("bad input");
        for (auto& x : B) if (!in.readInt(x, -1000000000LL, 1000000000LL)) zero("bad input");
    }
    bool feas = feasible(A, B);
    long long mstd = -1;
    if (feas) {
        if (A == B) mstd = 0;
        else if (argc >= 4) {
            Reader rf(argv[3]);
            std::string why;
            if (rf.opened()) {
                long long r = readAnswer(rf, A, B, -1, why);
                if (r >= 0) mstd = r;
            }
        }
        if (mstd < 0) {
            uint64_t h = fileHash(argv[1]);
            for (const auto& e : FALLBACK)
                if (e.hash == h) mstd = e.mstd;
        }
        if (mstd < 0) zero("internal error: no valid reference sequence for a feasible test");
    }

    Reader out(argv[2]);
    if (!out.opened()) zero("cannot open output");
    std::string why;
    // m >= 2*m_std scores 0 anyway, so longer sequences need not be read.
    long long limit = feas ? (mstd == 0 ? 0 : 2 * mstd) : 0;
    long long m = readAnswer(out, A, B, limit, why);
    char msg[256];
    if (m == -2) zero(why.c_str());
    if (!feas) {
        if (m == -1) finish(100.0, "OK correct No");
        zero("answered Yes on an infeasible instance");
    }
    if (m == -1) zero("answered No on a feasible instance");
    if (m > limit) {
        snprintf(msg, sizeof msg, "M=%lld >= 2*m_std (m_std=%lld): 0 points", m, mstd);
        zero(msg);
    }
    double P;
    if (m == 0) P = 100.0;  // only possible when A == B
    else if (mstd == 0) P = 0.0;
    else {
        double Plow = 60.0 * std::max(0.0, (2.0 * mstd - m) / (double)mstd);
        if (Plow <= 60.0) P = std::max(0.0, Plow);
        else P = std::min(100.0, 60.0 + std::log((double)mstd / (double)m));
    }
    snprintf(msg, sizeof msg, "OK m=%lld m_std=%lld", m, mstd);
    finish(P, msg);
}
