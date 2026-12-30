#include <bits/stdc++.h>
using namespace std;
struct Reader{FILE*f;Reader(const char*p){f=fopen(p,"rb");}bool token(string&s){s.clear();if(!f)return false;int c;do c=fgetc(f);while(c!=EOF&&isspace(c));if(c==EOF)return false;do{if(s.size()>=1048576)return true;s+=char(c);c=fgetc(f);}while(c!=EOF&&!isspace(c));return true;}};
bool integer(Reader&in,long long&v){string s;if(!in.token(s))return false;size_t p=0;bool neg=false;if(s[p]=='-'){neg=true;if(++p==s.size())return false;}if(s[p]=='0'&&p+1<s.size())return false;unsigned long long x=0,lim=neg?9223372036854775808ULL:9223372036854775807ULL;for(;p<s.size();++p){if(s[p]<'0'||s[p]>'9')return false;unsigned d=s[p]-'0';if(x>(lim-d)/10)return false;x=x*10+d;}if(neg&&x==0)return false;v=neg?(x==9223372036854775808ULL?LLONG_MIN:-(long long)x):(long long)x;return true;}
int main(int argc,char**argv){
    if(argc<4){puts("POINTS 0");return 0;}Reader in(argv[1]),out(argv[2]),ref(argv[3]);long long n,m,R;
    if(!integer(in,n)||!integer(in,m)||!integer(ref,R)||R<=0){puts("POINTS 0");return 0;}
    vector<pair<int,int>>edges(m);for(auto &e:edges){long long u,v;if(!integer(in,u)||!integer(in,v)){puts("POINTS 0");return 0;}e={u,v};}
    vector<unsigned char>chosen(n+1);long long k=0;
    for(int i=1;i<=n;++i){long long x;if(!integer(out,x)||(x!=0&&x!=1)){puts("POINTS 0");return 0;}chosen[i]=x;k+=x;}
    string extra;if(out.token(extra)){puts("POINTS 0");return 0;}
    for(auto [u,v]:edges)if(chosen[u]&&chosen[v]){puts("POINTS 0");return 0;}
    double low=60.0*k/R;double points=low<=60?max(0.0,low):min(100.0,60+log((double)k/R));printf("POINTS %.10f\n",points);
}
