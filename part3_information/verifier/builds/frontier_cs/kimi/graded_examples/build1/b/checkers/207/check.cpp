#include <bits/stdc++.h>
using namespace std;

int main(int argc, char **argv) {
    double points = 0;
    try {
        if (argc != 4) throw 0;
        ifstream input(argv[1]);
        int n, m;
        if (!(input >> n) || n < 1) throw 0;
        vector<int> permutation(n);
        for (auto &value : permutation) if (!(input >> value)) throw 0;
        if (!(input >> m) || m < 0) throw 0;
        vector<pair<int,int>> planned(m);
        for (auto &[u, v] : planned) if (!(input >> u >> v)) throw 0;
        long double baseline, best;
        ifstream reference_file(argv[3]);
        if (!(reference_file >> baseline >> best) || !(baseline > 0) || baseline <= best) throw 0;
        ifstream output(argv[2]);
        string token;
        auto integer = [&](long long &value) {
            if (!(output >> token) || token.size() > 100) return false;
            char *end = nullptr;
            errno = 0;
            value = strtoll(token.c_str(), &end, 10);
            return errno != ERANGE && end != token.c_str() && *end == 0;
        };
        long long rounds;
        if (!integer(rounds) || rounds < 0 || rounds > m) throw 0;
        __int128 distance = 0;
        for (int round = 0; round < rounds; ++round) {
            auto [x, y] = planned[round];
            if (x < 0 || x >= n || y < 0 || y >= n) throw 0;
            swap(permutation[x], permutation[y]);
            long long u, v;
            if (!integer(u) || !integer(v) || u < 0 || u >= n || v < 0 || v >= n) throw 0;
            distance += llabs(u - v);
            swap(permutation[u], permutation[v]);
        }
        long long claimed;
        if (!integer(claimed) || claimed < 0 || (output >> token)) throw 0;
        for (int i = 0; i < n; ++i) if (permutation[i] != i) throw 0;
        __int128 value = (__int128)rounds * distance;
        if (value != claimed) throw 0;
        if (value == 0) points = 100;
        else {
            long double v = (long long)value;
            long double low = 60.0L * max((long double)0, (baseline - v) / (baseline - best));
            points = low <= 60 ? max((long double)0, low) : min((long double)100, 60 + log(best / v));
        }
    } catch (...) { points = 0; }
    printf("POINTS %.6f\n", points);
    return 0;
}
