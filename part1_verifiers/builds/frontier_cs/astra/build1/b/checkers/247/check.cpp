#include "common.hpp"
int main(int argc,char**argv){return checked(argc,[&](){
    ifstream in(argv[1]);int n;need(bool(in>>n));vector<long long>a(n),b(n);
    for(auto &v:a)need(bool(in>>v));
    for(auto &v:b)need(bool(in>>v));
    bool possible=n==2?(a==b||(a[1]-1==b[0]&&a[0]+1==b[1])):
        accumulate(a.begin(),a.end(),0LL)==accumulate(b.begin(),b.end(),0LL);
    Reader out(argv[2]);string answer=out.token();
    if(answer=="No"){out.finish();need(!possible);return 100.0;}
    need(answer=="Yes"&&possible);long long m=out.integer(0,LLONG_MAX);
    if(m==0){out.finish();need(a==b);return 100.0;}
    Reader ref(argv[3]);long long R=ref.integer(0,1000000000);
    // These counts score zero regardless of feasibility, so no unbounded replay.
    if(R==0||m>=2*R)return 0.0;
    for(long long k=0;k<m;k++){
        int i=out.integer(1,n)-1,j=out.integer(i+2,n)-1;
        long long v=a[i];a[i]=a[j]-1;a[j]=v+1;
    }
    out.finish();need(a==b);
    double low=60.0*(2*R-m)/R;
    return low<=60?low:min(100.0,60+log((double)R/m));
});}
