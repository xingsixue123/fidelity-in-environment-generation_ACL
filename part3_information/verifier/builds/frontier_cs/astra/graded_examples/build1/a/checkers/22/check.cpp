#include "common.hpp"
double check(int argc,char **argv){
    require(argc==4);Reader in(argv[1]),out(argv[2]);int n=in.integer(4,100000);vector<int>degree(n+1),leaves;vector<pair<int,int>>roads;
    for(int v=2;v<=n;v++){int p=in.integer(1,v-1);roads.push_back({p,v});++degree[p];++degree[v];}
    for(int v=1;v<=n;v++)if(degree[v]==1)leaves.push_back(v);
    for(size_t i=0;i<leaves.size();i++)roads.push_back({leaves[i],leaves[(i+1)%leaves.size()]});
    int k=out.integer(1,4*n);vector<array<int,4>>bags(k);vector<int>sz(k),occ(n+1),shared(n+1);vector<uint64_t>pairs;pairs.reserve(6ull*k);
    auto key=[&](int u,int v){if(u>v)swap(u,v);return uint64_t(u)*(n+1)+v;};
    for(int i=0;i<k;i++){
        sz[i]=out.integer(0,4);for(int j=0;j<sz[i];j++)bags[i][j]=out.integer(1,n);
        sort(bags[i].begin(),bags[i].begin()+sz[i]);
        for(int j=0;j<sz[i];j++){require(!j||bags[i][j]!=bags[i][j-1]);++occ[bags[i][j]];for(int l=0;l<j;l++)pairs.push_back(key(bags[i][j],bags[i][l]));}
    }
    DSU dsu(k);
    for(int i=1;i<k;i++){
        int a=out.integer(1,k)-1,b=out.integer(1,k)-1;require(dsu.join(a,b));
        for(int j=0;j<sz[a];j++)for(int l=0;l<sz[b];l++)if(bags[a][j]==bags[b][l])++shared[bags[a][j]];
    }
    out.end();for(int v=1;v<=n;v++)require(occ[v]>0&&shared[v]==occ[v]-1);
    sort(pairs.begin(),pairs.end());for(auto [a,b]:roads)require(binary_search(pairs.begin(),pairs.end(),key(a,b)));
    return minimizing(k,3*n,60*max(0.0,double(5*n-k)/(2*n)));
}
int main(int argc,char **argv){try{points(check(argc,argv));}catch(...){points(0);}}
