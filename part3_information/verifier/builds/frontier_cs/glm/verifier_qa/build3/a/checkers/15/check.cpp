#include "../scoring.hpp"
#include <algorithm>
#include <fstream>
#include <vector>

using namespace std;

int main(int argc, char** argv) {
    try {
        if (argc != 4) throw GraderError("checker arguments");
        ifstream input(argv[1]), output(argv[2]);
        if (!input || !output) throw GraderError("cannot open input/output");
        Reader in(input, 1 << 22), out(output, 32 << 20);
        long long n = in.next_ll(3, 1000);
        vector<long long> perm(n);
        vector<char> seen(n + 1, 0);
        for (long long i = 0; i < n; i++) {
            perm[i] = in.next_ll(1, n);
            if (seen[perm[i]]) throw GraderError("input is not a permutation");
            seen[perm[i]] = 1;
        }
        long long ops = out.next_ll(0, 4 * n);
        for (long long t = 0; t < ops; t++) {
            long long x = out.next_ll(1, n), y = out.next_ll(1, n);
            if (x + y >= n) throw OutputError("bad operation lengths");
            rotate(perm.begin(), perm.begin() + (n - y), perm.end());
        }
        out.expect_eof();
        for (long long i = 0; i < n; i++) {
            if (perm[i] != i + 1) throw OutputError("permutation not sorted");
        }
        double low = 60.0 * max(0.0, (4.0 * n - ops) / (2.0 * n - 1));
        double points;
        if (ops == 0) points = 100;
        else if (low <= 60) points = low;
        else points = min(100.0, 60.0 + log((2.0 * n + 1) / ops));
        print_points(points);
    } catch (const OutputError& e) {
        print_points(0);
    } catch (const exception& e) {
        cerr << "grader error: " << e.what() << '\n';
        return 2;
    }
}
