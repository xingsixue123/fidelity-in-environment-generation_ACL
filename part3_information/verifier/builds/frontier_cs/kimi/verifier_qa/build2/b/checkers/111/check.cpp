#include <bits/stdc++.h>
using namespace std;
struct Reader{FILE*f;Reader(const char*p){f=fopen(p,"rb");}bool token(string&s){s.clear();if(!f)return false;int c;do c=fgetc(f);while(c!=EOF&&isspace(c));if(c==EOF)return false;do{if(s.size()>=1048576)return true;s+=char(c);c=fgetc(f);}while(c!=EOF&&!isspace(c));return true;}};
bool integer(Reader&in,long long&v){string s;if(!in.token(s))return false;size_t p=0;bool neg=false;if(s[p]=='-'){neg=true;if(++p==s.size())return false;}if(s[p]=='0'&&p+1<s.size())return false;unsigned long long x=0,lim=neg?9223372036854775808ULL:9223372036854775807ULL;for(;p<s.size();++p){if(s[p]<'0'||s[p]>'9')return false;unsigned d=s[p]-'0';if(x>(lim-d)/10)return false;x=x*10+d;}if(neg&&x==0)return false;v=neg?(x==9223372036854775808ULL?LLONG_MIN:-(long long)x):(long long)x;return true;}
int main(int argc,char**argv){
    if(argc<4){puts("POINTS 0");return 0;}Reader in(argv[1]),out(argv[2]),ref(argv[3]);long long n,m,R;
    if(!integer(in,n)||!integer(ref,R)||!integer(out,m)||m<0||m>n){puts("POINTS 0");return 0;}
    int bits=1;while((1LL<<bits)<=n)++bits;unsigned long long space=1ULL<<bits;
    if((unsigned long long)m*(m-1)/2>space){puts("POINTS 0");return 0;}
    vector<unsigned long long> present((n+64)/64),xors(space/64);vector<int>a(m);
    for(int i=0;i<m;++i){long long x;if(!integer(out,x)||x<1||x>n||(present[x>>6]>>(x&63)&1)){puts("POINTS 0");return 0;}present[x>>6]|=1ULL<<(x&63);a[i]=x;}
    string extra;if(out.token(extra)){puts("POINTS 0");return 0;}
    for(int i=0;i<m;++i)for(int j=0;j<i;++j){unsigned x=a[i]^a[j];auto bit=1ULL<<(x&63);if(xors[x>>6]&bit){puts("POINTS 0");return 0;}xors[x>>6]|=bit;}
    double low=60.0*m/R;double points=low<=60?low:min(100.0,60+log((double)m/R));printf("POINTS %.10f\n",points);
}
