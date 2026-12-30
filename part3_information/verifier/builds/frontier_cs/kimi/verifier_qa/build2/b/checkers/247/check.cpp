#include <bits/stdc++.h>
using namespace std;
struct Reader{FILE*f;Reader(const char*p){f=fopen(p,"rb");}bool token(string&s){s.clear();if(!f)return false;int c;do c=fgetc(f);while(c!=EOF&&isspace(c));if(c==EOF)return false;do{if(s.size()>=1048576)return true;s+=char(c);c=fgetc(f);}while(c!=EOF&&!isspace(c));return true;}};
bool integer(Reader&in,long long&v){string s;if(!in.token(s))return false;size_t p=0;bool neg=false;if(s[p]=='-'){neg=true;if(++p==s.size())return false;}if(s[p]=='0'&&p+1<s.size())return false;unsigned long long x=0,lim=neg?9223372036854775808ULL:9223372036854775807ULL;for(;p<s.size();++p){if(s[p]<'0'||s[p]>'9')return false;unsigned d=s[p]-'0';if(x>(lim-d)/10)return false;x=x*10+d;}if(neg&&x==0)return false;v=neg?(x==9223372036854775808ULL?LLONG_MIN:-(long long)x):(long long)x;return true;}
int main(int argc,char**argv){
    if(argc<4){puts("POINTS 0");return 0;}Reader in(argv[1]),out(argv[2]),ref(argv[3]);long long n,mstd;
    if(!integer(in,n)||!integer(ref,mstd)){puts("POINTS 0");return 0;}vector<int>a(n),b(n);long long sa=0,sb=0;
    for(int&i:a){long long x;if(!integer(in,x)){puts("POINTS 0");return 0;}i=x;sa+=x;}for(int&i:b){long long x;if(!integer(in,x)){puts("POINTS 0");return 0;}i=x;sb+=x;}
    string answer;if(!out.token(answer)){puts("POINTS 0");return 0;}for(char&c:answer)c=tolower((unsigned char)c);
    bool possible=sa==sb;
    if(answer=="no"){
        string extra;if(out.token(extra)||possible){puts("POINTS 0");return 0;}puts("POINTS 100.0000000000");return 0;
    }
    if(answer!="yes"||!possible){puts("POINTS 0");return 0;}
    long long m;if(!integer(out,m)||m<0){puts("POINTS 0");return 0;}
    if(mstd<=0||(long double)m>=2.0L*mstd){puts("POINTS 0");return 0;}
    vector<pair<int,int>>ops(m);for(auto&e:ops){long long i,j;if(!integer(out,i)||!integer(out,j)||i<1||i>=j||j>n){puts("POINTS 0");return 0;}e={i-1,j-1};}
    string extra;if(out.token(extra)){puts("POINTS 0");return 0;}
    for(auto [i,j]:ops){int old=a[i];a[i]=a[j]-1;a[j]=old+1;}
    if(a!=b){puts("POINTS 0");return 0;}
    double points;if(m==0)points=100;else if(mstd<=0)points=0;else{double low=60*max(0.0,(2.0*mstd-m)/mstd);points=low<=60?low:min(100.0,60+log((double)mstd/m));}printf("POINTS %.10f\n",points);
}
