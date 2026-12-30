// Checker for problem 111: subset of [1,n] with all pairwise XORs distinct.
// usage: check <input> <output> <ref>
// ref file: R followed by the R elements of the reference set (validated here).
#include "tok.h"
#include <vector>
#include <cmath>
using namespace chk;

static const unsigned BITS = 24;  // n <= 1e7 < 2^24, so every XOR is < 2^24

// Validates a set; returns empty string if OK, else an error message.
static std::string validateSet(Reader& r, long long n, long long m, std::vector<unsigned long long>& usedXor,
                               std::vector<unsigned long long>& seen, const char* who) {
    std::vector<unsigned> S;
    S.reserve((size_t)m);
    for (long long i = 0; i < m; i++) {
        long long v;
        if (!r.readInt(v, 1, n)) return std::string(who) + ": bad or missing element (must be an integer in [1,n])";
        unsigned u = (unsigned)v;
        if (seen[u >> 6] >> (u & 63) & 1) return std::string(who) + ": duplicate element";
        seen[u >> 6] |= 1ULL << (u & 63);
        for (unsigned s : S) {
            unsigned x = s ^ u;
            if (usedXor[x >> 6] >> (x & 63) & 1) return std::string(who) + ": two pairs have the same XOR";
            usedXor[x >> 6] |= 1ULL << (x & 63);
        }
        S.push_back(u);
    }
    return "";
}

int main(int argc, char** argv) {
    if (argc < 4) invalid("usage: check in out ref");
    Reader in;
    if (!in.open(argv[1])) invalid("cannot open input");
    long long n;
    if (!in.readInt(n, 1, 10000000)) invalid("bad n in input");
    long long need = (long long)std::floor(std::sqrt((double)n / 2.0));
    while ((need + 1) * (need + 1) * 2 <= n) need++;   // exact floor(sqrt(n/2))
    while (need > 0 && need * need * 2 > n) need--;

    // max possible size: m(m-1)/2 distinct nonzero values < 2^24
    const long long MAXM = 5794;

    // ---- reference ----
    long long R;
    {
        Reader ref;
        if (!ref.open(argv[3])) { printf("reference file missing\n"); finish(0.0); }
        if (!ref.readInt(R, 1, std::min(n, MAXM))) { printf("reference file has no valid R\n"); finish(0.0); }
        std::vector<unsigned long long> usedXor((1u << BITS) / 64, 0), seen((1u << BITS) / 64, 0);
        std::string err = validateSet(ref, n, R, usedXor, seen, "reference");
        if (!err.empty()) { printf("%s\n", err.c_str()); finish(0.0); }
    }

    // ---- contestant ----
    Reader out;
    if (!out.open(argv[2])) invalid("cannot open contestant output");
    long long m;
    if (!out.readInt(m, 0, 1000000000000LL)) invalid("first token must be a non-negative integer m");
    if (m > n) invalid("m > n: elements cannot be distinct values in [1,n]");
    if (m > MAXM) invalid("m too large: m(m-1)/2 distinct XOR values cannot fit below 2^24");
    std::vector<unsigned long long> usedXor((1u << BITS) / 64, 0), seen((1u << BITS) / 64, 0);
    std::string err = validateSet(out, n, m, usedXor, seen, "output");
    if (!err.empty()) invalid(err.c_str());
    if (out.hasMore()) invalid("extra tokens after the m elements");
    char msg[256];
    if (m < need) {
        snprintf(msg, sizeof msg, "set size m=%lld is below the required floor(sqrt(n/2))=%lld", m, need);
        invalid(msg);
    }
    double X = (double)m, Rd = (double)R;
    double L = 60.0 * X / Rd;
    double P = bandScore(L, X / Rd);
    snprintf(msg, sizeof msg, "OK m=%lld R=%lld required=%lld L=%.6f", m, R, need, L);
    finish(P, msg);
}
