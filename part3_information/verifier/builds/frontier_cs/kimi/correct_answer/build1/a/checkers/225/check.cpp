#include <bits/stdc++.h>
using namespace std;
struct R{FILE*f;bool bad=false;R(const char*p){f=fopen(p,"rb");if(!f)bad=true;}~R(){if(f)fclose(f);}bool tok(string&s){s.clear();if(bad)return 0;int c;do{c=fgetc(f);if(c==EOF)return 0;}while(isspace(c));do{if(s.size()>100000){bad=true;return 0;}s+=char(c);c=fgetc(f);}while(c!=EOF&&!isspace(c));return 1;}bool num(long long&x){string s;if(!tok(s))return 0;auto z=from_chars(s.data(),s.data()+s.size(),x);return z.ec==errc()&&z.ptr==s.data()+s.size();}};
static uint64_t smix(uint64_t x){x+=0x9e3779b97f4a7c15ULL;x=(x^(x>>30))*0xbf58476d1ce4e5b9ULL;x=(x^(x>>27))*0x94d049bb133111ebULL;return x^(x>>31);}
int main(int argc,char**argv){
    if(argc<3){cout<<"POINTS 0\n";return 0;}ifstream in(argv[1]);int n,q;if(!(in>>n>>q)){cout<<"POINTS 0\n";return 0;}vector<int>a(n);for(int&x:a)in>>x;vector<int>ls(q),rs(q);for(int i=0;i<q;i++)in>>ls[i]>>rs[i];
    uint64_t seed=random_device{}()^chrono::high_resolution_clock::now().time_since_epoch().count();vector<uint64_t>h1(n+1),h2(n+1),p1(n+1),p2(n+1);
    for(int i=1;i<=n;i++){h1[i]=smix(seed+2*i);h2[i]=smix(seed+2*i+1);}
    for(int i=0;i<n;i++){p1[i+1]=p1[i]^h1[a[i]];p2[i+1]=p2[i]^h2[a[i]];}
    R out(argv[2]);long long cnt;if(!out.num(cnt)||cnt<n||cnt>2200000){cout<<"POINTS 0\n";return 0;}
    vector<int>mn(cnt),mx(cnt),sz(cnt);vector<uint64_t>x1(cnt),x2(cnt);
    for(int i=0;i<n;i++){mn[i]=mx[i]=a[i];sz[i]=1;x1[i]=h1[a[i]];x2[i]=h2[a[i]];}
    for(int id=n;id<cnt;id++){
        long long u,v;if(!out.num(u)||!out.num(v)||u<1||v<1||u>id||v>id){cout<<"POINTS 0\n";return 0;}u--;v--;
        if(mx[u]>=mn[v]){cout<<"POINTS 0\n";return 0;}mn[id]=mn[u];mx[id]=mx[v];sz[id]=sz[u]+sz[v];x1[id]=x1[u]^x1[v];x2[id]=x2[u]^x2[v];
    }
    for(int i=0;i<q;i++){
        long long id;if(!out.num(id)||id<1||id>cnt){cout<<"POINTS 0\n";return 0;}id--;int len=rs[i]-ls[i]+1;
        if(sz[id]!=len||x1[id]!=(p1[rs[i]]^p1[ls[i]-1])||x2[id]!=(p2[rs[i]]^p2[ls[i]-1])){cout<<"POINTS 0\n";return 0;}
    }
    string extra;if(out.tok(extra)){cout<<"POINTS 0\n";return 0;}double low=100*(1-double(cnt)/2200000);double pts=low<=60?max(0.0,low):min(100.0,60+log(880000.0/cnt));cout<<setprecision(12)<<"POINTS "<<pts<<"\n";
}
