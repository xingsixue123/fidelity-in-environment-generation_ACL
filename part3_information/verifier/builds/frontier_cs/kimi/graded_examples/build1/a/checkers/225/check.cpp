#include <bits/stdc++.h>
using namespace std;
static uint64_t mix(uint64_t x){x+=0x9e3779b97f4a7c15ULL;x=(x^(x>>30))*0xbf58476d1ce4e5b9ULL;x=(x^(x>>27))*0x94d049bb133111ebULL;return x^(x>>31);}
struct Node{int mn,mx;uint64_t h1,h2;};
int main(int argc,char**argv){
    auto finish=[](double p){cout<<fixed<<setprecision(6)<<"POINTS "<<max(0.0,min(100.0,p))<<'\n';return 0;};
    if(argc<3)return finish(0);error_code output_error;auto output_size=filesystem::file_size(argv[2],output_error);if(!output_error&&output_size>67108864)return finish(0);ifstream in(argv[1]),out(argv[2]);int n,q;if(!(in>>n>>q)||n<1||n>4096||q<1||q>65536)return finish(0);
    vector<int>a(n);for(int&x:a)if(!(in>>x))return finish(0);vector<pair<int,int>>req(q);for(auto&[l,r]:req)if(!(in>>l>>r)||l<1||l>r||r>n)return finish(0);
    vector<uint64_t>h1(n+1),h2(n+1);for(int i=1;i<=n;++i){h1[i]=mix(0x123456789abcdef0ULL+i);h2[i]=mix(0xfedcba9876543210ULL+7*i);}
    int cnt;if(!(out>>cnt)||cnt<n||cnt>2200000)return finish(0);vector<Node>nodes(cnt+1);
    for(int i=1;i<=n;++i)nodes[i]={a[i-1],a[i-1],h1[a[i-1]],h2[a[i-1]]};
    for(int id=n+1;id<=cnt;++id){int u,v;if(!(out>>u>>v)||u<1||v<1||u>=id||v>=id||nodes[u].mx>=nodes[v].mn)return finish(0);nodes[id]={min(nodes[u].mn,nodes[v].mn),max(nodes[u].mx,nodes[v].mx),nodes[u].h1+nodes[v].h1,nodes[u].h2+nodes[v].h2};}
    for(auto [l,r]:req){int id;if(!(out>>id)||id<1||id>cnt)return finish(0);uint64_t s1=0,s2=0;int mn=n+1,mx=0;for(int i=l-1;i<r;++i){int x=a[i];s1+=h1[x];s2+=h2[x];mn=min(mn,x);mx=max(mx,x);}if(nodes[id].mn!=mn||nodes[id].mx!=mx||nodes[id].h1!=s1||nodes[id].h2!=s2)return finish(0);}
    string extra;if(out>>extra)return finish(0);double low=100.0*(1.0-cnt/2200000.0);if(low<=60)return finish(max(0.0,low));return finish(min(100.0,60.0+log(880000.0/cnt)));
}
