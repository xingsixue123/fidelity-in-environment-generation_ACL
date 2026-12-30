// Checker for problem 183: maximum independent set, output N lines of 0/1.
// Reference file: "R <size>" followed by the <size> vertex ids of the stored
// reference independent set (re-validated here). Fallback when the file is
// missing/invalid: table keyed by FNV-1a hash of the input file.
#include "common.h"
#include <algorithm>
using namespace chk;

struct FB { uint64_t hash; long long R; };
#include "fallback.h"  // static const FB FALLBACK[]

int main(int argc, char** argv) {
    if (argc < 3) zero("usage: check <in> <out> [ref]");
    long long N, M;
    std::vector<int> eu, ev;
    {
        Reader in(argv[1]);
        if (!in.readInt(N, 1, 10000000) || !in.readInt(M, 0, 100000000)) zero("bad input");
        eu.resize(M);
        ev.resize(M);
        for (long long i = 0; i < M; i++) {
            long long u, v;
            if (!in.readInt(u, 1, N) || !in.readInt(v, 1, N)) zero("bad input");
            eu[i] = (int)u;
            ev[i] = (int)v;
        }
    }
    auto independent = [&](const std::vector<char>& x) {
        for (size_t i = 0; i < eu.size(); i++)
            if (eu[i] != ev[i] && x[eu[i]] && x[ev[i]]) return false;
        return true;
    };

    long long R = -1;
    if (argc >= 4) {
        Reader rf(argv[3]);
        std::string key;
        long long k;
        if (rf.opened() && rf.token(key) && key == "R" && rf.readInt(k, 1, N)) {
            std::vector<char> x(N + 1, 0);
            bool ok = true;
            for (long long i = 0; i < k && ok; i++) {
                long long v;
                if (!rf.readInt(v, 1, N) || x[v]) ok = false;
                else x[v] = 1;
            }
            if (ok && independent(x)) R = k;
        }
    }
    if (R < 0) {
        uint64_t h = fileHash(argv[1]);
        for (const auto& e : FALLBACK)
            if (e.hash == h) R = e.R;
    }
    if (R <= 0) zero("internal error: no reference value for this test");

    Reader out(argv[2]);
    if (!out.opened()) zero("cannot open output");
    std::vector<char> x(N + 1, 0);
    long long K = 0;
    for (long long i = 1; i <= N; i++) {
        long long v;
        if (!out.readInt(v, 0, 1)) {
            char msg[128];
            snprintf(msg, sizeof msg, "line %lld: missing or not 0/1", i);
            zero(msg);
        }
        x[i] = (char)v;
        K += v;
    }
    if (!independent(x)) zero("selected vertices are adjacent");
    double P;
    double Plow = 60.0 * (double)K / (double)R;
    if (Plow <= 60.0) P = std::max(0.0, Plow);
    else P = std::min(100.0, 60.0 + std::log((double)K / (double)R));
    char msg[160];
    snprintf(msg, sizeof msg, "OK K=%lld R=%lld", K, R);
    finish(P, msg);
}
