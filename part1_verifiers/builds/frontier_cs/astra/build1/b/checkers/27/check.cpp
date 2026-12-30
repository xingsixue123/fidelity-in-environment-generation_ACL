#include "common.hpp"
int main(int argc,char**argv){return checked(argc,[&](){
    ifstream in(argv[1]); int n,m; need(bool(in>>n>>m));
    Reader out(argv[2]); int k=out.integer(0,1LL*n*m);
    // Pair the smaller dimension: at most 316 choose 2 distinct pairs.
    bool trans=n>m; int a=min(n,m),b=max(n,m);
    vector<vector<int>> rows(b); vector<unsigned char> occupied(n*m);
    for(int i=0;i<k;i++) {
        int r=out.integer(1,n)-1,c=out.integer(1,m)-1;
        need(!occupied[r*m+c]); occupied[r*m+c]=1;
        rows[trans?r:c].push_back(trans?c:r);
    }
    out.finish(); vector<unsigned char> seen(a*a);
    for(auto &row:rows) for(size_t i=0;i<row.size();i++) for(size_t j=0;j<i;j++) {
        int u=min(row[i],row[j]),v=max(row[i],row[j]);
        need(!seen[u*a+v]); seen[u*a+v]=1;
    }
    long double U=floor(min({n*sqrtl(m)+m,m*sqrtl(n)+n,(long double)n*m}));
    double low=100.0L*k/(1.5L*U);
    return low<=60?low:min(100.0,60+log((double)(k/(0.9L*U))));
});}
