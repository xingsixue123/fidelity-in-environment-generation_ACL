#include <bits/stdc++.h>
using namespace std;
static uint64_t rng(uint64_t &s){s+=0x9e3779b97f4a7c15ULL;uint64_t z=s;z=(z^(z>>30))*0xbf58476d1ce4e5b9ULL;z=(z^(z>>27))*0x94d049bb133111ebULL;return z^(z>>31);}
int main(int argc,char**argv){
    if(argc<4){cout<<"POINTS 0\n";return 0;}
    ifstream in(argv[1]),out(argv[2]);out.seekg(0,ios::end);
    if(out.tellg()>80000000){cout<<"POINTS 0\n";return 0;}out.seekg(0);
    int n,q;if(!(in>>n>>q))return 1;
    vector<int>a(n+1);for(int i=1;i<=n;i++)in>>a[i];
    vector<pair<int,int>>queries(q);for(auto &[l,r]:queries)in>>l>>r;
    int cnt;if(!(out>>cnt)||cnt<n||cnt>2200000){cout<<"POINTS 0\n";return 0;}
    vector<uint64_t> h1(cnt+1),h2(cnt+1),pref1(n+1),pref2(n+1);
    vector<uint16_t> lo(cnt+1),hi(cnt+1),sz(cnt+1);
    uint64_t seed=123456789;vector<uint64_t>w1(n+1),w2(n+1);
    for(int i=1;i<=n;i++){w1[i]=rng(seed);w2[i]=rng(seed);}
    for(int i=1;i<=n;i++){lo[i]=hi[i]=a[i];sz[i]=1;h1[i]=w1[a[i]];h2[i]=w2[a[i]];pref1[i]=pref1[i-1]+h1[i];pref2[i]=pref2[i-1]+h2[i];}
    for(int i=n+1;i<=cnt;i++){
        int u,v;if(!(out>>u>>v)||u<1||v<1||u>=i||v>=i||hi[u]>=lo[v]){cout<<"POINTS 0\n";return 0;}
        lo[i]=lo[u];hi[i]=hi[v];sz[i]=sz[u]+sz[v];h1[i]=h1[u]+h1[v];h2[i]=h2[u]+h2[v];
    }
    for(auto [l,r]:queries){
        int id;if(!(out>>id)||id<1||id>cnt||sz[id]!=r-l+1||h1[id]!=pref1[r]-pref1[l-1]||h2[id]!=pref2[r]-pref2[l-1]){cout<<"POINTS 0\n";return 0;}
    }
    out>>ws;if(out.peek()!=char_traits<char>::eof()){cout<<"POINTS 0\n";return 0;}
    double low=100*(1.0-double(cnt)/2200000.0);
    double score=low<=60?max(0.0,low):min(100.0,60+log(880000.0/cnt));
    cout<<fixed<<setprecision(12)<<"POINTS "<<score<<'\n';
}
