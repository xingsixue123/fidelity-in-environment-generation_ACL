#include "common.h"
struct DSU{vector<int> p;DSU(int n):p(n+1,-1){}int root(int x){while(p[x]>=0){if(p[p[x]]>=0)p[x]=p[p[x]];x=p[x];}return x;}bool join(int a,int b){a=root(a);b=root(b);if(a==b)return false;if(p[a]>p[b])swap(a,b);p[a]+=p[b];p[b]=a;return true;}};
int main(int argc,char** argv){return checker_main(argc,argv,[](char** a)->long double{
    Reader in(a[1]),out(a[2]);int n=in.integer(4,100000);vector<pair<int,int>> roads;vector<int> deg(n+1);
    for(int i=2;i<=n;i++){int p=in.integer(1,i-1);roads.emplace_back(p,i);deg[p]++;deg[i]++;}
    vector<int> leaves;for(int i=1;i<=n;i++)if(deg[i]==1)leaves.push_back(i);
    for(size_t i=0;i<leaves.size();i++)roads.emplace_back(leaves[i],leaves[(i+1)%leaves.size()]);
    int k=out.integer(1,4*n);vector<array<int,4>> bag(k+1);vector<int> sz(k+1),occ(n+1),links(n+1);vector<uint64_t> covered;covered.reserve(6*k);
    auto key=[&](int u,int v){if(u>v)swap(u,v);return uint64_t(u)*(n+1)+v;};
    for(int i=1;i<=k;i++){
        sz[i]=out.integer(0,4);for(int j=0;j<sz[i];j++)bag[i][j]=out.integer(1,n);
        sort(bag[i].begin(),bag[i].begin()+sz[i]);
        for(int j=0;j<sz[i];j++){require(!j||bag[i][j]!=bag[i][j-1]);occ[bag[i][j]]++;for(int l=0;l<j;l++)covered.push_back(key(bag[i][j],bag[i][l]));}
    }
    DSU dsu(k);
    for(int i=1;i<k;i++){
        int u=out.integer(1,k),v=out.integer(1,k);require(dsu.join(u,v));
        for(int x=0;x<sz[u];x++)for(int y=0;y<sz[v];y++)if(bag[u][x]==bag[v][y])links[bag[u][x]]++;
    }
    out.end();for(int i=1;i<=n;i++)require(occ[i]>0&&links[i]==occ[i]-1);
    sort(covered.begin(),covered.end());for(auto [u,v]:roads)require(binary_search(covered.begin(),covered.end(),key(u,v)));
    return minimize_score(k,3.L*n,60.L*(5.L*n-k)/(2.L*n));
});}
