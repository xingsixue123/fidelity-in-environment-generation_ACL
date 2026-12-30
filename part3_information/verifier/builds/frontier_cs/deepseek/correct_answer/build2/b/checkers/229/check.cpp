#include <bits/stdc++.h>
using namespace std;
static string slurp(const char*path,bool&trunc){
    trunc=false; FILE*f=fopen(path,"rb"); if(!f)return{}; const size_t CAP=32ull<<20; string s; s.reserve(1<<20); char b[1<<16]; size_t tot=0;
    while(tot<CAP){ size_t w=min(sizeof(b),CAP-tot); size_t n=fread(b,1,w,f); if(!n)break; s.append(b,n); tot+=n; }
    if(tot==CAP){char c; if(fread(&c,1,1,f)==1)trunc=true;} fclose(f); return s;
}
struct Tok{const string&s;size_t i=0;Tok(const string&x):s(x){} bool next(string&o){while(i<s.size()&&isspace((unsigned char)s[i]))++i; if(i>=s.size())return false; size_t j=i; while(j<s.size()&&!isspace((unsigned char)s[j]))++j; o.assign(s,i,j-i); i=j; return true;}};
static bool pi(const string&t,long long&v){if(t.empty())return false; errno=0; char*e=nullptr; long long x=strtoll(t.c_str(),&e,10); if(errno||e!=t.c_str()+t.size())return false; v=x; return true;}
int main(int argc,char**argv){
    if(argc<3){printf("POINTS 0\n");return 0;}
    ifstream in(argv[1]); long long n,x;
    if(!(in>>n>>x)||n<1||x<0){printf("POINTS 0\n");return 0;}
    vector<long long> t((size_t)n);
    for(long long i=0;i<n;i++){ if(!(in>>t[i])){printf("POINTS 0\n");return 0;} }
    bool trunc=false; string data=slurp(argv[2],trunc); if(trunc){printf("POINTS 0\n");return 0;}
    Tok tk(data); string s; long long claimed;
    if(!tk.next(s)||!pi(s,claimed)||claimed<0||claimed>n){printf("POINTS 0\n");return 0;}
    vector<long long> diff((size_t)n+1,0);
    for(int k=0;k<10;k++){
        long long l,r,d;
        if(!tk.next(s)||!pi(s,l)){printf("POINTS 0\n");return 0;}
        if(!tk.next(s)||!pi(s,r)){printf("POINTS 0\n");return 0;}
        if(!tk.next(s)||!pi(s,d)){printf("POINTS 0\n");return 0;}
        if(l<1||r>n||l>r||d < -x || d > x){printf("POINTS 0\n");return 0;}
        diff[(size_t)(l-1)] += d;
        diff[(size_t)r] -= d;
    }
    if(tk.next(s)){printf("POINTS 0\n");return 0;}
    vector<long long> a((size_t)n);
    long long cur=0;
    for(long long i=0;i<n;i++){ cur+=diff[(size_t)i]; a[(size_t)i]=t[(size_t)i]+cur; }
    vector<long long> tails; tails.reserve((size_t)n);
    for(long long v: a){
        auto it=lower_bound(tails.begin(),tails.end(),v);
        if(it==tails.end()) tails.push_back(v);
        else *it=v;
    }
    long long len=(long long)tails.size();
    long double P;
    long double low=100.0L*(long double)len/(long double)n;
    if(low<=60.0L) P=max((long double)0.0,low);
    else {
        long double r=(long double)len/(0.6L*(long double)n);
        P=min((long double)100.0,60.0L+logl(r));
    }
    P=min((long double)100.0,max((long double)0.0,P));
    printf("POINTS %.12Lf\n",P);
    return 0;
}
