#include "../common.hpp"
int main(int argc,char**argv){return run_checker(argc,argv,[](char**a){
    Reader in(a[1]),out(a[2]);int n=in.integer(4,100000);vector<int>deg(n+1);vector<uint64_t>needed;
    auto key=[](int x,int y){if(x>y)swap(x,y);return (uint64_t(x)<<32)|unsigned(y);};
    for(int v=2;v<=n;++v){int u=in.integer(1,v-1);++deg[u];++deg[v];needed.push_back(key(u,v));}
    vector<int>leaves;for(int v=1;v<=n;++v)if(deg[v]==1)leaves.push_back(v);
    for(size_t i=0;i<leaves.size();++i)needed.push_back(key(leaves[i],leaves[(i+1)%leaves.size()]));
    int k=out.integer(1,4*n);vector<array<int,4>>bags(k);vector<int>sz(k),occ(n+1),links(n+1);vector<uint64_t>covered;covered.reserve(6*k);
    for(int i=0;i<k;++i){sz[i]=out.integer(0,4);for(int j=0;j<sz[i];++j){int v=out.integer(1,n);for(int t=0;t<j;++t)require(v!=bags[i][t]);bags[i][j]=v;++occ[v];for(int t=0;t<j;++t)covered.push_back(key(v,bags[i][t]));}}
    DSU d(k);for(int e=0;e<k-1;++e){int u=out.integer(1,k)-1,v=out.integer(1,k)-1;require(d.join(u,v));for(int i=0;i<sz[u];++i)for(int j=0;j<sz[v];++j)if(bags[u][i]==bags[v][j])++links[bags[u][i]];}
    out.end();for(int v=1;v<=n;++v)require(occ[v]>0&&links[v]==occ[v]-1);
    sort(covered.begin(),covered.end());for(auto e:needed)require(binary_search(covered.begin(),covered.end(),e));
    return minimizing(k,3.0*n,60*max(0.0,(5.0*n-k)/(2*n)));
});}
