// Checker for problem 247 (A_i <- A_j - 1, A_j <- A_i + 1 operations).
// Usage: check <input> <contestant output> <reference file>
// Reference file: m_std (integer) for feasible cases, or "No" for infeasible
// ones.  Feasibility is always recomputed here: for N >= 3 the target is
// reachable iff sum(A) == sum(B) (any transposition takes 3 operations, any unit
// transfer one more); for N = 2 only A itself and (A2-1, A1+1) are reachable.
#include <algorithm>
#include <array>
#include <climits>
#include <cmath>
#include <cstdlib>
#include <deque>
#include <map>
#include <vector>

#include "chk.h"
using namespace chk;

static bool feasible(const std::vector<long long>& A, const std::vector<long long>& B) {
    size_t n = A.size();
    if (A == B) return true;
    long long sa = 0, sb = 0;
    for (size_t i = 0; i < n; ++i) sa += A[i], sb += B[i];
    if (sa != sb) return false;
    if (n == 1) return false;
    if (n == 2) return B[0] == A[1] - 1 && B[1] == A[0] + 1;
    return true;
}

// Fallback reference (only used when no reference file is available): the op
// count of a simple deterministic construction (fix positions left to right
// by bringing a token of value B_i+1 next to it, BFS on the last three).
static long long constructiveCount(std::vector<long long> A, const std::vector<long long>& B) {
    int n = static_cast<int>(A.size());
    long long cnt = 0;
    auto op = [&](int i, int j) {
        long long ai = A[i], aj = A[j];
        A[i] = aj - 1;
        A[j] = ai + 1;
        ++cnt;
    };
    if (A == B) return 0;
    if (n <= 2) return 1;
    for (int i = 0; i + 3 < n; ++i) {
        if (A[i] == B[i]) continue;
        long long t = B[i] + 1;
        int best = -1;
        long long bc = LLONG_MAX;
        for (int p = i + 1; p < n; ++p) {
            long long d = t - A[p], c;
            if (d >= 0) {
                long long r = std::min<long long>(d, n - 1 - p);
                c = r + 3 * (d - r);
            } else {
                long long l = std::min<long long>(-d, p - (i + 1));
                c = l + 3 * (-d - l);
            }
            if (c < bc) bc = c, best = p;
        }
        int p = best;
        long long d = t - A[p];
        while (d > 0) {
            if (p + 1 <= n - 1) op(p, p + 1), ++p;
            else op(p - 2, p), op(p - 2, p - 1), op(p - 1, p);
            --d;
        }
        while (d < 0) {
            if (p - 1 >= i + 1) op(p - 1, p), --p;
            else op(p, p + 2), op(p + 1, p + 2), op(p, p + 1);
            ++d;
        }
        op(i, p);
    }
    int a = n - 3;
    std::array<long long, 3> s = {A[a], A[a + 1], A[a + 2]}, g = {B[a], B[a + 1], B[a + 2]};
    std::map<std::array<long long, 3>, int> dist;
    std::deque<std::array<long long, 3>> q;
    dist[s] = 0;
    q.push_back(s);
    const int pi[3] = {0, 0, 1}, pj[3] = {1, 2, 2};
    while (!q.empty() && !dist.count(g) && dist.size() < 3000000) {
        auto u = q.front();
        q.pop_front();
        for (int k = 0; k < 3; ++k) {
            auto v = u;
            v[pi[k]] = u[pj[k]] - 1;
            v[pj[k]] = u[pi[k]] + 1;
            if (!dist.count(v)) dist[v] = dist[u] + 1, q.push_back(v);
        }
    }
    return cnt + (dist.count(g) ? dist[g] : 0);
}

int main(int argc, char** argv) {
    if (argc < 3) finish(0, "usage: check <in> <out> [ref]");
    Reader in(argv[1]);
    long long n = needInt(in, 1, 1000000, "N (input)");
    std::vector<long long> A(static_cast<size_t>(n)), B(static_cast<size_t>(n));
    for (auto& v : A) v = needInt(in, -1000000000, 1000000000, "A_i (input)");
    for (auto& v : B) v = needInt(in, -1000000000, 1000000000, "B_i (input)");
    bool possible = feasible(A, B);

    long long mstd = -1;
    if (argc >= 4) {
        Reader rf(argv[3]);
        std::string t;
        long long v;
        if (rf.ok() && rf.next(t) && parseInt(t, 0, 1000000000, v)) mstd = v;
    }
    if (possible && mstd < 0) mstd = constructiveCount(A, B);

    Reader out(argv[2]);
    if (!out.ok()) reject("cannot open output");
    std::string ans;
    if (!out.next(ans)) reject("empty output");
    if (ans == "No") {
        needEof(out);
        if (possible) reject("answered No, but the transformation is possible");
        finish(100, "correct: No");
    }
    if (ans != "Yes") reject("first token must be Yes or No");
    if (!possible) reject("answered Yes, but the transformation is impossible");
    long long M = needInt(out, 0, 1000000000, "M");
    // Anything with M >= 2*m_std earns 0 points; this also bounds the work.
    if (mstd == 0 ? M > 0 : M >= 2 * mstd) {
        char b[128];
        std::snprintf(b, sizeof b, "M=%lld operations earns 0 points (m_std=%lld)", M, mstd);
        reject(b);
    }
    std::vector<long long> C = A;
    for (long long k = 0; k < M; ++k) {
        long long i = needInt(out, 1, n, "i");
        long long j = needInt(out, 1, n, "j");
        if (i >= j) {
            char b[96];
            std::snprintf(b, sizeof b, "operation %lld: need i < j, got (%lld, %lld)", k + 1, i, j);
            reject(b);
        }
        long long ai = C[i - 1], aj = C[j - 1];
        C[i - 1] = aj - 1;
        C[j - 1] = ai + 1;
    }
    needEof(out);
    if (C != B) reject("after the operations A != B");

    char msg[128];
    std::snprintf(msg, sizeof msg, "valid: M=%lld, m_std=%lld", M, mstd);
    if (M == 0) finish(100, msg);
    double dm = static_cast<double>(M), ds = static_cast<double>(mstd);
    double low = 60.0 * std::max(0.0, (2.0 * ds - dm) / ds);
    finish(bandScore(low, ds / dm), msg);
}
