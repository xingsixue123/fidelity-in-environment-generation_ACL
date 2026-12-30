#include <bits/stdc++.h>
using namespace std;
static string slurp(const char*path,bool&trunc){
    trunc=false; FILE*f=fopen(path,"rb"); if(!f)return{}; const size_t CAP=96ull<<20; string s; s.reserve(1<<20); char b[1<<16]; size_t tot=0;
    while(tot<CAP){ size_t w=min(sizeof(b),CAP-tot); size_t n=fread(b,1,w,f); if(!n)break; s.append(b,n); tot+=n; }
    if(tot==CAP){char c; if(fread(&c,1,1,f)==1)trunc=true;} fclose(f); return s;
}
struct Tok{const string&s;size_t i=0;Tok(const string&x):s(x){} bool next(string&o){while(i<s.size()&&isspace((unsigned char)s[i]))++i; if(i>=s.size())return false; size_t j=i; while(j<s.size()&&!isspace((unsigned char)s[j]))++j; o.assign(s,i,j-i); i=j; return true;}};
int main(int argc,char**argv){
    if(argc<3){printf("POINTS 0\n");return 0;}
    ifstream in(argv[1]); long long N,M; if(!(in>>N>>M)||N<1||M<0){printf("POINTS 0\n");return 0;}
    vector<pair<int,int>> edges; edges.reserve((size_t)M);
    for(long long i=0;i<M;i++){int u,v; if(!(in>>u>>v)){printf("POINTS 0\n");return 0;} edges.push_back({u,v});}
    bool trunc=false; string data=slurp(argv[2],trunc); if(trunc){printf("POINTS 0\n");return 0;}
    Tok tk(data); string t;
    vector<char> sel((size_t)N+1,0);
    long long K=0;
    for(long long i=0;i<N;i++){
        if(!tk.next(t)){printf("POINTS 0\n");return 0;}
        if(t=="1"){sel[i+1]=1;K++;}
        else if(t!="0"){printf("POINTS 0\n");return 0;}
    }
    if(tk.next(t)){printf("POINTS 0\n");return 0;}
    for(auto&e:edges) if(sel[e.first]&&sel[e.second]){printf("POINTS 0\n");return 0;}
    long long R=0;
    if(argc>=4){FILE*rf=fopen(argv[3],"rb"); if(rf){if(fscanf(rf,"%lld",&R)!=1)R=0; fclose(rf);} }
    if(R<=0){printf("POINTS 0\n");return 0;}
    long double x=(long double)K, a=(long double)R;
    long double P;
    long double low=60.0L*x/a;
    if(low<=60.0L) P=max((long double)0.0,low);
    else { long double r=x/a; P=min((long double)100.0,60.0L+logl(r)); }
    P=min((long double)100.0,max((long double)0.0,P));
    printf("POINTS %.12Lf\n",P);
    return 0;
}
