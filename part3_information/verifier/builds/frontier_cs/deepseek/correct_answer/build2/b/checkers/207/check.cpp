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
    ifstream in(argv[1]); long long N; if(!(in>>N)||N<1){printf("POINTS 0\n");return 0;}
    vector<int> S((size_t)N);
    for(long long i=0;i<N;i++){ if(!(in>>S[i])){printf("POINTS 0\n");return 0;} }
    long long M; if(!(in>>M)||M<0){printf("POINTS 0\n");return 0;}
    vector<int> X((size_t)M),Y((size_t)M);
    for(long long i=0;i<M;i++){ if(!(in>>X[i]>>Y[i])){printf("POINTS 0\n");return 0;} }

    bool trunc=false; string data=slurp(argv[2],trunc); if(trunc){printf("POINTS 0\n");return 0;}
    Tok tk(data); string t; long long R;
    if(!tk.next(t)||!pi(t,R)||R<0||R>M){printf("POINTS 0\n");return 0;}
    vector<int> A=S;
    __int128 sumDist=0;
    for(long long k=0;k<R;k++){
        long long u,v;
        if(!tk.next(t)||!pi(t,u)){printf("POINTS 0\n");return 0;}
        if(!tk.next(t)||!pi(t,v)){printf("POINTS 0\n");return 0;}
        if(u<0||u>=N||v<0||v>=N){printf("POINTS 0\n");return 0;}
        // Jerry's move
        swap(A[X[k]],A[Y[k]]);
        // Contestant's move
        sumDist += (__int128)llabs(u-v);
        swap(A[(size_t)u],A[(size_t)v]);
    }
    long long Vclaim;
    if(!tk.next(t)||!pi(t,Vclaim)){printf("POINTS 0\n");return 0;}
    if(tk.next(t)){printf("POINTS 0\n");return 0;}
    for(long long i=0;i<N;i++) if(A[i]!=i){printf("POINTS 0\n");return 0;}
    __int128 Vreal128=(__int128)R*sumDist;
    if(Vreal128 > (__int128)LLONG_MAX || (__int128)Vclaim != Vreal128){printf("POINTS 0\n");return 0;}
    long long V=Vclaim;

    long long B=0,H=0;
    if(argc>=4){FILE*rf=fopen(argv[3],"rb"); if(rf){ if(fscanf(rf,"%lld %lld",&B,&H)!=2){B=H=0;} fclose(rf);} }
    long double P=0;
    if(V==0){ P=100.0L; }
    else if(H<=0){ P=0.0L; }
    else {
        long double denom=(long double)B-(long double)H;
        if(denom<=0){ P=0.0L; }
        else {
            long double low=60.0L*max((long double)0.0,((long double)B-(long double)V)/denom);
            if(low<=60.0L) P=max((long double)0.0,low);
            else {
                long double r=(long double)H/(long double)V;
                P=min((long double)100.0,60.0L+logl(r));
            }
        }
    }
    P=min((long double)100.0,max((long double)0.0,P));
    printf("POINTS %.12Lf\n",P);
    return 0;
}
