#include "common.hpp"
using namespace checker;
int main(int argc, char** argv) {
    return run(argc, argv, [](ifstream& in, Output& out, ifstream& ref) -> long double {
        int n;
        require(bool(in >> n) && n >= 2 && n <= 100);
        vector<long long> a(n),b(n);
        for (auto& x : a) require(bool(in >> x));
        for (auto& x : b) require(bool(in >> x));
        long double stored=reference(ref);
        require(stored >= -1 && stored <= 1000000 && floorl(stored) == stored);
        long long standard=stored;
        string answer=out.token(3);
        for (char& c : answer) if (c >= 'A' && c <= 'Z') c+= 'a'-'A';
        require(answer == "yes" || answer == "no");
        if (answer == "no") {
            out.finish();
            return standard == -1 ? 100 : 0;
        }
        require(standard >= 0);
        long long m=out.integer(0,LLONG_MAX);
        // These counts earn zero even if valid. No need to process an unbounded
        // operation stream to distinguish two different reasons for zero points.
        if (m > 0 && (standard == 0 || m >= 2*standard)) return 0;
        for (long long k=0; k<m; ++k) {
            int i=out.integer(1,n)-1, j=out.integer(i+2,n)-1;
            long long old=a[i];
            a[i]=a[j]-1;
            a[j]=old+1;
        }
        out.finish();
        require(a == b);
        if (m == 0) return 100;
        return lowerBand(60.0L*(2*standard-m)/standard,(long double)standard/m);
    });
}
