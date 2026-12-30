#include "safe_io.h"

#include <algorithm>
#include <cctype>
#include <cmath>
#include <cstdint>
#include <string>
#include <vector>

int main(int argc, char** argv) {
    if (argc < 3) finish_points(0.0, "usage: checker <in> <out> [ref]");

    SafeReader in(argv[1]);
    if (!in.ok()) finish_points(0.0, "failed to open input");

    int64_t N = 0;
    if (!in.read_i64(N) || N < 2 || N > 100000) {
        finish_points(0.0, "invalid N in input");
    }
    std::vector<int64_t> A(static_cast<size_t>(N) + 1), B(static_cast<size_t>(N) + 1);
    int64_t sumA = 0, sumB = 0;
    for (int64_t i = 1; i <= N; i++) {
        if (!in.read_i64(A[static_cast<size_t>(i)])) finish_points(0.0, "invalid A");
        sumA += A[static_cast<size_t>(i)];
    }
    for (int64_t i = 1; i <= N; i++) {
        if (!in.read_i64(B[static_cast<size_t>(i)])) finish_points(0.0, "invalid B");
        sumB += B[static_cast<size_t>(i)];
    }

    // Exact mathematical feasibility:
    // For N == 2: only (A1, A2) and (A2 - 1, A1 + 1) are reachable.
    // For N >= 3: reachable iff sum(A) == sum(B).
    bool equal_init = true;
    for (int64_t i = 1; i <= N; i++) {
        if (A[static_cast<size_t>(i)] != B[static_cast<size_t>(i)]) {
            equal_init = false;
            break;
        }
    }
    bool feasible = false;
    if (N == 2) {
        feasible = equal_init || (A[2] - 1 == B[1] && A[1] + 1 == B[2]);
    } else {
        feasible = (sumA == sumB);
    }

    SafeReader out(argv[2]);
    if (!out.ok()) finish_points(0.0, "failed to open output");

    std::string verdict;
    if (!out.read_token(verdict, 16)) finish_points(0.0, "missing Yes/No");
    for (char& ch : verdict) {
        ch = static_cast<char>(std::tolower(static_cast<unsigned char>(ch)));
    }

    if (verdict == "no") {
        if (!out.expect_eof()) finish_points(0.0, "extra trailing tokens after No");
        if (!feasible) finish_points(100.0);
        else finish_points(0.0, "output No for feasible instance");
    } else if (verdict != "yes") {
        finish_points(0.0, "first token must be Yes or No");
    }

    // Contestant answered Yes
    if (!feasible) {
        finish_points(0.0, "output Yes for infeasible instance");
    }

    int64_t M = 0;
    if (!out.read_i64(M)) finish_points(0.0, "missing M");
    if (M < 0) finish_points(0.0, "negative M");

    // Read reference m_std
    double m_std = -1.0;
    if (argc >= 4) {
        SafeReader ref(argv[3]);
        if (ref.ok()) {
            double tmp = -1.0;
            if (ref.read_double(tmp) && tmp >= 0.0) {
                m_std = tmp;
            }
        }
    }
    if (equal_init) {
        m_std = 0.0;
    } else if (m_std < 0.0) {
        if (N == 2) m_std = 1.0;
        else m_std = 100.0; // emergency fallback
    }

    // Safety cap against adversarial huge M (note any M >= 2*m_std already scores 0)
    if (M > 5000000) {
        finish_points(0.0, "M exceeds safe simulation cap and earns 0");
    }

    for (int64_t step = 0; step < M; step++) {
        int64_t i = 0, j = 0;
        if (!out.read_i64(i) || !out.read_i64(j)) {
            finish_points(0.0, "unexpected EOF reading operation");
        }
        if (i < 1 || i >= j || j > N) {
            finish_points(0.0, "invalid indices (require 1 <= i < j <= N)");
        }
        int64_t ai = A[static_cast<size_t>(i)];
        int64_t aj = A[static_cast<size_t>(j)];
        A[static_cast<size_t>(i)] = aj - 1;
        A[static_cast<size_t>(j)] = ai + 1;
    }
    if (!out.expect_eof()) {
        finish_points(0.0, "extra trailing tokens");
    }

    for (int64_t i = 1; i <= N; i++) {
        if (A[static_cast<size_t>(i)] != B[static_cast<size_t>(i)]) {
            finish_points(0.0, "final sequence does not match B");
        }
    }

    // Scoring
    if (m_std == 0.0) {
        if (M == 0) finish_points(100.0);
        else finish_points(0.0);
    }
    if (M == 0) {
        finish_points(100.0);
    }

    double dm = static_cast<double>(M);
    double p_low = 60.0 * std::max(0.0, (2.0 * m_std - dm) / m_std);
    double P = 0.0;
    if (p_low <= 60.0) {
        P = std::max(0.0, p_low);
    } else {
        double r = m_std / dm;
        P = std::min(100.0, 60.0 + std::log(r));
    }
    finish_points(P);
    return 0;
}
