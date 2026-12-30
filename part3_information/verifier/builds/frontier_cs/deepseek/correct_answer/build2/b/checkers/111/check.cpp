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
    ifstream in(argv[1]); long long n; if(!(in>>n)||n<1){printf("POINTS 0\n");return 0;}
    bool trunc=false; string data=slurp(argv[2],trunc); if(trunc){printf("POINTS 0\n");return 0;}
    Tok tk(data); string t; long long m;
    if(!tk.next(t)||!pi(t,m)||m<0||m>n){printf("POINTS 0\n");return 0;}
    int bits=0; while((1LL<<bits)<=n) bits++;
    long long maxxor=(1LL<<bits)-1;
    if(m>1 && (__int128)m*(m-1)/2 > (__int128)maxxor){printf("POINTS 0\n");return 0;}
    vector<long long> S; S.reserve((size_t)min<long long>(m,200000));
    for(long long i=0;i<m;i++){
        long long v; if(!tk.next(t)||!pi(t,v)||v<1||v>n){printf("POINTS 0\n");return 0;}
        S.push_back(v);
    }
    if(tk.next(t)){printf("POINTS 0\n");return 0;}
    {
        auto v=S; sort(v.begin(),v.end());
        for(size_t i=1;i<v.size();i++) if(v[i]==v[i-1]){printf("POINTS 0\n");return 0;}
    }
    // Necessary and sufficient bound on the number of unordered pairs.
    vector<char> seen((size_t)maxxor+1,0);
    for(long long i=0;i<m;i++){
        for(long long j=i+1;j<m;j++){
            long long x=S[i]^S[j];
            if(x<0||x>maxxor||seen[x]){printf("POINTS 0\n");return 0;}
            seen[x]=1;
        }
    }
    long long R=0;
    if(argc>=4){FILE*rf=fopen(argv[3],"rb"); if(rf){if(fscanf(rf,"%lld",&R)!=1)R=0; fclose(rf);} }
    if(R<=0){printf("POINTS 0\n");return 0;}
    long double x=(long double)m, a=(long double)R;
    long double P;
    long double L=60.0L*x/a;
    if(L<=60.0L) P=L;
    else { long double r=x/a; P=min((long double)100.0,60.0L+logl(r)); }
    P=min((long double)100.0,max((long double)0.0,P));
    printf("POINTS %.12Lf\n",P);
    return 0;
}
