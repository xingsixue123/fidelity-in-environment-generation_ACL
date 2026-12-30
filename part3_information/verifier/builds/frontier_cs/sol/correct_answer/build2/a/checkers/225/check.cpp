#include "../common.hpp"
static uint64_t mix(uint64_t x){x+=0x9e3779b97f4a7c15ULL;x=(x^(x>>30))*0xbf58476d1ce4e5b9ULL;x=(x^(x>>27))*0x94d049bb133111ebULL;return x^(x>>31);}
struct S{uint64_t h1,h2;int lo,hi,sz;};
int main(int argc,char**argv){try{if(argc!=4)throw 1;Reader in(argv[1],1000000),out(argv[2],70000000);int n,q,cnt;if(!in.num(n)||!in.num(q)||n<1||n>4096||q<1||q>65536)throw 1;vector<int>a(n+1);for(int i=1;i<=n;i++)if(!in.num(a[i]))throw 1;vector<pair<int,int>> req(q);for(auto &[l,r]:req)if(!in.num(l)||!in.num(r))throw 1;if(!out.num(cnt)||cnt<n||cnt>2200000)throw 1;
 vector<S>s(cnt+1);vector<uint64_t> p1(n+1),p2(n+1);for(int i=1;i<=n;i++){uint64_t h1=mix(a[i]+0x58a4e56cULL),h2=mix(a[i]+0xb9f682cbULL);s[i]={h1,h2,a[i],a[i],1};p1[i]=p1[i-1]^h1;p2[i]=p2[i-1]^h2;}
 for(int i=n+1,u,v;i<=cnt;i++){if(!out.num(u)||!out.num(v)||u<1||v<1||u>=i||v>=i||s[u].hi>=s[v].lo)throw 1;s[i]={s[u].h1^s[v].h1,s[u].h2^s[v].h2,s[u].lo,s[v].hi,s[u].sz+s[v].sz};}
 for(auto [l,r]:req){int id;if(!out.num(id)||id<1||id>cnt)throw 1;S t=s[id];if(t.sz!=r-l+1||t.h1!=(p1[r]^p1[l-1])||t.h2!=(p2[r]^p2[l-1]))throw 1;}
 if(!out.end())throw 1;double low=max(0.0,100*(1-cnt/2200000.0));points(minimize(cnt,880000,low));
 }catch(...){points(0);}}
