// Problem 183: maximum independent set; score by size K vs stored reference R.
#include "common.h"
using namespace std;

static long long fallbackR(long long N, long long M) {
    static const std::map<std::pair<long long, long long>, long long> T = {
        {{10000, 100000}, 4200}, {{10000, 500000}, 4200}, {{9892, 300000}, 4154}, {{9892, 500000}, 4154},
        {{3423, 379503}, 3000}, {{2185, 455248}, 1830}, {{1955, 401194}, 1599}, {{8274, 299982}, 3475},
        {{8363, 277982}, 3512}, {{8363, 177982}, 3512}};
    auto it = T.find({N, M});
    return it == T.end() ? -1 : it->second;
}

int main(int argc, char** argv) {
    if (argc < 3) finish(0, "usage");
    FileTokens in;
    long long N, M;
    if (!in.load(argv[1]) || !in.ll(N) || !in.ll(M) || N < 1 || M < 0) finish(0, "bad input file");
    vector<int> eu((size_t)M), ev((size_t)M);
    for (long long i = 0; i < M; i++) {
        long long u, v;
        if (!in.ll(u) || !in.ll(v) || u < 1 || v < 1 || u > N || v > N) finish(0, "bad input edge");
        eu[(size_t)i] = (int)(u - 1);
        ev[(size_t)i] = (int)(v - 1);
    }
    long long R = -1;
    if (argc >= 4) {
        FileTokens ref;
        long long r;
        if (ref.load(argv[3]) && ref.ll(r) && r > 0) R = r;
    }
    if (R <= 0) R = fallbackR(N, M);
    if (R <= 0) finish(0, "no reference value available");

    Out out(argv[2]);
    if (!out.f) invalid("cannot open output");
    vector<char> x((size_t)N);
    long long K = 0;
    for (long long i = 0; i < N; i++) {
        int r = out.next(8);
        if (r != 1) invalid("missing/overlong token");
        if (out.tl != 1 || (out.tok[0] != '0' && out.tok[0] != '1')) invalid("token is not 0/1");
        x[(size_t)i] = out.tok[0] - '0';
        K += x[(size_t)i];
    }
    if (!out.onlyWhitespaceLeft()) invalid("trailing content after N values");
    for (long long i = 0; i < M; i++)
        if (eu[(size_t)i] != ev[(size_t)i] && x[(size_t)eu[(size_t)i]] && x[(size_t)ev[(size_t)i]]) invalid("edge with both endpoints selected");
    double P = scoreMax((double)K, (double)R);
    char msg[200];
    snprintf(msg, sizeof msg, "valid K=%lld R=%lld", K, R);
    finish(P, msg);
}
