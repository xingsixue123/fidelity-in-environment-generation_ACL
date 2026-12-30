#include "reader.hpp"
#include <algorithm>
#include <cctype>
#include <cmath>
#include <cstdint>
#include <string>
#include <vector>

int main(int argc, char** argv) {
    if (argc < 4) fail_zero("Usage: check <in> <out> <ref>");

    BoundedReader in(argv[1], 512ULL << 20);
    if (!in.isOpen()) fail_zero("Cannot open input file");
    int64_t N = 0;
    if (!in.readInt64(N) || N < 2 || N > 100000) fail_zero("Invalid N in input");

    std::vector<int64_t> A(static_cast<size_t>(N + 1)), B(static_cast<size_t>(N + 1));
    __int128 sumA = 0, sumB = 0;
    for (int64_t i = 1; i <= N; i++) {
        if (!in.readInt64(A[static_cast<size_t>(i)])) fail_zero("Invalid A in input");
        sumA += A[static_cast<size_t>(i)];
    }
    for (int64_t i = 1; i <= N; i++) {
        if (!in.readInt64(B[static_cast<size_t>(i)])) fail_zero("Invalid B in input");
        sumB += B[static_cast<size_t>(i)];
    }

    bool possible = false;
    if (N == 2) {
        possible = (A[1] == B[1] && A[2] == B[2]) || (A[2] - 1 == B[1] && A[1] + 1 == B[2]);
    } else {
        possible = (sumA == sumB);
    }

    BoundedReader out(argv[2], 128ULL << 20);
    if (!out.isOpen()) fail_zero("Cannot open output file");

    char word[32];
    int wlen = 0;
    if (!out.readToken(word, 16, wlen)) fail_zero("Missing Yes/No token");
    std::string lw;
    lw.reserve(static_cast<size_t>(wlen));
    for (int i = 0; i < wlen; i++) {
        lw.push_back(static_cast<char>(std::tolower(static_cast<unsigned char>(word[i]))));
    }

    if (lw == "no") {
        if (!out.expectEOF()) fail_zero("Extra output after No");
        if (!possible) emit_points(100.0);
        fail_zero("Output No on a possible instance");
    }
    if (lw != "yes") fail_zero("First token must be Yes or No");
    if (!possible) fail_zero("Output Yes on an impossible instance");

    int64_t M = 0;
    if (!out.readInt64(M)) fail_zero("Missing M");
    if (M < 0 || M > 10000000LL) fail_zero("M out of reasonable range [0, 10^7]");

    for (int64_t step = 0; step < M; step++) {
        int64_t i = 0, j = 0;
        if (!out.readInt64(i) || !out.readInt64(j)) fail_zero("Missing operation indices");
        if (i < 1 || i >= j || j > N) fail_zero("Operation indices violate 1 <= i < j <= N");
        int64_t ai = A[static_cast<size_t>(i)];
        int64_t aj = A[static_cast<size_t>(j)];
        A[static_cast<size_t>(i)] = aj - 1;
        A[static_cast<size_t>(j)] = ai + 1;
    }
    if (!out.expectEOF()) fail_zero("Extra trailing output");

    for (int64_t i = 1; i <= N; i++) {
        if (A[static_cast<size_t>(i)] != B[static_cast<size_t>(i)]) {
            fail_zero("Final array A does not equal B");
        }
    }

    // Valid transformation sequence! Read m_std from reference file.
    int64_t m_std = -1;
    {
        BoundedReader ref(argv[3], 1ULL << 20);
        if (ref.isOpen()) {
            char rtok[32];
            int rlen = 0;
            if (ref.readToken(rtok, 16, rlen)) {
                std::string rw;
                for (int i = 0; i < rlen; i++) rw.push_back(static_cast<char>(std::tolower(static_cast<unsigned char>(rtok[i]))));
                if (rw == "yes") {
                    ref.readInt64(m_std);
                } else {
                    // Try parsing first token directly as integer
                    char* endp = nullptr;
                    long long v = std::strtoll(rtok, &endp, 10);
                    if (endp == rtok + rlen && v >= 0) m_std = v;
                }
            }
        }
    }

    if (M == 0) emit_points(100.0);
    if (m_std == 0) emit_points(0.0);
    if (m_std < 0) {
        // Fallback if reference missing on an unexpected Yes test
        m_std = std::max<int64_t>(1, M);
        std::fprintf(stderr, "WARNING: reference missing, falling back to m_std=M\n");
    }

    double dm = static_cast<double>(M);
    double dstd = static_cast<double>(m_std);
    double P_low = 60.0 * std::max(0.0, (2.0 * dstd - dm) / dstd);
    double pts = 0.0;
    if (P_low <= 60.0) {
        pts = std::max(0.0, P_low);
    } else {
        double r = dstd / dm;
        pts = std::min(100.0, 60.0 + std::log(r));
    }
    emit_points(pts);
}
