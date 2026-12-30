#include "common.hpp"
using namespace grading;
int main(int argc, char **argv) { return run(argc, argv, [](char **a) -> long double {
    Reader in(a[1]), out(a[2]), ref(a[3]);
    int n = in.integer(2, 100);
    vector<long long> A(n), B(n);
    // Some official input values exceed the statement's upper bound of 100.
    for (auto &v : A) v = in.integer(INT_MIN, INT_MAX);
    for (auto &v : B) v = in.integer(INT_MIN, INT_MAX);
    int standard = ref.integer(-1, INT_MAX); ref.end();
    bool possible;
    if (n == 2) possible = A == B || (A[1]-1 == B[0] && A[0]+1 == B[1]);
    else possible = accumulate(A.begin(), A.end(), 0LL) == accumulate(B.begin(), B.end(), 0LL);
    string answer = out.token();
    for (char &c : answer) if (c >= 'A' && c <= 'Z') c += 'a' - 'A';
    if (answer == "no") { out.end(); return possible ? 0 : 100; }
    require(answer == "yes" && possible && standard >= 0);
    long long m = out.integer(0, LLONG_MAX);
    // All counts at/above twice the reference score zero even if valid. This
    // avoids imposing a new operation limit on the unbounded output format.
    if (m > 0 && (standard == 0 || m >= 2LL*standard)) return 0;
    for (long long k = 0; k < m; ++k) {
        int i = out.integer(1, n) - 1, j = out.integer(i+2, n) - 1;
        long long old = A[i]; A[i] = A[j]-1; A[j] = old+1;
    }
    out.end(); require(A == B);
    if (m == 0) return 100;
    long double low = 60 * max(0.L, (2.L*standard-m)/standard);
    return low <= 60 ? low : min(100.L, 60 + logl(1.L*standard/m));
}); }
