// Problem 247: A_i <- A_j - 1, A_j <- A_i + 1 operations to turn A into B.
#include "common.h"
using namespace std;

static bool ieq(const char* s, size_t n, const char* w) {
    if (strlen(w) != n) return false;
    for (size_t i = 0; i < n; i++)
        if (tolower((unsigned char)s[i]) != w[i]) return false;
    return true;
}
static uint64_t fnv(const vector<long long>& v) {
    uint64_t h = 1469598103934665603ULL;
    for (long long x : v) { h ^= (uint64_t)x; h *= 1099511628211ULL; }
    return h;
}

int main(int argc, char** argv) {
    if (argc < 3) finish(0, "usage");
    FileTokens in;
    long long N;
    if (!in.load(argv[1]) || !in.ll(N) || N < 2) finish(0, "bad input file");
    vector<long long> A((size_t)N), B((size_t)N);
    for (auto& v : A) if (!in.ll(v)) finish(0, "bad input file");
    for (auto& v : B) if (!in.ll(v)) finish(0, "bad input file");

    // reference: m_std (>=0) or impossible
    long long mstd = -2;                // -2 unknown, -1 impossible
    if (argc >= 4) {
        FileTokens ref;
        std::string w;
        if (ref.load(argv[3]) && ref.word(w)) {
            if (w == "IMPOSSIBLE") mstd = -1;
            else {
                char* e;
                long long v = strtoll(w.c_str(), &e, 10);
                if (*e == 0 && v >= 0) mstd = v;
            }
        }
    }
    if (mstd == -2) {
        // fallback when no usable reference file is supplied: table keyed by (N, hash of A and B)
        static const std::map<std::pair<long long, uint64_t>, long long> T = {
        {{100, 4966116641060458827ULL}, 649},   // test 1
        {{100, 9563380187831165243ULL}, 913},   // test 2
        {{100, 635280816447918877ULL}, 1074},   // test 3
        {{100, 16597583906865827977ULL}, 1255},   // test 4
        {{100, 5663383449453380385ULL}, 1228},   // test 5
        {{100, 10426992641803676905ULL}, 1105},   // test 6
        {{100, 9950490787456199305ULL}, 805},   // test 7
        {{100, 4473956669442287841ULL}, 1024},   // test 8
        {{100, 15619689330353011957ULL}, 1104},   // test 9
        {{100, 18256622022858497857ULL}, 982},   // test 10
        {{100, 15799195475848466753ULL}, -1},   // test 11
        {{100, 10799435562030079978ULL}, -1},   // test 12
        {{100, 7865224393201173831ULL}, -1},   // test 13
        {{100, 13550322218798264682ULL}, -1},   // test 14
        {{100, 16552586806501401364ULL}, -1},   // test 15
        {{100, 11338286281027093931ULL}, 147},   // test 16
        {{20, 12325148063203463299ULL}, 503},   // test 17
        {{8, 1292691427400016949ULL}, 18},   // test 18
        {{5, 1536249147673349403ULL}, 43},   // test 19
        {{93, 17430410895397541055ULL}, 2944},   // test 20
        };
        vector<long long> AB = A;
        AB.insert(AB.end(), B.begin(), B.end());
        auto it = T.find({N, fnv(AB)});
        if (it == T.end()) finish(0, "no reference value available");
        mstd = it->second;                 // -1 = impossible instance
    }

    Out out(argv[2]);
    if (!out.f) invalid("cannot open output");
    if (out.next(8) != 1) invalid("empty output");
    bool isNo = ieq(out.tok, out.tl, "no");
    bool isYes = ieq(out.tok, out.tl, "yes");
    if (!isNo && !isYes) invalid("first token is not Yes/No");
    if (isNo) {
        if (!out.onlyWhitespaceLeft()) invalid("trailing content after No");
        if (mstd == -1) finish(100.0, "correct No");
        finish(0.0, "No on a feasible instance");
    }
    if (mstd == -1) finish(0.0, "Yes on an impossible instance");
    long long m;
    if (!out.nextInt(m)) invalid("bad operation count");
    if (m < 0) invalid("negative operation count");
    // score is 0 for m >= 2*m_std (and for any m > 0 when m_std == 0); no need to read further
    if (m > 0 && m >= 2 * mstd) finish(0.0, "operation count too large (scores 0)");
    vector<long long> cur = A;
    for (long long k = 0; k < m; k++) {
        long long i, j;
        if (!out.nextInt(i) || !out.nextInt(j)) invalid("missing/malformed operation");
        if (i < 1 || j > N || i >= j) invalid("operation indices must satisfy 1<=i<j<=N");
        long long ai = cur[(size_t)i - 1], aj = cur[(size_t)j - 1];
        cur[(size_t)i - 1] = aj - 1;
        cur[(size_t)j - 1] = ai + 1;
    }
    if (!out.onlyWhitespaceLeft()) invalid("trailing content after the last operation");
    if (cur != B) invalid("final sequence differs from B");
    double P;
    if (m == 0) P = 100.0;
    else {
        double ms = (double)mstd, mm = (double)m;
        double Plow = 60.0 * max(0.0, (2.0 * ms - mm) / ms);
        if (Plow <= 60.0) P = max(0.0, Plow);
        else P = min(100.0, 60.0 + log(ms / mm));
    }
    char msg[200];
    snprintf(msg, sizeof msg, "valid m=%lld m_std=%lld", m, mstd);
    finish(P, msg);
}
