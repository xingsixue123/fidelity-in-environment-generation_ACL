#include "../common.hpp"
struct Node{uint64_t h1,h2;int lo,hi,sz;};
static uint64_t mix(uint64_t x){x+=0x9e3779b97f4a7c15ULL;x=(x^(x>>30))*0xbf58476d1ce4e5b9ULL;x=(x^(x>>27))*0x94d049bb133111ebULL;return x^(x>>31);}
int main(int argc,char**argv){
    if(argc<4||tooLarge(argv[2],80'000'000)){answer(0);return 0;}Scan in(argv[1]),out(argv[2]);long long z;
    if(!in.integer(z)){answer(0);return 0;}int n=z;
    if(!in.integer(z)){answer(0);return 0;}int q=z;
    vector<Node> nodes;nodes.reserve(2200001);nodes.push_back({});
    vector<uint64_t> pre1(n+1),pre2(n+1);
    for(int i=1;i<=n;i++){
        if(!in.integer(z)){answer(0);return 0;}int v=z;
        uint64_t a=mix(uint64_t(v)^0xa7c42f31d92b7e01ULL),b=mix(uint64_t(v)^0x9c3d1be8f70a5624ULL);
        nodes.push_back({a,b,v,v,1});pre1[i]=pre1[i-1]^a;pre2[i]=pre2[i-1]^b;
    }
    vector<pair<int,int>> queries(q);
    for(auto& p:queries){if(!in.integer(z)){answer(0);return 0;}p.first=z;if(!in.integer(z)){answer(0);return 0;}p.second=z;}
    if(!out.integer(z)||z<n||z>2200000){answer(0);return 0;}int cnt=z;
    for(int i=n+1;i<=cnt;i++){
        long long u,v;if(!out.integer(u)||!out.integer(v)||u<1||v<1||u>=i||v>=i){answer(0);return 0;}
        const Node &a=nodes[u],&b=nodes[v];
        if(a.hi>=b.lo){answer(0);return 0;}
        nodes.push_back({a.h1^b.h1,a.h2^b.h2,a.lo,b.hi,a.sz+b.sz});
    }
    for(auto [l,r]:queries){
        if(!out.integer(z)||z<1||z>cnt){answer(0);return 0;}
        const Node &a=nodes[z];
        if(a.sz!=r-l+1||a.h1!=(pre1[r]^pre1[l-1])||a.h2!=(pre2[r]^pre2[l-1])){answer(0);return 0;}
    }
    if(!out.end()){answer(0);return 0;}
    double low=100.0*(1.0-cnt/2200000.0);answer(minscore(cnt,880000,low));
}
