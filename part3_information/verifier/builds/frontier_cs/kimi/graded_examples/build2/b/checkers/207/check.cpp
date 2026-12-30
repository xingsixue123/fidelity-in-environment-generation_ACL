#include "../common.hpp"
int main(int argc, char **argv) {
    if (argc != 4) return reject();
    try {
        TokenReader input(argv[1]), output(argv[2]), reference(argv[3]);
        long long n;
        if (!input.integer(n) || n < 1 || n > 200000) return reject();
        std::vector<int> values(n);
        for (auto &value : values) { long long x; if (!input.integer(x) || x < 0 || x >= n) return reject(); value=x; }
        long long m;
        if (!input.integer(m) || m < 0 || m > 600000) return reject();
        std::vector<std::pair<int,int>> jerry(m);
        for (auto &swap : jerry) {
            long long x,y;
            if (!input.integer(x) || !input.integer(y) || x < 0 || x >= n || y < 0 || y >= n) return reject();
            swap={static_cast<int>(x),static_cast<int>(y)};
        }
        if (!input.done()) return reject();
        double baseline,target;
        if (!reference.real(baseline) || !reference.real(target) || !(baseline > target) || !(target > 0)) return reject();
        long long rounds;
        if (!output.integer(rounds) || rounds < 0 || rounds > m) return reject();
        long long distance = 0;
        for (long long round = 0; round < rounds; ++round) {
            auto [x,y] = jerry[round];
            std::swap(values[x],values[y]);
            long long u,v;
            if (!output.integer(u) || !output.integer(v) || u < 0 || u >= n || v < 0 || v >= n) return reject();
            std::swap(values[u],values[v]);
            distance += std::llabs(u-v);
        }
        long long claimed;
        if (!output.integer(claimed) || !output.done()) return reject();
        __int128 efficiency = static_cast<__int128>(rounds)*distance;
        if (efficiency > std::numeric_limits<long long>::max()) return reject();
        long long value = static_cast<long long>(efficiency);
        if (claimed != value) return reject();
        for (int i = 0; i < n; ++i) if (values[i] != i) return reject();
        if (value == 0) return award(100);
        double low = 60.0*std::max(0.0,(baseline-static_cast<double>(value))/(baseline-target));
        return award(low <= 60 ? low : upper_min(value,target));
    } catch (...) { return reject(); }
}
