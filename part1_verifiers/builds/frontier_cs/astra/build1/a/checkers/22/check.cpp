#include "common.h"
int main(int argc,char** argv){return checker_main(argc,argv,[](char** a){
    Tokens in(a[1]),out(a[2]);int n=in.integer(4,100000);vector<pair<int,int>> roads;vector<int> deg(n+1);
    for(int v=2;v<=n;v++){int u=in.integer(1,v-1);roads.push_back({u,v});++deg[u];++deg[v];}in.end();
    vector<int> leaves;for(int v=1;v<=n;v++)if(deg[v]==1)leaves.push_back(v);
    for(size_t i=0;i<leaves.size();i++)roads.push_back(minmax(leaves[i],leaves[(i+1)%leaves.size()]));
    int k=out.integer(1,4*n);vector<array<int,4>> bags(k);vector<int> sz(k),occ(n+1),links(n+1);vector<uint64_t> covered;covered.reserve(size_t(k)*6);
    auto key=[&](int u,int v){return uint64_t(u)*(n+1)+v;};
    for(int i=0;i<k;i++){
        sz[i]=out.integer(0,4);for(int j=0;j<sz[i];j++)bags[i][j]=out.integer(1,n);
        sort(bags[i].begin(),bags[i].begin()+sz[i]);
        for(int j=0;j<sz[i];j++){require(j==0||bags[i][j]!=bags[i][j-1]);++occ[bags[i][j]];
            for(int l=0;l<j;l++)covered.push_back(key(bags[i][l],bags[i][j]));}
    }
    DSU dsu(k);for(int i=1;i<k;i++){
        int u=out.integer(1,k)-1,v=out.integer(1,k)-1;require(dsu.join(u,v));
        for(int x=0;x<sz[u];x++)for(int y=0;y<sz[v];y++)if(bags[u][x]==bags[v][y])++links[bags[u][x]];
    }
    out.end();for(int v=1;v<=n;v++)require(occ[v]>0&&links[v]==occ[v]-1);
    sort(covered.begin(),covered.end());for(auto [u,v]:roads)require(binary_search(covered.begin(),covered.end(),key(u,v)));
    return minimizing(k,3.0*n,60*max(0.0,double(5*n-k)/(2*n)));
});}
