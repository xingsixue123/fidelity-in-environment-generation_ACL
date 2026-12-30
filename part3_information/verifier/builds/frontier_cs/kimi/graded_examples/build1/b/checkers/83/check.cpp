#include <bits/stdc++.h>
using namespace std;

int main(int argc, char **argv) {
    double points = 0;
    try {
        if (argc != 4) throw 0;
        ifstream input(argv[1]);
        int n;
        if (!(input >> n) || n < 1 || n > 1000000) throw 0;
        long long reference;
        ifstream reference_file(argv[3]);
        if (!(reference_file >> reference) || reference <= 0) throw 0;
        ifstream output(argv[2]);
        vector<signed char> f(n + 1);
        string token;
        for (int i = 1; i <= n; ++i) {
            if (!(output >> token) || token == "1") {
                if (token != "1") throw 0;
                f[i] = 1;
            } else if (token == "-1") f[i] = -1;
            else throw 0;
        }
        if (f[1] != 1 || (output >> token)) throw 0;
        for (int i = 2; i <= n; ++i)
            for (long long j = 2LL * i; j <= n; j += i)
                if (f[j] != f[i] * f[j / i]) throw 0;
        long long prefix = 0, maximum = 0;
        for (int i = 1; i <= n; ++i) {
            prefix += f[i];
            maximum = max(maximum, llabs(prefix));
        }
        double low = 60.0 * reference / maximum;
        points = low <= 60 ? low : min(100.0, 60.0 + log((double)reference / maximum));
    } catch (...) { points = 0; }
    printf("POINTS %.6f\n", points);
    return 0;
}
