// Checker for problem 229: LIS after 10 range additions.
// usage: check <input> <output> <ref(unused)>
#include "tok.h"
#include <vector>
#include <algorithm>
using namespace chk;

int main(int argc, char** argv) {
    if (argc < 3) invalid("usage: check in out [ref]");
    Reader in;
    if (!in.open(argv[1])) invalid("cannot open input");
    long long n, x;
    if (!in.readInt(n, 1, 10000000) || !in.readInt(x, 0, 4000000000000000000LL)) invalid("bad input header");
    std::vector<long long> t((size_t)n);
    for (long long i = 0; i < n; i++)
        if (!in.readInt(t[i], -4000000000000000000LL, 4000000000000000000LL)) invalid("bad input array");

    Reader out;
    if (!out.open(argv[2])) invalid("cannot open contestant output");
    long long len;
    if (!out.readInt(len, 0, n)) invalid("first line must be an integer len with 0 <= len <= n");

    const int OPS = 10;
    std::vector<long long> diff((size_t)n + 1, 0);
    for (int k = 0; k < OPS; k++) {
        long long l, r, d;
        if (!out.readInt(l, 1, n)) invalid("bad or missing l (need 1 <= l <= n)");
        if (!out.readInt(r, l, n)) invalid("bad or missing r (need l <= r <= n)");
        if (!out.readInt(d, -x, x)) invalid("bad or missing d (need -x <= d <= x)");
        diff[l - 1] += d;
        diff[r] -= d;
    }
    if (out.hasMore()) invalid("extra tokens after the 11 expected lines");

    // Apply and compute strict LIS. |values| <= 1e9 + 10*1e9 in valid inputs; int64 safe.
    std::vector<long long> tails;
    tails.reserve((size_t)n);
    long long cur = 0;
    for (long long i = 0; i < n; i++) {
        cur += diff[i];
        long long v = t[i] + cur;
        auto it = std::lower_bound(tails.begin(), tails.end(), v);
        if (it == tails.end()) tails.push_back(v);
        else *it = v;
    }
    long long lis = (long long)tails.size();
    char msg[256];
    if (len > lis) {
        snprintf(msg, sizeof msg, "claimed len=%lld exceeds the LIS %lld actually achieved by the operations", len, lis);
        invalid(msg);
    }
    double P_low = 100.0 * (double)len / (double)n;
    double a = 0.6 * (double)n;
    double P = bandScore(P_low, (double)len / a);
    snprintf(msg, sizeof msg, "OK len=%lld actualLIS=%lld n=%lld P_low=%.6f", len, lis, n, P_low);
    finish(P, msg);
}
