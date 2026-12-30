#include <bits/stdc++.h>
using namespace std;

int main(int argc, char **argv) {
    double points = 0;
    try {
        if (argc != 4) throw 0;
        ifstream input(argv[1]);
        int n;
        if (!(input >> n) || n < 2 || n > 100) throw 0;
        vector<long long> a(n), b(n);
        for (auto &v : a) if (!(input >> v)) throw 0;
        for (auto &v : b) if (!(input >> v)) throw 0;
        bool possible = accumulate(a.begin(), a.end(), 0LL) == accumulate(b.begin(), b.end(), 0LL);
        if (n == 2 && possible && a != b)
            possible = (b[0] == a[1] - 1 && b[1] == a[0] + 1);
        long long reference;
        ifstream reference_file(argv[3]);
        if (!(reference_file >> reference) || reference < 0) throw 0;
        ifstream output(argv[2]);
        string answer;
        if (!(output >> answer)) throw 0;
        if (answer == "No") {
            string extra;
            if (possible || (output >> extra)) throw 0;
            points = 100;
        } else if (answer == "Yes") {
            if (!possible) throw 0;
            string token;
            auto integer = [&](long long &value) {
                if (!(output >> token) || token.size() > 100) return false;
                char *end = nullptr;
                errno = 0;
                value = strtoll(token.c_str(), &end, 10);
                return errno != ERANGE && end != token.c_str() && *end == 0;
            };
            long long operations;
            if (!integer(operations) || operations < 0 || operations > 10000000) throw 0;
            for (long long step = 0; step < operations; ++step) {
                long long i, j;
                if (!integer(i) || !integer(j) || i < 1 || i >= j || j > n) throw 0;
                --i; --j;
                long long old_i = a[i], old_j = a[j];
                a[i] = old_j - 1;
                a[j] = old_i + 1;
            }
            if (a != b || (output >> token)) throw 0;
            if (reference == 0) points = operations == 0 ? 100 : 0;
            else if (operations == 0) points = 100;
            else {
                double low = 60.0 * max(0.0, (2.0 * reference - operations) / reference);
                points = low <= 60 ? max(0.0, low) : min(100.0, 60.0 + log((double)reference / operations));
            }
        }
    } catch (...) { points = 0; }
    printf("POINTS %.6f\n", points);
    return 0;
}
