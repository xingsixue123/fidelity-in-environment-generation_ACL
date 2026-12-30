#include <bits/stdc++.h>
using namespace std;
static string slurp(const char*path,bool&trunc){
    trunc=false; FILE*f=fopen(path,"rb"); if(!f)return{}; const size_t CAP=64ull<<20; string s; s.reserve(1<<20); char b[1<<16]; size_t tot=0;
    while(tot<CAP){ size_t w=min(sizeof(b),CAP-tot); size_t n=fread(b,1,w,f); if(!n)break; s.append(b,n); tot+=n; }
    if(tot==CAP){char c; if(fread(&c,1,1,f)==1)trunc=true;} fclose(f); return s;
}
struct Tok{const string&s;size_t i=0;Tok(const string&x):s(x){} bool next(string&o){while(i<s.size()&&isspace((unsigned char)s[i]))++i; if(i>=s.size())return false; size_t j=i; while(j<s.size()&&!isspace((unsigned char)s[j]))++j; o.assign(s,i,j-i); i=j; return true;}};
static bool pi(const string&t,long long&v){if(t.empty())return false; errno=0; char*e=nullptr; long long x=strtoll(t.c_str(),&e,10); if(errno||e!=t.c_str()+t.size())return false; v=x; return true;}
int main(int argc,char**argv){
    if(argc<3){printf("POINTS 0\n");return 0;}
    ifstream in(argv[1]); long long n; if(!(in>>n)||n<1||n>10000000){printf("POINTS 0\n");return 0;}
    bool trunc=false; string data=slurp(argv[2],trunc); if(trunc){printf("POINTS 0\n");return 0;}
    Tok tk(data); string t;
    vector<signed char> f((size_t)n+1,0);
    long long pref=0,mx=0;
    for(long long i=1;i<=n;i++){
        long long v;
        if(!tk.next(t)||!pi(t,v)||(v!=1&&v!=-1)){printf("POINTS 0\n");return 0;}
        f[i]=(signed char)v;
        pref+=v; mx=max(mx,llabs(pref));
    }
    if(tk.next(t)){printf("POINTS 0\n");return 0;}
    if(f[1]!=1){printf("POINTS 0\n");return 0;}
    // smallest prime factor
    vector<int> spf((size_t)n+1);
    for(long long i=0;i<=n;i++) spf[i]=(int)i;
    for(long long i=2;i*i<=n;i++) if(spf[i]==i){
        for(long long j=i*i;j<=n;j+=i) if(spf[j]==j) spf[j]=(int)i;
    }
    for(long long i=2;i<=n;i++){
        int p=spf[i];
        if((long long)f[p]*f[i/p]!=f[i]){printf("POINTS 0\n");return 0;}
    }
    long long R=0;
    if(argc>=4){FILE*rf=fopen(argv[3],"rb"); if(rf){ if(fscanf(rf,"%lld",&R)!=1)R=0; fclose(rf);} }
    if(R<=0){printf("POINTS 0\n");return 0;}
    long double x=(long double)mx, a=(long double)R;
    long double P;
    long double L=60.0L*a/x;
    if(L<=60.0L) P=L;
    else { long double r=a/x; P=min((long double)100.0,60.0L+logl(r)); }
    P=min((long double)100.0,max((long double)0.0,P));
    printf("POINTS %.12Lf\n",P);
    return 0;
}
