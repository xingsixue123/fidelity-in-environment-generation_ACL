#include <bits/stdc++.h>
using namespace std;
struct Fast{FILE*f;Fast(const char*p){f=fopen(p,"rb");}~Fast(){if(f)fclose(f);}bool next(int&v){if(!f)return false;int c;do{c=getc_unlocked(f);}while(c!=EOF&&isspace(c));if(c==EOF)return false;bool neg=false;if(c=='-'){neg=true;c=getc_unlocked(f);}if(c<'0'||c>'9')return false;long long x=0;while(c>='0'&&c<='9'){x=x*10+c-'0';if(x>1000000000)return false;c=getc_unlocked(f);}if(c!=EOF&&!isspace(c))return false;v=neg?-x:x;return true;}bool end(){if(!f)return false;int c;do{c=getc_unlocked(f);}while(c!=EOF&&isspace(c));return c==EOF;}};
struct Sig{uint64_t a,b;int len,lo,hi;};
uint64_t mix(uint64_t x){x+=0x9e3779b97f4a7c15ULL;x=(x^(x>>30))*0xbf58476d1ce4e5b9ULL;x=(x^(x>>27))*0x94d049bb133111ebULL;return x^(x>>31);}
int main(int argc,char**argv){double ans=0;try{if(argc<4||filesystem::file_size(argv[2])>40000000)throw 1;Fast in(argv[1]),out(argv[2]);int n,q;if(!in.next(n)||!in.next(q)||n<1||n>4096||q<1||q>65536)throw 1;
 vector<int> a(n+1);vector<uint64_t> pa(n+1),pb(n+1);for(int i=1;i<=n;i++){if(!in.next(a[i])||a[i]<1||a[i]>n)throw 1;pa[i]=pa[i-1]^mix(a[i]);pb[i]=pb[i-1]^mix(a[i]+0xabcdef123456789ULL);}
 vector<pair<int,int>> req(q);for(auto &e:req)if(!in.next(e.first)||!in.next(e.second))throw 1;
 int cnt;if(!out.next(cnt)||cnt<n||cnt>2200000)throw 1;vector<Sig>s(cnt+1);for(int i=1;i<=n;i++)s[i]={mix(a[i]),mix(a[i]+0xabcdef123456789ULL),1,a[i],a[i]};
 for(int i=n+1;i<=cnt;i++){int u,v;if(!out.next(u)||!out.next(v)||u<1||v<1||u>=i||v>=i||s[u].hi>=s[v].lo)throw 1;s[i]={s[u].a^s[v].a,s[u].b^s[v].b,s[u].len+s[v].len,s[u].lo,s[v].hi};}
 for(auto [l,r]:req){int k;if(!out.next(k)||k<1||k>cnt)throw 1;const Sig &v=s[k];if(v.len!=r-l+1||v.a!=(pa[r]^pa[l-1])||v.b!=(pb[r]^pb[l-1]))throw 1;}
 if(!out.end())throw 1;
 double L=max(0.0,100.0*(1.0-cnt/2200000.0));ans=cnt==0?100:(L<=60?L:min(100.0,60+log(880000.0/cnt)));
 }catch(...){ans=0;}cout<<setprecision(12)<<"POINTS "<<ans<<'\n';}
