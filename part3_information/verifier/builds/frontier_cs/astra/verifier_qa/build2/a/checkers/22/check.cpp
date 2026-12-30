#include "common.hpp"
uint64_t key(int a,int b){if(a>b)swap(a,b);return (uint64_t(a)<<32)|unsigned(b);}
double check(const char *ip,const char *op,const char*) {
    Reader in(ip),out(op);int n=in.integer(4,100000);vector<int>deg(n+1);
    unordered_map<uint64_t,bool> roads;roads.reserve(3*n);
    for(int i=2;i<=n;++i){int p=in.integer(1,i-1);++deg[i];++deg[p];roads[key(i,p)]=false;}
    vector<int>leaves;for(int i=1;i<=n;++i)if(deg[i]==1)leaves.push_back(i);
    for(size_t i=0;i<leaves.size();++i)roads[key(leaves[i],leaves[(i+1)%leaves.size()])]=false;
    int k=out.integer(1,4*n);vector<array<int,4>>bags(k);vector<int>sz(k),occ(n+1),connections(n+1);
    for(int i=0;i<k;++i){
        int raw=out.integer(0,64*1024*1024);
        for(int j=0;j<raw;++j){int v=out.integer(1,n);bool exists=false;for(int h=0;h<sz[i];++h)exists|=bags[i][h]==v;
            if(!exists){require(sz[i]<4);bags[i][sz[i]++]=v;++occ[v];}}
        sort(bags[i].begin(),bags[i].begin()+sz[i]);
        for(int a=0;a<sz[i];++a)for(int b=a+1;b<sz[i];++b){auto it=roads.find(key(bags[i][a],bags[i][b]));if(it!=roads.end())it->second=true;}
    }
    DSU dsu(k);
    for(int i=1;i<k;++i){int a=out.integer(1,k)-1,b=out.integer(1,k)-1;require(dsu.join(a,b));
        for(int x=0,y=0;x<sz[a]&&y<sz[b];){int u=bags[a][x],v=bags[b][y];if(u==v){++connections[u];++x;++y;}else if(u<v)++x;else ++y;}
    }
    out.end();for(auto [e,covered]:roads)require(covered);
    for(int v=1;v<=n;++v)require(occ[v]>0&&connections[v]==occ[v]-1);
    return minimize_score(k,3.0*n,60.0*(5.0*n-k)/(2.0*n));
}
