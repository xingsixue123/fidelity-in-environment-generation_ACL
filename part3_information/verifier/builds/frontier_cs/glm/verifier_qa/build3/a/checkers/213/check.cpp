#include "../scoring.hpp"
#include <fstream>
#include <vector>

using namespace std;

int main(int argc, char** argv) {
    try {
        if (argc != 4) throw GraderError("checker arguments");
        ifstream input(argv[1]), output(argv[2]);
        if (!input || !output) throw GraderError("cannot open input/output");
        Reader in(input, 1 << 22), out(output, 32 << 20);
        long long n = in.next_ll(1, 1000);
        vector<long long> a(n);
        vector<char> seen(n + 1, 0);
        for (long long i = 0; i < n; i++) {
            a[i] = in.next_ll(1, n);
            if (seen[a[i]]) throw GraderError("input is not a permutation");
            seen[a[i]] = 1;
        }
        long long x = out.next_ll(1, n);
        long long limit = 230 * n;
        long long ops = out.next_ll(0, limit);
        for (long long t = 0; t < ops; t++) {
            long long l = out.next_ll(1, n), r = out.next_ll(1, n), d = out.next_ll(0, 1);
            if (r - l + 1 != x) throw OutputError("bad shift length");
            long long len = r - l + 1;
            if (d == 0) {
                long long first = a[l-1];
                for (long long i = l; i < r; i++) a[i-1] = a[i];
                a[r-1] = first;
            } else {
                long long last = a[r-1];
                for (long long i = r; i > l; i--) a[i-1] = a[i-2];
                a[l-1] = last;
            }
        }
        out.expect_eof();
        for (long long i = 0; i < n; i++) if (a[i] != i + 1) throw OutputError("not sorted");
        double low = 60.0 * max(0.0, (230.0 * n - ops) / (207.0 * n));
        double points;
        if (ops == 0) points = 100;
        else if (low <= 60) points = low;
        else points = min(100.0, 60.0 + log((23.0 * n) / ops));
        print_points(points);
    } catch (const OutputError& e) {
        print_points(0);
    } catch (const exception& e) {
        cerr << "grader error: " << e.what() << '\n';
        return 2;
    }
}
