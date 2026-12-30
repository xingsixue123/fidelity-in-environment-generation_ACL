#include "common.hpp"
int main(int argc,char**argv){return checked(argc,argv,[](char**v)->long double{
    Reader in(v[1]),out(v[2]);int n=in.integer(4,100000);vector<pair<int,int>>roads;vector<int>deg(n+1);
    for(int i=2;i<=n;i++){int p=in.integer(1,i-1);roads.push_back({p,i});deg[p]++;deg[i]++;}
    vector<int>leaves;for(int i=1;i<=n;i++)if(deg[i]==1)leaves.push_back(i);
    for(size_t i=0;i<leaves.size();i++)roads.push_back({leaves[i],leaves[(i+1)%leaves.size()]});
    int k=out.integer(1,4*n);vector<array<int,4>>bags(k);vector<int>sz(k),occ(n+1),links(n+1);vector<uint64_t>pairs;pairs.reserve(6ull*k);
    auto key=[&](int a,int b){if(a>b)swap(a,b);return (uint64_t)a*(n+1)+b;};
    for(int i=0;i<k;i++){sz[i]=out.integer(0,4);for(int j=0;j<sz[i];j++){int x=bags[i][j]=out.integer(1,n);for(int t=0;t<j;t++)need(bags[i][t]!=x);occ[x]++;}
        for(int j=0;j<sz[i];j++)for(int t=0;t<j;t++)pairs.push_back(key(bags[i][j],bags[i][t]));}
    DSU dsu(k);for(int i=1;i<k;i++){int a=out.integer(1,k)-1,b=out.integer(1,k)-1;need(dsu.join(a,b));
        for(int j=0;j<sz[a];j++)for(int t=0;t<sz[b];t++)if(bags[a][j]==bags[b][t])links[bags[a][j]]++;}
    out.end();for(int i=1;i<=n;i++)need(occ[i]>0&&links[i]==occ[i]-1);
    sort(pairs.begin(),pairs.end());for(auto[a,b]:roads)need(binary_search(pairs.begin(),pairs.end(),key(a,b)));
    return minimize_score(k,3.L*n,60*max(0.L,(5.L*n-k)/(2*n)));
});}
