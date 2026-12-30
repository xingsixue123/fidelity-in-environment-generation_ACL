// Checker for problem 111: subset of [1,n] with pairwise-distinct XORs.
#include "common.h"
#include "ref111.h"
#include <algorithm>
using namespace chk;

// true iff all pairwise XORs of v are distinct (v holds distinct values < 2^24)
static bool sidon(const std::vector<uint64_t>& v) {
    std::vector<uint64_t> seen((1u << 24) / 64, 0);
    for (size_t i = 0; i < v.size(); i++)
        for (size_t j = i + 1; j < v.size(); j++) {
            uint64_t x = v[i] ^ v[j];
            if (seen[x >> 6] >> (x & 63) & 1) return false;
            seen[x >> 6] |= 1ull << (x & 63);
        }
    return true;
}

int main(int argc, char** argv) {
    if (argc < 3) zero("usage: check <in> <out> [ref]");
    long long n;
    {
        Reader in(argv[1]);
        if (!in.readInt(n, 1, 10000000)) zero("bad input");
    }
    // floor(sqrt(n/2)) computed exactly: largest s with 2*s*s <= n
    long long need = (long long)std::sqrt((double)n / 2.0);
    while (need > 0 && 2 * need * need > n) need--;
    while (2 * (need + 1) * (need + 1) <= n) need++;

    // Reference size R: from the ref file ("R <value>") if present, otherwise
    // rebuilt with the same deterministic construction used to make the refs.
    long long R = -1;
    if (argc >= 4) {
        Reader rf(argv[3]);
        std::string key;
        long long v;
        // format: "R <size>" followed by the <size> elements of the set; the
        // set is re-validated here and ignored if it is not a valid answer.
        if (rf.opened() && rf.token(key) && key == "R" && rf.readInt(v, 1, n)) {
            std::vector<uint64_t> s;
            std::vector<uint64_t> pres((n + 64) / 64, 0);
            bool good = true;
            for (long long i = 0; i < v && good; i++) {
                long long a;
                if (!rf.readInt(a, 1, n) || (pres[a >> 6] >> (a & 63) & 1)) good = false;
                else { pres[a >> 6] |= 1ull << (a & 63); s.push_back((uint64_t)a); }
            }
            if (good && sidon(s)) R = v;
        }
    }
    if (R < 0) {
        auto refset = ref111::build((uint64_t)n);
        if (refset.empty() || !sidon(refset)) zero("internal error: reference construction invalid");
        R = (long long)refset.size();
    }

    Reader out(argv[2]);
    if (!out.opened()) zero("cannot open output");
    long long m;
    if (!out.readInt(m, 0, n)) zero("invalid m");
    if (m < need) {
        char msg[160];
        snprintf(msg, sizeof msg, "|S|=%lld < floor(sqrt(n/2))=%lld", m, need);
        zero(msg);
    }
    std::vector<uint64_t> v(m);
    std::vector<uint64_t> present((n + 64) / 64, 0);
    for (long long i = 0; i < m; i++) {
        long long a;
        if (!out.readInt(a, 1, n)) zero("element missing or out of [1,n]");
        if (present[a >> 6] >> (a & 63) & 1) zero("duplicate element");
        present[a >> 6] |= 1ull << (a & 63);
        v[i] = (uint64_t)a;
    }
    if (!sidon(v)) zero("two pairs have the same XOR");
    double X = (double)m;
    double L = 60.0 * X / (double)R;
    double P = (L <= 60.0) ? L : std::min(100.0, 60.0 + std::log(X / (double)R));
    char msg[200];
    snprintf(msg, sizeof msg, "OK m=%lld R=%lld need=%lld", m, R, need);
    finish(P, msg);
}
