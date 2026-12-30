#include "common.h"
int main(int argc,char** argv) { return checked_main(argc,argv,[](Reader& in,Reader& out,const char* path) -> long double {
    int n=in.integer(1,10000000), universe=1;
    while(universe<=n)universe*=2;
    int m=out.integer(0,n), minimum=(int)sqrtl(n/2.L);
    require(m>=minimum && 1LL*m*(m-1)/2<=universe-1);
    vector<int> a(m);vector<unsigned char> used(n+1),seen(universe);
    for(int i=0;i<m;++i) {
        int x=out.integer(1,n);require(!used[x]);used[x]=1;
        for(int j=0;j<i;++j) {int y=x^a[j];require(!seen[y]);seen[y]=1;}
        a[i]=x;
    }
    out.finish();Reader ref(path);int r=ref.integer(1,n);ref.finish();
    return max_score(m,r);
}); }
