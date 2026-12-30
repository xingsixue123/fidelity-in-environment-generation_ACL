#include "common.hpp"
using namespace grading;
int main(int argc, char **argv) { return run(argc, argv, [](char **a) -> long double {
    Reader in(a[1]), out(a[2]), ref(a[3]);
    int n = in.integer(1, 10000000), R = ref.integer(1, n); ref.end();
    int m = out.integer(0, n), universe = 1;
    while (universe <= n) universe *= 2;
    require(1LL*m*(m-1)/2 <= universe-1);
    vector<int> v(m);
    for (int &x : v) x = out.integer(1, n);
    out.end(); sort(v.begin(), v.end());
    require(adjacent_find(v.begin(), v.end()) == v.end());
    vector<uint64_t> seen((universe + 63) / 64);
    for (int i = 0; i < m; ++i) for (int j = 0; j < i; ++j) {
        unsigned x = v[i] ^ v[j]; uint64_t mask = 1ULL << (x & 63);
        require(!(seen[x >> 6] & mask)); seen[x >> 6] |= mask;
    }
    return maxScore(m, R);
}); }
