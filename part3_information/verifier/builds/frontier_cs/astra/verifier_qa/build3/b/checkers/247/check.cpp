#include "common.hpp"
using namespace grading;
int main(int argc, char** argv) { return run(argc, argv, [](istream& in, Output& out, const char* ref) -> long double {
    int n; require(bool(in>>n) && n>=2 && n<=100);
    vector<long long> a(n),b(n);
    for (auto& x:a) require(bool(in>>x));
    for (auto& x:b) require(bool(in>>x));
    long double standard=reference(ref);
    require(standard>=-1 && standard<=1000000 && floorl(standard)==standard);
    string word=out.token(3);
    for (char& c:word) if (c>='A' && c<='Z') c+= 'a'-'A';
    require(word=="yes" || word=="no");
    if (word=="no") { out.finish(); return standard==-1 ? 100 : 0; }
    require(standard>=0);
    long long m=out.integer(0,LLONG_MAX);
    // Every m>=2*m_std has zero score, even if its construction is feasible.
    if (m>0 && (standard==0 || m>=2*standard)) return 0;
    for (long long k=0;k<m;++k) {
        int i=out.integer(1,n)-1,j=out.integer(i+2,n)-1;
        long long old=a[i]; a[i]=a[j]-1; a[j]=old+1;
    }
    out.finish(); require(a==b);
    if (m==0) return 100;
    if (m>=standard) return 60*(2*standard-m)/standard;
    return min(100.L,60+logl(standard/m));
}); }
