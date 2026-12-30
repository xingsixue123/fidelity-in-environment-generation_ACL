#include <bits/stdc++.h>
using namespace std;

int main(int argc, char **argv) {
    double points = 0;
    try {
        if (argc != 4) throw 0;
        ifstream input(argv[1]);
        int n;
        long long x;
        if (!(input >> n >> x) || n < 1 || x < 0) throw 0;
        vector<long long> temperature(n);
        for (auto &v : temperature) if (!(input >> v)) throw 0;
        ifstream output(argv[2]);
        string token;
        auto next_integer = [&](long long &value) {
            if (!(output >> token) || token.size() > 100) return false;
            char *end = nullptr;
            errno = 0;
            value = strtoll(token.c_str(), &end, 10);
            return errno != ERANGE && end != token.c_str() && *end == 0;
        };
        long long claimed;
        if (!next_integer(claimed)) throw 0;
        for (int k = 0; k < 10; ++k) {
            long long left, right, delta;
            if (!next_integer(left) || !next_integer(right) || !next_integer(delta)) throw 0;
            if (left < 1 || right < left || right > n || llabs(delta) > x) throw 0;
            for (long long i = left - 1; i < right; ++i) temperature[i] += delta;
        }
        if (output >> token) throw 0;
        vector<long long> tails;
        tails.reserve(n);
        for (long long value : temperature) {
            auto at = lower_bound(tails.begin(), tails.end(), value);
            if (at == tails.end()) tails.push_back(value);
            else *at = value;
        }
        long long length = tails.size();
        if (claimed != length) throw 0;
        double low = 100.0 * length / n;
        points = low <= 60 ? max(0.0, low) : min(100.0, 60.0 + log((double)length / (0.6 * n)));
    } catch (...) { points = 0; }
    printf("POINTS %.6f\n", points);
    return 0;
}
