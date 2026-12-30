#include "common.hpp"
int main(int argc,char**argv){return checked(argc,[&](){
    ifstream in(argv[1]); int n; need(bool(in>>n));
    int space=1; while(space<=n)space*=2;
    int minimum=sqrt(n/2.0); while(2LL*(minimum+1)*(minimum+1)<=n)++minimum;
    while(2LL*minimum*minimum>n)--minimum;
    Reader out(argv[2]); long long m=out.integer(minimum,n);
    need(m*(m-1)/2<=space-1);
    vector<int> a(m); vector<unsigned char> used(space),seen(space);
    for(auto &v:a){v=out.integer(1,n);need(!used[v]);used[v]=1;}
    out.finish();
    for(int i=0;i<m;i++)for(int j=0;j<i;j++){int x=a[i]^a[j];need(!seen[x]);seen[x]=1;}
    Reader ref(argv[3]); int R=ref.integer(1,n);return max_score(m,R);
});}
