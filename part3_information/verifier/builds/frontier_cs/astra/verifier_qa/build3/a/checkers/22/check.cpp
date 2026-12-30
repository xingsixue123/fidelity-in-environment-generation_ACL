#include "common.hpp"
struct Bag{array<int,4>v{};int size=0;};
static uint64_t key(int a,int b){if(a>b)swap(a,b);return (uint64_t(a)<<32)|unsigned(b);}
int main(int argc,char**argv){return checkedMain(argc,argv,[](Reader&in,Reader&out,const char*){
    int n=in.integer(4,100000);vector<uint64_t>roads;vector<int>degree(n+1);
    for(int i=2;i<=n;++i){int p=in.integer(1,i-1);roads.push_back(key(i,p));++degree[i];++degree[p];}
    vector<int>leaves;for(int i=1;i<=n;++i)if(degree[i]==1)leaves.push_back(i);
    for(size_t i=0;i<leaves.size();++i)roads.push_back(key(leaves[i],leaves[(i+1)%leaves.size()]));
    sort(roads.begin(),roads.end());roads.erase(unique(roads.begin(),roads.end()),roads.end());vector<bool>covered(roads.size());
    int k=out.integer(1,4*n);vector<Bag>bags(k);vector<int>occur(n+1),links(n+1);
    for(auto&bag:bags){
        long long count=out.integer(0,LLONG_MAX);
        for(long long j=0;j<count;++j){int v=out.integer(1,n);bool found=false;for(int t=0;t<bag.size;++t)if(bag.v[t]==v)found=true;
            if(!found){need(bag.size<4);bag.v[bag.size++]=v;++occur[v];}
        }
        sort(bag.v.begin(),bag.v.begin()+bag.size);
        for(int i=0;i<bag.size;++i)for(int j=0;j<i;++j){auto e=key(bag.v[i],bag.v[j]);auto it=lower_bound(roads.begin(),roads.end(),e);if(it!=roads.end()&&*it==e)covered[it-roads.begin()]=true;}
    }
    DSU dsu(k);
    for(int i=1;i<k;++i){int a=out.integer(1,k)-1,b=out.integer(1,k)-1;need(dsu.join(a,b));
        int x=0,y=0;while(x<bags[a].size&&y<bags[b].size){int u=bags[a].v[x],v=bags[b].v[y];if(u==v){++links[u];++x;++y;}else if(u<v)++x;else ++y;}
    }
    need(out.end());for(int i=1;i<=n;++i)need(occur[i]>0&&links[i]==occur[i]-1);for(bool b:covered)need(b);
    return minimizing(k,3.0*n,60.0*(5*n-k)/(2*n));
});}
