#include <bits/stdc++.h>
using namespace std;
struct Reader{FILE*f;Reader(const char*p){f=fopen(p,"rb");}bool token(string&s){s.clear();if(!f)return false;int c;do c=fgetc(f);while(c!=EOF&&isspace(c));if(c==EOF)return false;do{if(s.size()>=1048576)return true;s+=char(c);c=fgetc(f);}while(c!=EOF&&!isspace(c));return true;}};
bool integer(Reader&in,long long&v){string s;if(!in.token(s))return false;size_t p=0;bool neg=false;if(s[p]=='-'){neg=true;if(++p==s.size())return false;}if(s[p]=='0'&&p+1<s.size())return false;unsigned long long x=0,lim=neg?9223372036854775808ULL:9223372036854775807ULL;for(;p<s.size();++p){if(s[p]<'0'||s[p]>'9')return false;unsigned d=s[p]-'0';if(x>(lim-d)/10)return false;x=x*10+d;}if(neg&&x==0)return false;v=neg?(x==9223372036854775808ULL?LLONG_MIN:-(long long)x):(long long)x;return true;}
bool realnum(Reader&in,double&v){string s;if(!in.token(s))return false;size_t i=0;if(i<s.size()&&(s[i]=='+'||s[i]=='-'))++i;bool digit=false,dot=false;while(i<s.size()&&(isdigit((unsigned char)s[i])||s[i]=='.')){if(s[i]=='.'){if(dot)return false;dot=true;}else digit=true;++i;}if(!digit)return false;if(i<s.size()&&(s[i]=='e'||s[i]=='E')){++i;if(i<s.size()&&(s[i]=='+'||s[i]=='-'))++i;size_t st=i;while(i<s.size()&&isdigit((unsigned char)s[i]))++i;if(i==st)return false;}if(i!=s.size())return false;char*e;v=strtod(s.c_str(),&e);return *e==0&&isfinite(v);}
int main(int argc,char**argv){
    if(argc<4){puts("POINTS 0");return 0;}Reader in(argv[1]),out(argv[2]),ref(argv[3]);long long n,m,R,V;double B,H;
    if(!integer(in,n)||!realnum(ref,B)||!realnum(ref,H)){puts("POINTS 0");return 0;}
    vector<int>a(n);for(int&i:a){long long x;if(!integer(in,x)){puts("POINTS 0");return 0;}i=x;}
    if(!integer(in,m)){puts("POINTS 0");return 0;}vector<pair<int,int>>jerry(m);
    for(auto&e:jerry){long long x,y;if(!integer(in,x)||!integer(in,y)){puts("POINTS 0");return 0;}e={x,y};}
    if(!integer(out,R)||R<0||R>m){puts("POINTS 0");return 0;}
    vector<pair<int,int>>moves(R);long long distance=0;
    for(int k=0;k<R;++k){long long u,v;if(!integer(out,u)||!integer(out,v)||u<0||u>=n||v<0||v>=n){puts("POINTS 0");return 0;}moves[k]={u,v};distance+=llabs(u-v);}
    if(!integer(out,V)){puts("POINTS 0");return 0;}string extra;if(out.token(extra)){puts("POINTS 0");return 0;}
    if(V!=R*distance){puts("POINTS 0");return 0;}
    for(int k=0;k<R;++k){swap(a[jerry[k].first],a[jerry[k].second]);swap(a[moves[k].first],moves[k].second);}
    for(int i=0;i<n;++i)if(a[i]!=i){puts("POINTS 0");return 0;}
    double points;if(V==0)points=100;else{double low=60*max(0.0,(B-(double)V)/(B-H));points=low<=60?low:min(100.0,60+log(H/(double)V));}printf("POINTS %.10f\n",points);
}
