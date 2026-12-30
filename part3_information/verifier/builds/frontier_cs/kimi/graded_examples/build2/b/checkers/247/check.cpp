#include "../common.hpp"
int main(int argc, char **argv) {
    if (argc != 4) return reject();
    try {
        TokenReader input(argv[1]), output(argv[2]), reference(argv[3]);
        long long n;
        if (!input.integer(n) || n < 2 || n > 100) return reject();
        std::vector<long long> a(n),b(n);
        for (auto &value : a) if (!input.integer(value)) return reject();
        for (auto &value : b) if (!input.integer(value)) return reject();
        if (!input.done()) return reject();
        long long standard=0;
        bool hasStandard=reference.integer(standard);
        bool possible = std::accumulate(a.begin(),a.end(),0LL) == std::accumulate(b.begin(),b.end(),0LL);
        if (n == 2 && possible) possible = (a == b) || (a[0] == b[1]-1 && a[1] == b[0]+1);
        std::string answer;
        if (!output.token(answer) || (answer != "Yes" && answer != "No")) return reject();
        if (answer == "No") return award(!possible && output.done() ? 100 : 0);
        if (!possible || !hasStandard || standard < 0) return reject();
        long long operations;
        if (!output.integer(operations) || operations < 0) return reject();
        for (long long k = 0; k < operations; ++k) {
            long long i,j;
            if (!output.integer(i) || !output.integer(j) || i < 1 || i >= j || j > n) return reject();
            --i;--j;
            long long old = a[i];
            a[i] = a[j]-1;
            a[j] = old+1;
        }
        if (!output.done() || a != b) return reject();
        if (operations == 0) return award(100);
        if (standard == 0) return reject();
        double low = 60.0*std::max(0.0,(2.0*standard-operations)/standard);
        return award(low <= 60 ? low : upper_min(operations,standard));
    } catch (...) { return reject(); }
}
