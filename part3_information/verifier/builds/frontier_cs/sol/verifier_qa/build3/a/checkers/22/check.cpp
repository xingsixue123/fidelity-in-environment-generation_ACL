#include "../common.hpp"
static uint64_t key(int a,int b){if(a>b)swap(a,b);return (uint64_t(a)<<32)|unsigned(b);}
struct DSU{vector<int> p,s;DSU(int n):p(n+1),s(n+1,1){iota(p.begin(),p.end(),0);}int root(int x){while(x!=p[x]){p[x]=p[p[x]];x=p[x];}return x;}bool unite(int a,int b){a=root(a);b=root(b);if(a==b)return false;if(s[a]<s[b])swap(a,b);p[b]=a;s[a]+=s[b];return true;}};
int main(int argc,char**argv){
    if(argc<4||tooLarge(argv[2],64'000'000)){answer(0);return 0;}
    Scan in(argv[1]),out(argv[2]);long long z;
    if(!in.integer(z)){answer(0);return 0;}int n=z;
    vector<int> par(n+1),deg(n+1);
    unordered_set<uint64_t> need;need.reserve(2*n);
    for(int i=2;i<=n;i++){if(!in.integer(z)){answer(0);return 0;}par[i]=z;deg[i]++;deg[par[i]]++;need.insert(key(i,par[i]));}
    vector<int> leaves;for(int i=1;i<=n;i++)if(deg[i]==1)leaves.push_back(i);
    for(int i=0;i<(int)leaves.size();i++)need.insert(key(leaves[i],leaves[(i+1)%leaves.size()]));
    if(!out.integer(z)||z<1||z>4LL*n){answer(0);return 0;}int k=z;
    vector<array<int,4>> bags(k+1);vector<unsigned char> sizes(k+1);
    vector<int> count(n+1),links(n+1);
    for(int i=1;i<=k;i++){
        if(!out.integer(z)||z<0||z>1000000){answer(0);return 0;}int raw=z;
        vector<int> b; b.reserve(min(raw,5));
        for(int j=0;j<raw;j++){
            if(!out.integer(z)||z<1||z>n){answer(0);return 0;}
            if(find(b.begin(),b.end(),int(z))==b.end()){b.push_back(z);if(b.size()>4){answer(0);return 0;}}
        }
        sizes[i]=b.size();for(int t=0;t<(int)b.size();t++){bags[i][t]=b[t];count[b[t]]++;}
        for(int a=0;a<(int)b.size();a++)for(int c=0;c<a;c++)need.erase(key(b[a],b[c]));
    }
    DSU d(k);
    for(int i=1;i<k;i++){
        long long a,b;if(!out.integer(a)||!out.integer(b)||a<1||b<1||a>k||b>k||!d.unite(a,b)){answer(0);return 0;}
        for(int x=0;x<sizes[a];x++)for(int y=0;y<sizes[b];y++)if(bags[a][x]==bags[b][y])links[bags[a][x]]++;
    }
    if(!out.end()||!need.empty()){answer(0);return 0;}
    for(int j=1;j<=n;j++)if(count[j]<1||links[j]!=count[j]-1){answer(0);return 0;}
    double low=60*max(0.0,(5.0*n-k)/(2.0*n));answer(minscore(k,3.0*n,low));
}
