#include "common.h"
int main(int argc,char** argv) { return checked_main(argc,argv,[](Reader& in,Reader& out,const char* path) -> long double {
    int n=in.integer(2,100);vector<long long>a(n),b(n);
    // Some supplied tests exceed the printed value bound 100.
    for(auto& x:a)x=in.integer(INT_MIN,INT_MAX);
    for(auto& x:b)x=in.integer(INT_MIN,INT_MAX);
    bool possible=accumulate(a.begin(),a.end(),0LL)==accumulate(b.begin(),b.end(),0LL);
    if(n==2)possible=(a==b || (a[1]-1==b[0] && a[0]+1==b[1]));
    string answer=out.word();
    if(answer=="No") {out.finish();return possible ? 0 : 100;}
    require(answer=="Yes" && possible);
    long long m=out.integer(0,LLONG_MAX);
    if(m==0) {out.finish();return a==b ? 100 : 0;}
    Reader ref(path);long long standard=ref.integer(0,1000000000);ref.finish();
    // All such outputs have score zero even if otherwise valid. Do not
    // spend unbounded time reading a purported enormous operation list.
    if(standard==0 || m>=2*standard)return 0;
    for(long long k=0;k<m;++k) {
        int i=out.integer(1,n)-1,j=out.integer(i+2,n)-1;
        long long old=a[i];a[i]=a[j]-1;a[j]=old+1;
    }
    out.finish();require(a==b);
    return m>=standard ? 60.L*(2*standard-m)/standard : upper_score((long double)standard/m);
}); }
