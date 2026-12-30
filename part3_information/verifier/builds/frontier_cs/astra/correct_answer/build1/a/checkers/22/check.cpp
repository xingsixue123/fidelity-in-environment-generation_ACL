#include "common.hpp"
struct DSU {
    vector<int> p;
    DSU(int n):p(n,-1){}
    int root(int x){while(p[x]>=0){if(p[p[x]]>=0)p[x]=p[p[x]]; x=p[x];}return x;}
    bool join(int a,int b){a=root(a); b=root(b); if(a==b)return false; if(p[a]>p[b])swap(a,b); p[a]+=p[b]; p[b]=a; return true;}
};
long double solve(char** av) {
    Tokens in(av[1],2<<20),out(av[2],64<<20);
    int n=in.integer(4,100000); vector<pair<int,int>> edges; vector<int> degree(n+1);
    for(int i=2;i<=n;++i){int p=in.integer(1,i-1); edges.emplace_back(p,i); ++degree[p]; ++degree[i];}
    vector<int> leaves; for(int i=1;i<=n;++i)if(degree[i]==1)leaves.push_back(i);
    for(size_t i=0;i<leaves.size();++i)edges.emplace_back(leaves[i],leaves[(i+1)%leaves.size()]);
    int k=out.integer(1,4*n);
    vector<array<int,4>> bags(k); vector<int> sizes(k),occ(n+1),links(n+1);
    vector<uint64_t> covered; covered.reserve(6*k);
    auto key=[&](int a,int b){if(a>b)swap(a,b); return uint64_t(a)*(n+1)+b;};
    for(int i=0;i<k;++i) {
        int s=sizes[i]=out.integer(0,4);
        for(int j=0;j<s;++j){int v=bags[i][j]=out.integer(1,n); ++occ[v]; for(int h=0;h<j;++h){need(bags[i][h]!=v); covered.push_back(key(v,bags[i][h]));}}
    }
    DSU dsu(k);
    for(int i=1;i<k;++i) {
        int a=out.integer(1,k)-1,b=out.integer(1,k)-1; need(dsu.join(a,b));
        for(int j=0;j<sizes[a];++j)for(int h=0;h<sizes[b];++h)if(bags[a][j]==bags[b][h])++links[bags[a][j]];
    }
    for(int v=1;v<=n;++v)need(occ[v]>0 && links[v]==occ[v]-1);
    sort(covered.begin(),covered.end());
    for(auto [a,b]:edges)need(binary_search(covered.begin(),covered.end(),key(a,b)));
    in.finish(); out.finish(); return minimize_score(k,3.L*n,60*max(0.L,(5.L*n-k)/(2*n)));
}
int main(int c,char** v){return run_checker(c,v,solve);}
