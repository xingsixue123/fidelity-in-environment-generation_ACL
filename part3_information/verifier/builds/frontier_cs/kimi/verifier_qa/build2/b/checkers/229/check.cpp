#include <bits/stdc++.h>
using namespace std;
struct Reader{FILE*f;Reader(const char*p){f=fopen(p,"rb");}bool token(string&s){s.clear();if(!f)return false;int c;do c=fgetc(f);while(c!=EOF&&isspace(c));if(c==EOF)return false;do{if(s.size()>=1048576)return true;s+=char(c);c=fgetc(f);}while(c!=EOF&&!isspace(c));return true;}};
bool integer(Reader&in,long long&v){string s;if(!in.token(s))return false;size_t p=0;bool neg=false;if(s[p]=='-'){neg=true;if(++p==s.size())return false;}if(s[p]=='0'&&p+1<s.size())return false;unsigned long long x=0,lim=neg?9223372036854775808ULL:9223372036854775807ULL;for(;p<s.size();++p){if(s[p]<'0'||s[p]>'9')return false;unsigned d=s[p]-'0';if(x>(lim-d)/10)return false;x=x*10+d;}if(neg&&x==0)return false;v=neg?(x==9223372036854775808ULL?LLONG_MIN:-(long long)x):(long long)x;return true;}
int main(int argc,char**argv){
    if(argc<3){puts("POINTS 0");return 0;}Reader in(argv[1]),out(argv[2]);long long n,x,claim;
    if(!integer(in,n)||!integer(in,x)){puts("POINTS 0");return 0;}vector<long long>a(n);for(auto&i:a)if(!integer(in,i)){puts("POINTS 0");return 0;}
    if(!integer(out,claim)){puts("POINTS 0");return 0;}
    vector<array<long long,3>>ops(10);for(auto&op:ops)for(auto&v:op)if(!integer(out,v)){puts("POINTS 0");return 0;}
    string extra;if(out.token(extra)){puts("POINTS 0");return 0;}
    for(auto op:ops){long long l=op[0],r=op[1],d=op[2];if(l<1||r<l||r>n||d < -x||d>x){puts("POINTS 0");return 0;}for(long long i=l-1;i<r;++i)a[i]+=d;}
    vector<long long>tails;for(long long v:a){auto it=lower_bound(tails.begin(),tails.end(),v);if(it==tails.end())tails.push_back(v);else*it=v;}
    long long len=tails.size();if(claim!=len){puts("POINTS 0");return 0;}
    double low=100.0*len/n;double points=low<=60?max(0.0,low):min(100.0,60+log((double)len/(0.6*n)));printf("POINTS %.10f\n",points);
}
