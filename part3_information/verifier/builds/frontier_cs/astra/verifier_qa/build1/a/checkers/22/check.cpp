#include "common.hpp"
int main(int argc,char **argv) { return run_checker(argc,argv,[](char **a) {
    Reader in(a[1]),out(a[2]);int n=in.integer(4,100000);vector<pair<int,int>> roads;vector<int> degree(n+1);
    for(int v=2;v<=n;++v){int u=in.integer(1,v-1);roads.emplace_back(u,v);++degree[u];++degree[v];}
    vector<int> leaves;for(int i=1;i<=n;++i)if(degree[i]==1)leaves.push_back(i);
    for(size_t i=0;i<leaves.size();++i)roads.emplace_back(leaves[i],leaves[(i+1)%leaves.size()]);
    int k=out.integer(1,4*n);vector<array<int,4>> bags(k);vector<int> count(n+1),joined(n+1);
    vector<uint64_t> covered;covered.reserve(6ull*k);
    auto key=[&](int u,int v){if(u>v)swap(u,v);return uint64_t(u)*(n+1)+v;};
    for(int i=0;i<k;++i){bags[i].fill(0);long long z=out.integer();require(z>=0 && z<=128ll*1024*1024);int len=0;
        for(long long j=0;j<z;++j){int v=out.integer(1,n);bool exists=false;for(int t=0;t<len;++t)exists|=bags[i][t]==v;
            if(!exists){require(len<4);bags[i][len++]=v;++count[v];}}
        sort(bags[i].begin(),bags[i].end());
        for(int u=0;u<4;++u)if(bags[i][u])for(int v=u+1;v<4;++v)covered.push_back(key(bags[i][u],bags[i][v]));}
    DSU tree(k);
    for(int i=1;i<k;++i){int u=out.integer(1,k)-1,v=out.integer(1,k)-1;require(tree.join(u,v));
        for(int j:bags[u])if(j && find(bags[v].begin(),bags[v].end(),j)!=bags[v].end())++joined[j];}
    require(out.end());for(int i=1;i<=n;++i)require(count[i]>0 && joined[i]==count[i]-1);
    sort(covered.begin(),covered.end());for(auto [u,v]:roads)require(binary_search(covered.begin(),covered.end(),key(u,v)));
    return minimizing(k,3*n,60*max(0.0,double(5*n-k)/(2*n)));
}); }
