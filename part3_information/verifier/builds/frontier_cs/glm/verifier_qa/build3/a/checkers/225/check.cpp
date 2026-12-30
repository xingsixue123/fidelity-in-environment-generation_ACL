#include "../scoring.hpp"
#include <fstream>
#include <unordered_set>
#include <vector>

using namespace std;

static unsigned long long splitmix(unsigned long long value) {
    value += 0x9e3779b97f4a7c15ULL;
    value = (value ^ (value >> 30)) * 0xbf58476d1ce4e5b9ULL;
    value = (value ^ (value >> 27)) * 0x94d049bb133111ebULL;
    return value ^ (value >> 31);
}

struct HashValue {
    unsigned long long h1 = 0, h2 = 0;
};

HashValue operator+(const HashValue& a, const HashValue& b) {
    return {a.h1 + b.h1, a.h2 + b.h2};
}

int main(int argc, char** argv) {
    try {
        if (argc != 4) throw GraderError("checker arguments");
        ifstream input(argv[1]), output(argv[2]);
        if (!input || !output) throw GraderError("cannot open input/output");
        Reader in(input, 8 << 20), out(output, 64 << 20);
        long long n = in.next_ll(1, 4096), q = in.next_ll(1, 65536);
        vector<long long> a(n + 1);
        vector<char> seen(n + 1, 0);
        vector<HashValue> value_hash(n + 1);
        for (long long value = 1; value <= n; value++) {
            value_hash[value] = {splitmix(value * 0x123456789abcdULL), splitmix(value * 0xfedcba987654321ULL + 12345)};
        }
        for (long long i = 1; i <= n; i++) {
            a[i] = in.next_ll(1, n);
            if (seen[a[i]]) throw GraderError("input is not a permutation");
            seen[a[i]] = 1;
        }
        vector<HashValue> target(q);
        vector<long long> target_size(q), target_min(q), target_max(q);
        vector<long long> prefix1(n + 2, 0), prefix2(n + 2, 0);
        for (long long i = 1; i <= n; i++) {
            prefix1[i] = prefix1[i-1] + value_hash[a[i]].h1;
            prefix2[i] = prefix2[i-1] + value_hash[a[i]].h2;
        }
        for (long long i = 0; i < q; i++) {
            long long l = in.next_ll(1, n), r = in.next_ll(l, n);
            target[i] = {prefix1[r] - prefix1[l-1], prefix2[r] - prefix2[l-1]};
            target_size[i] = r - l + 1;
            long long minimum = n + 1, maximum = 0;
            for (long long j = l; j <= r; j++) {
                minimum = min(minimum, a[j]);
                maximum = max(maximum, a[j]);
            }
            target_min[i] = minimum; target_max[i] = maximum;
        }

        long long declared = out.next_ll(n, 2200000);
        long long operations = declared - n;
        vector<long long> minimum(declared + 1), maximum(declared + 1), sizes(declared + 1, 1);
        vector<HashValue> hashes(declared + 1);
        for (long long i = 1; i <= n; i++) {
            minimum[i] = maximum[i] = a[i];
            hashes[i] = value_hash[a[i]];
        }
        long long current = n;
        for (long long operation = 0; operation < operations; operation++) {
            long long u = out.next_ll(1, current - 1), v = out.next_ll(1, current - 1);
            if (maximum[u] < minimum[v]) throw OutputError("merge condition not met");
            current++;
            minimum[current] = min(minimum[u], minimum[v]);
            maximum[current] = max(maximum[u], maximum[v]);
            sizes[current] = sizes[u] + sizes[v];
            hashes[current] = hashes[u] + hashes[v];
        }
        for (long long i = 0; i < q; i++) {
            long long id = out.next_ll(1, declared);
            if (sizes[id] != target_size[i] || minimum[id] != target_min[i] || maximum[id] != target_max[i] ||
                hashes[id].h1 != target[i].h1 || hashes[id].h2 != target[i].h2) {
                throw OutputError("required set mismatch");
            }
        }
        out.expect_eof();
        double low = 100.0 * (1.0 - (double)declared / 2200000.0);
        double points;
        if (low <= 60) points = max(0.0, low);
        else points = min(100.0, 60.0 + log(880000.0 / declared));
        print_points(points);
    } catch (const OutputError& e) {
        print_points(0);
    } catch (const exception& e) {
        cerr << "grader error: " << e.what() << '\n';
        return 2;
    }
}
