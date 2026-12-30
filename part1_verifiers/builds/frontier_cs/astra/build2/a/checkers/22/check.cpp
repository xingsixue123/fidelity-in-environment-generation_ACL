#include "common.hpp"
int main(int argc,char**argv){return run_checker(argc,argv,[](char**a){
    Reader in(a[1]),out(a[2]);int n=in.integer(4,100000);vector<pair<int,int>>roads;vector<int>deg(n+1);
    for(int v=2;v<=n;++v){int u=in.integer(1,v-1);roads.push_back({u,v});++deg[u];++deg[v];}in.end();vector<int>leaf;
    for(int v=1;v<=n;++v)if(deg[v]==1)leaf.push_back(v);
    for(size_t i=0;i<leaf.size();++i)roads.push_back(minmax(leaf[i],leaf[(i+1)%leaf.size()]));
    int k=out.integer(1,4*n);vector<array<int,4>>bags(k);vector<int>sz(k),occ(n+1),links(n+1);vector<uint64_t>covered;covered.reserve(6*k);
    for(int i=0;i<k;++i){sz[i]=out.integer(0,4);for(int j=0;j<sz[i];++j){int v=bags[i][j]=out.integer(1,n);++occ[v];for(int h=0;h<j;++h)require(v!=bags[i][h]);}
        for(int j=0;j<sz[i];++j)for(int h=0;h<j;++h){auto [u,v]=minmax(bags[i][j],bags[i][h]);covered.push_back(uint64_t(u)*(n+1)+v);}}
    DSU dsu(k);for(int i=1;i<k;++i){int u=out.integer(1,k)-1,v=out.integer(1,k)-1;require(dsu.join(u,v));for(int j=0;j<sz[u];++j)for(int h=0;h<sz[v];++h)if(bags[u][j]==bags[v][h])++links[bags[u][j]];}
    out.end();for(int v=1;v<=n;++v)require(occ[v]>0&&links[v]==occ[v]-1);
    sort(covered.begin(),covered.end());for(auto [u,v]:roads)require(binary_search(covered.begin(),covered.end(),uint64_t(u)*(n+1)+v));
    return minimize_score(k,3.L*n,60*max(0.L,(5.L*n-k)/(2.L*n)));
});}
